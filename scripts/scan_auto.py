"""Source-bound AI edits. Keep uncertain fields, record-level holds and human decisions separate."""
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

from kokusho_etl.storage import canonical, digest, load_json, save_immutable
from scripts import prepare_editorial_registration as reg
from scripts import setsuyo_original, scan_unidic

MODEL = Path('scripts/scan_native/marker_model.py')
CACHE = Path('.runtime/scan-review/ai')


def markers(items, images):
    gold = load_json(reg.SETSUYO_ADJUDICATIONS)
    withdrawn = load_json(reg.SETSUYO_REGISTRATION_HOLDS)
    jobs = {}

    def add(key, page, marker, sha, label):
        if page not in jobs:
            path = (Path('data/processed/setsuyo-3439535') if page == 103
                    else setsuyo_original.ROOT / 'iiif') / f'{page}.jpg'
            if digest(path.read_bytes()) != sha:
                raise ValueError(f'Changed marker image: {page}')
            jobs[page] = dict(page=page, path=str(path), sha=sha, markers=[])
        if jobs[page]['sha'] != sha:
            raise ValueError('Inconsistent training image')
        jobs[page]['markers'].append((key, marker, label))

    for key, row in sorted(gold.items()):
        if key not in withdrawn:
            add(key, row['page'], row['marker_bbox'], row['image_sha256'], int(row['outcome'] == 'headword'))
    for row in items:
        if row['pid'] == '3439535':
            add(row['key'], row['page'], row['marker'], images[f"3439535/{row['page']}"]['sha'], -1)
    signature = digest(MODEL.read_bytes())
    payload = canonical([jobs[k] for k in sorted(jobs)])
    cache = CACHE / (digest(payload + signature.encode()) + '.json')
    if not cache.exists():
        result = subprocess.check_output(['.runtime/lite-env/bin/python', MODEL, CACHE / signature], input=payload)
        save_immutable(cache, result)
    return dict(load_json(cache), model=cache.stem, checksum=digest(cache.read_bytes()))


def noun_validation(gold, predictions):
    # Validate the specific edit, not just the text recognizer's read accuracy.
    counts = Counter()
    for key, labels in gold.items():
        if len(labels) != 1:
            continue
        original, checked, page, _ = next(iter(labels))
        if predictions[key] == ['read', '(名)', '(名)'] and original != '（名）':
            counts['examples'] += 1
            counts['errors'] += int(checked != '（名）')
            counts['odd' if page % 2 else 'even'] += 1
    return dict(counts)


def readings(check):
    return [r['text'] for r in check['readings']]


def concordant(check, value):
    return readings(check) == [value] and value.strip() and not any(c in value for c in '〓□�')


def parts_for(item, images):
    parts = []
    for page, box in item['boxes']:
        im = images[f'992954/{page}']
        *rect, text = im['lines'][box]
        parts.append(dict(page=page, box=box, sha=im['sha'], xyxy=rect, ocr=text, quote=text,
                          role='1' if parts else 'H'))
    return parts


def propose_genkai(item, images, metrics):
    checks = item['checks']
    parts = parts_for(item, images)
    reasons = []
    edits = []
    if not checks or item.get('unlocated') or len(checks) != len(parts):
        return [], {}, ['位置未確定']
    if item['reason'] == 'editorial_hold':
        reasons.append('旧判定が保留')
    if len({p['page'] for p in parts}) > 1:
        reasons.append('コマをまたぐ')
    if item.get('overlaps'):
        reasons.append('既存の出典と重複')
    if 'overlaps' not in item:
        reasons.append('出典重複未検査')
    if len(parts) < 3:
        return [], {}, reasons + ['見出しと語義の分割が必要']

    reading, title = item['reading'], item['title']
    excerpt = item.get('excerpt') or ''
    if (not concordant(checks[0], reading) or len(reading) < 2
            or (parts[0]['ocr'] != reading and not excerpt.startswith(reading + '（名）'))):
        reasons.append('読み・区切り記号')
    elif reading != parts[0]['ocr']:
        edits.append((0, reading, '索引・再読・既存抜粋'))

    # A detached type label must occupy a small separate box directly under the reading.
    prev = parts[0]['xyxy']
    l, t, r, b = parts[1]['xyxy']
    aligned = (abs(l+r-prev[0]-prev[2]) <= 55 and -8 <= t-prev[3] <= 45
               and 20 <= r-l <= 76 and 36 <= b-t <= 110)
    uni = item.get('unidic') or {}
    corroborated = uni.get('paired') and uni.get('unambiguous') and '(名)' in readings(checks[1])
    if (metrics.get('examples', 0) >= 40 and not metrics.get('errors')
            and min(metrics.get('odd', 0), metrics.get('even', 0)) >= 10
            and aligned and (concordant(checks[1], '(名)') or corroborated)
            and not (uni.get('paired') and not uni['noun'])):
        parts[1]['role'] = 'H'
        edits.append((1, '（名）', '独立した品詞枠・再読・UniDic' if corroborated else '独立した品詞枠・再読一致'))
    else:
        reasons.append('品詞または配置')
    if title:
        if not concordant(checks[2], title) or ';' in title:
            reasons.append('見出し字形')
        elif (parts[2]['ocr'] != title and not excerpt.startswith(title + '。')
              and not (uni.get('paired') and uni.get('unambiguous') and '〓' in parts[2]['ocr']
                       and not re.search('[㐀-鿿]', parts[2]['ocr']))):
            reasons.append('旧字体の確認')
        else:
            parts[2]['role'] = 'H'
            if parts[2]['ocr'] != title:
                edits.append((2, title, '索引・再読・既存抜粋'))
    body = 3 if title else 2
    if len(parts) != body + 1:
        reasons.append('語義の範囲・複数欄')
    else:
        line = checks[body]
        values = readings(line)
        literal = values[0] if len(values) == 1 else ''
        corroborated_body = (uni.get('paired') and uni.get('unambiguous') and literal == parts[body]['ocr']
                             and scan_unidic.kana(excerpt.removeprefix(reading+'（名）'+title+'。')) == scan_unidic.kana(literal))
        if (not literal or not concordant(line, literal)
                or not re.fullmatch(r'[ぁ-ゖァ-ヺ㐀-鿿々ヿー、]+。', literal)
                or (excerpt not in (literal, title+'。'+literal, title+' '+literal, reading+'（名）'+title+literal)
                    and not corroborated_body)
                or (literal != parts[body]['ocr'] and not literal.endswith(('ノ條ヲ見ヨ。', 'ニ同ジ。')))):
            reasons.append('本文の異読・欠字・語義境界')
        elif parts[body]['ocr'] != literal:
            edits.append((body, literal, '再読・原文抜粋・参照文型'))
    for i, part in enumerate(parts):
        if i and (abs(part['xyxy'][0]-parts[0]['xyxy'][0]) > 40
                  or not -10 <= part['xyxy'][1]-parts[i-1]['xyxy'][3] <= 48):
            reasons.append('隣接欄の帰属')
            break
    changes = {}
    for i, value, basis in edits:
        part = parts[i]
        if part['ocr'] != value:
            changes[str(i)] = dict(before=part['ocr'], after=value, basis=basis, role=part['role'])
            part['quote'] = value
    return parts, changes, list(dict.fromkeys(reasons))


def resolve(item, images, metrics, markers):
    pid = item['pid']
    image = images[f"{pid}/{item['page']}"]
    base = dict(key=item['key'], receipt=item['receipt'], sha=image['sha'])
    if item.get('reason') == 'registration_hold':
        return dict(base, action='hold', reasons=['再保留箇所は原画で再照合']), {}
    if pid == '992954':
        parts, edits, holds = propose_genkai(item, images, metrics)
        if not holds:
            base.update(action='transcribe', parts=parts,
                        note='AI自動校訂。原画像の濃淡・二値の再読を索引と既存抜粋に照合。独立した名詞表示と一欄の語義。')
    elif pid == '3439535':
        edits = {}
        score = markers['scores'][item['key']]
        note = item.get('note') or ''
        if (markers['selected'] >= 60 and markers['errors'] == 0 and score <= .05
                and not item.get('title') and item.get('overlaps') == {}
                and re.search('独立見出し扱いしない|主朱点と重複させない', note)
                and not re.search('未確定|不明|保留|未判読', note)):
            x, y, w, h = item['marker']
            frame = [max(0, x-155), max(0, y-170), min(image['w'], x+w+155), min(image['h'], y+h+390)]
            base.update(action='non_headword', frame=frame, word='', reading='',
                        note='AI自動校訂。朱点周辺の小字・注記判定を既存記録と照合。'+note)
            holds = []
        else:
            holds = ['朱点の帰属・見出し字形']
        item['marker_vote'] = round(score, 4)
    else:
        edits = {}
        holds = ['資料固有の見出し・語義境界']
        if pid == '863016':
            for i, check in enumerate(item['checks']):
                value = readings(check)
                original = check['original']
                if (len(value) == 1 and len(value[0]) >= 4 and len(original) == len(value[0])
                        and concordant(check, value[0]) and value[0] in (item['excerpt'] or '')
                        and sum(a != b for a, b in zip(original, value[0])) == 1):
                    edits[str(i)] = dict(before=original, after=value[0], basis='再読・既存抜粋', role='memo')
    if holds:
        base.update(action='hold', reasons=holds)
    return base, edits


def verify_saved(batch, root):
    from scripts.scan_ocr import engine_id
    audit = batch['auto']
    if (audit['rule'] != digest(Path(__file__).read_bytes()) or audit['engine'] != engine_id()
            or audit['unidic'] != scan_unidic.identity() or audit['marker_rule'] != digest(MODEL.read_bytes())):
        raise ValueError('Recognition or dictionary changed. Repeat the AI review.')
    identity = digest(canonical(batch))[:16]
    archive = root / f"ai-v{batch['version']}-{identity}" / 'review.json'
    if not archive.is_file() or archive.read_bytes() != canonical(batch):
        raise ValueError('AI batch differs from local immutable output')


def visual_decisions(path, items, images):
    if not path:
        return {}
    from scripts.scan_review import read_plan
    visual = load_json(path)
    if read_plan(visual['version'])[0] != visual['plan'] or 'auto' in visual:
        raise ValueError('Invalid visual source plan')
    by_key = {i['key']: i for i in items}
    found = {}
    for decision in visual['decisions']:
        key = decision['key']
        if key not in by_key:
            print('No longer pending:', key)
            continue
        item = by_key[key]
        if (key in found or not decision.get('inspected_by') or decision.get('inspected') is not True
                or decision['action'] != 'transcribe' or item['pid'] != '992954'
                or decision['receipt'] != item['receipt'] or not decision['note'].strip()):
            raise ValueError(f'Invalid visual transcription: {key}')
        parts = decision['parts']
        if [(p['page'], p['box']) for p in parts] != [tuple(v) for v in item['boxes']]:
            raise ValueError(f'Visual source regions changed: {key}')
        for part in parts:
            image = images[f"992954/{part['page']}"]
            if (part['sha'] != image['sha'] or part['xyxy'] + [part['ocr']] != image['lines'][part['box']]
                    or not part['quote'].strip()):
                raise ValueError(f'Changed source for AI review: {key}')
        found[key] = decision
    return found


def apply(items, images, validation, version, plan, engine, root, vision=None):
    scan_unidic.attach(items)
    marker_stats = markers(items, images)
    visual = visual_decisions(vision, items, images)
    decisions = []
    log = []
    reasons = Counter()
    for item in items:
        decision, edits = resolve(item, images, validation, marker_stats)
        method = 'local'
        if item['key'] in visual and item.get('overlaps') == {}:
            decision = visual[item['key']]
            method = 'vision'
            edits = {str(i): dict(before=p['ocr'], after=p['quote'], basis='AI原画像判読', role=p['role'])
                     for i, p in enumerate(decision['parts']) if p['ocr'] != p['quote']}
        item['ai'] = dict(action=decision['action'], method=method, edits=edits, reasons=decision.get('reasons', []))
        if decision['action'] != 'hold':
            item['ai']['decision'] = decision
        if 'marker_vote' in item:
            item['ai']['headword_vote'] = item['marker_vote']
        log.append(dict(key=item['key'], page=item['page'], sha=decision['sha'], receipt=item['receipt'],
                        unidic_id=item['unidic']['sample']['id'] if item['unidic'] else None, **item['ai']))
        if decision['action'] != 'hold':
            decisions.append(decision)
        else:
            reasons.update(decision['reasons'])
    audit = dict(vision=sum(r['method']=='vision' for r in log), marker_rule=digest(MODEL.read_bytes()),
                 visual_sha256=digest(vision.read_bytes()) if vision else None, unidic=scan_unidic.identity(), unidic_matches=sum(bool(i['unidic']) for i in items),
                 unidic_paired=sum(bool(i['unidic'] and i['unidic']['paired']) for i in items),
                 version=version, plan=plan, engine=engine, rule=digest(Path(__file__).read_bytes()),
                 noun_validation=validation, marker_validation={k:v for k,v in marker_stats.items() if k!='scores'},
                 total=len(log), ready=len(decisions), held=len(log)-len(decisions),
                 changed_fields=sum(len(row['edits']) for row in log), hold_reasons=dict(reasons))
    release = dict(version=version, plan=plan, auto=audit, decisions=decisions)
    # Immutable output per run. Retain every hold, including those with partial edits.
    batch = root / f'ai-v{version}-{digest(canonical(release))[:16]}'
    save_immutable(batch/'review.json', canonical(release))
    save_immutable(batch/'evidence.jsonl', b''.join(canonical(row)+b'\n' for row in log))
    save_immutable(batch/'summary.json', (json.dumps(audit, ensure_ascii=False, indent=2)+'\n').encode())
    print('AI review:', batch, audit['ready'], 'ready,', audit['held'], 'held,', audit['changed_fields'], 'edits')
    return audit
