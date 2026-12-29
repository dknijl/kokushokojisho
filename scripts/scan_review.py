"""Offline facsimile review. Export only explicitly checked, source-bound additions."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from hashlib import file_digest
import json
import subprocess
from time import perf_counter
from pathlib import Path

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.storage import digest, load_json, save_immutable
from scripts import prepare_editorial_registration as reg
from scripts import setsuyo_original

ROOT = Path('.runtime/dictionary-editorial-20261220')
GENKAI = Path('data/processed/genkai-992954')
OUT = Path('.runtime/scan-review')
TITLES = {'992954': '言海', '3439535': '節用集', '863016': '辞林', '2538644': '下學集',
          '3438233': '色葉字類抄 上', '3438234': '色葉字類抄 中', '3438235': '色葉字類抄 下'}
TITLES.update({pid: f"大日本国語辞典 {n}巻" for n, pid in enumerate(("1870620", "1870644", "1870670", "1870700", "1870727"), 1)})
FILES = {'992954': reg.GENKAI_SCAN_TRANSCRIPTIONS, '3439535': reg.SETSUYO_ADJUDICATIONS}
REVIEWABLE = ('literal_body_or_sense_boundary', 'editorial_hold',
              'literal_headword_or_boundary', 'registration_hold')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_plan(version):
    path = ROOT / f'codex-registration-plan-v{version}.jsonl'
    raw = path.read_bytes()
    report = load_json(ROOT / f'codex-registration-replayed-v{version}.json')
    rows = reg.read_rows(raw)
    require(report['status'] == 'verified' and digest(raw) == report['plan_sha256']
            and len({r['key'] for r in rows}) == len(rows)
            and Counter(r['dictionary'] for r in rows) == report['reviewed'], 'Unverified registration plan')
    return report['plan_sha256'], rows


def rect(box):
    x, y, w, h = box
    return [int(x), int(y), int(x + w), int(y + h)]


def inside(box, width, height):
    return (len(box) == 4 and all(type(v) is int for v in box)
            and 0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height)


def register_image(images, pid, page, path, expected, ocr=None):
    from PIL import Image
    key = f'{pid}/{page}'
    if key not in images:
        with path.open('rb') as stream:
            require(file_digest(stream, 'sha256').hexdigest() == expected, f'Image changed: {path}')
            stream.seek(0)
            with Image.open(stream) as image:
                w, h = image.size
        images[key] = dict(path=str(path), url=path.as_uri() if path.is_absolute() else '../../' + str(path), sha=expected, w=w, h=h)
        if ocr:
            images[key]['lines'] = [[*map(int, box), ocr['raw_text'][a:b]] for a, b, *box in ocr['line_regions']]
    require(expected == images[key]['sha'], f'Conflicting source image: {key}')
    return images[key]


def source_records(rows, images, pages=None, setsuyo=None):
    @cache
    def receipt(name, folder=Path('.runtime/genkai-resume-20261219')):
        require(Path(name).name == name, 'Invalid receipt path')
        data = (folder / name).read_bytes()
        return json.loads(data), digest(data)

    if pages is None:
        pages = {p['page']: p for p in source_pages(load_profile('genkai'))}
    markers = {reg.marker_key(r): r for r in reg.read_rows((setsuyo_original.ROOT / 'held.jsonl').read_bytes())}
    if setsuyo is None:
        setsuyo = {p['page']: (p, canvas) for p, canvas in setsuyo_original.source_pages()}

    @cache
    def setsuyo_scan(n, sha):
        return setsuyo_original.image_location(*setsuyo[n], sha)

    line_indexes = {}
    existing = {pid: load_json(file) for pid, file in FILES.items()}
    for row in rows:
        n, k = row['page'], row['key']
        genkai = row['dictionary'] == 'genkai'
        pid = '992954' if genkai else '3439535'
        if row['result'] not in REVIEWABLE or (genkai and row['result'] == 'registration_hold'):
            continue
        if k in existing[pid]:
            continue
        doc, sha = receipt(row['receipt']) if genkai else receipt(row['receipt'], ROOT)
        require(sha == row['receipt_sha256'], f'Receipt changed: {k}')
        record = doc['records'][row['receipt_ordinal'] - (0 if genkai else 1)]
        base = dict(key=k, pid=pid, page=n, receipt=sha, title=row['headword'] or '',
                    reading=row.get('reading') or '', reason=row['result'])
        if genkai:
            require(record.get('index_id', record.get('index', {}).get('index_id')) == k, k)
            regions, pins, _ = reg.follow_genkai_receipts(record, doc, {}, receipt, k)
            boxes = []
            seen = set()
            for region in regions:
                m = region.get('page', n)
                image_sha = pins['image_sha256' if n == m else 'continuation_image_sha256']
                image = register_image(images, pid, m, GENKAI / f'{m}.jpg', image_sha, pages[m])
                if m not in line_indexes:
                    index = line_indexes[m] = {}
                    for i, line in enumerate(image['lines']):
                        index.setdefault(tuple(line), i)
                target = (*map(int, region['xyxy']), region['ocr_quote'])
                match = line_indexes[m].get(target)
                if match is None:
                    base['unlocated'] = True
                elif (m, match) not in seen:
                    seen.add((m, match))
                    boxes.append([m, match])
            if not boxes or boxes[0][0] != n:
                raise ValueError(f'No reliable heading position: {k}')
            base['_positions'] = [(p, *pages[p]['line_regions'][i][:2]) for p, i in boxes]
            yield dict(base, boxes=boxes, note=record.get('note'), excerpt=record.get('checked_excerpt'))
        else:
            require(record['source'] == markers[k] and doc['page'] == n, k)
            marker = markers[k]['marker_bbox']
            expected = doc['image_sha256']
            register_image(images, pid, n, setsuyo_scan(n, expected), expected)
            x, y, w, h = marker
            base['_positions'] = [(n, x + w//2, y + h//2)]
            yield dict(base, marker=marker, focus=rect(marker), note=record.get('visual_note'),
                       ocr_lines=[[*rect(c['bbox']), c['quote']] for c in markers[k]['candidates']],
                       excerpt=' ／ '.join(c['quote'] for c in markers[k]['candidates']))


def jirin_holds(images):
    """Use the latest retained review of each printed location, including page-only crops."""
    dot = Path.home() / 'temp/dot/genkai'
    latest = {}
    for path in sorted(ROOT.glob('jirin-*-20??????.json')):
        raw = path.read_bytes()
        doc = json.loads(raw)
        if doc.get('source_id') != '863016' or not doc.get('image_file'):
            continue
        sha = None
        for row in doc.get('records', []):
            key = row.get('visual_record_key')
            if key and (key not in latest or doc['reviewed_at'] > latest[key][0]['reviewed_at']):
                if sha is None and row.get('status') == 'hold' and row.get('crops'):
                    sha = digest(raw)
                latest[key] = doc, row, sha
    for key, (doc, row, sha) in latest.items():
        if row['status'] != 'hold' or not row.get('crops'):
            continue
        n = doc['page']
        scan = dot / Path(doc['image_file']).name
        if not scan.is_file():
            continue
        register_image(images, '863016', n, scan, doc['image_sha256'])
        cited = [x for x in row.get('citations', []) if x['page'] == n and x.get('bbox')]
        if not cited and 'xyxy' not in row['crops'][0]:
            continue
        focus = rect(cited[0]['bbox']) if cited else list(map(int, row['crops'][0]['xyxy']))
        yield dict(pid='863016', key=key, receipt=sha, page=n, title=row.get('headword') or '',
                   reading=row.get('reading') or '', focus=focus, reason='hold',
                   note=row.get('note'), excerpt=row.get('checked_excerpt'),
                   ocr_lines=[[*rect(c['bbox']), c['quote']] for c in cited])


def other_volumes(images):
    """Only expose held regions with a retained scan. Preserve the source artifact and ordinal."""
    yield from jirin_holds(images)
    root = Path('data/processed')
    volumes = load_json(Path('docs/evidence/kagakushu-api.json'))['volumes']
    from scripts.import_coordinates import location
    for volume in volumes:
        pid, sha = volume['source_id'], volume['artifact_id']
        if pid == '3439535':
            continue
        path, _, _ = location(pid, sha)
        directory = path.with_suffix('') if pid.startswith('34382') else path.parent
        raw = path.read_bytes()
        require(digest(raw) == sha, f'Changed coordinate source: {pid}')
        data = json.loads(raw)
        verified_scans = {}
        for index, row in enumerate(data['unresolved']):
            citation = row.get('first_segment') or row.get('citation') or row.get('proposed_heading')
            if not citation or not citation.get('bbox'):
                continue
            n = citation['page']
            if n not in verified_scans:
                scan = directory / f'{n}.jpg'
                sidecar = scan.with_suffix('.iiif.json')
                verified = False
                if scan.is_file() and sidecar.is_file():
                    proof = load_json(sidecar)
                    require(proof['batch_id'] == data['batch_id'] and proof['canvas'].endswith(f'/{pid}/canvas/{n}'),
                            str(scan))
                    register_image(images, pid, n, scan, proof['sha256'])
                    verified = True
                verified_scans[n] = verified
            if not verified_scans[n]:
                continue
            yield dict(pid=pid, page=n, key=f'{pid}:{index}', receipt=sha, title=citation['quote'],
                       reading='', focus=rect(citation['bbox']), reason=row['reason'],
                       note=row.get('recovery_reason') or row['reason'], excerpt=row.get('text', ''),
                       ocr_lines=[[*rect(citation['bbox']), citation['quote']]])


def prior_hits(index, pid, key, positions):
    hits = {}
    for n, a, b in positions:
        for x, y, identifier, heading, owner in index.get((pid, n), []):
            if pid == '992954':
                matched = owner != key and a < y and x < b
            else:
                matched = x is None or y is None or (abs(a-x) <= 12 and abs(b-y) <= 12)
            if matched:
                hits[identifier] = heading
    return hits


def fetch_prior():
    sql = Path(__file__).with_name('scan_review_overlap.sql').read_bytes()
    output = subprocess.run(['docker', '--context', 'colima', 'exec', '-i', 'kojimaru-editorial-qa',
                             'psql', '-XqAt', '-v', 'ON_ERROR_STOP=1', '-U', 'postgres',
                             '-d', 'kojimaru_editorial_qa'], input=sql, stdout=subprocess.PIPE, check=True)
    index = defaultdict(list)
    for line in output.stdout.splitlines():
        pid, page, *position = json.loads(line)
        index[pid, page].append(position)
    return index


def build(version, qa=False, renderer=None, ocr=False, auto=False, vision=None, dictionary=False):
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(fetch_prior) if qa else None
        plan, rows = read_plan(version)
        images = {}
        items = list(source_records(rows, images))
        items.extend(other_volumes(images))
        overlaps = future.result() if future else None
    require(len(items) == len({x['key'] for x in items}), 'Duplicate review identity')
    for item in items:
        positions = item.pop('_positions', None)
        if positions is not None and overlaps is not None:
            item['overlaps'] = prior_hits(overlaps, item['pid'], item['key'], positions)
        image = images[f"{item['pid']}/{item['page']}"]
        if 'boxes' in item:
            item['focus'] = image['lines'][item['boxes'][0][1]][:4]
        require(inside(item['focus'], image['w'], image['h']), item['key'])
    items.sort(key=lambda x: (list(TITLES).index(x['pid']), x['page'],
                              x['key'] if x['pid'] == '992954' else (-x['focus'][0], x['focus'][1])))
    report = None
    if ocr or auto:
        from scripts.scan_ocr import compare
        report = compare(items, images, version, plan, OUT, reg.GENKAI_SCAN_TRANSCRIPTIONS, auto=auto, vision=vision)
    if dictionary and not auto:
        from scripts.scan_unidic import attach
        attach(items)
    if dictionary:
        from scripts.scan_senses import attach as align_senses
        print('Full excerpt matches:', align_senses(items, images))
        from scripts.scan_unidic import register_links
        print('Verified QA lexical links:', register_links(items, plan))
    if dictionary or auto:
        print('Unique lexical links:', Counter(TITLES[i['pid']] for i in items if i.get('lemma_link')))
    if renderer:
        from scripts.scan_review_tiles import render
        print('Rendered thumbnails:', render(items, images, OUT, renderer))
    for image in images.values():
        image.pop('path')
    data = dict(version=version, plan=plan, titles=TITLES, images=images, items=items, ocr=report)
    template = Path(__file__).with_suffix('.html').read_text()
    out = OUT / (f'v{version}-dictionary.html' if dictionary else f'v{version}.html')
    out.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    temp = out.with_suffix('.tmp')
    temp.write_text(template.replace('/*DATA*/', content))
    temp.replace(out)
    if qa:
        print('Overlaps:', Counter(TITLES[r['pid']] for r in items if r.get('overlaps')))
    print(out, len(items), len(images), Counter(TITLES[r['pid']] for r in items), flush=True)
    return report


def rehearse(version, report):
    audit = report['auto']
    if not audit['ready']:
        print('No complete decisions. All candidates remain on hold.')
        return
    batches = [path.parent for path in OUT.glob(f'ai-v{version}-*/summary.json') if load_json(path) == audit]
    require(len(batches) == 1, 'Ambiguous or missing AI decision batch')
    subprocess.run([Path('scripts/register-scan-review'), batches[0] / 'review.json'], check=True)


def transcribe(row, draft, pages, images):
    key = row['key']
    groups = {}
    seen = {}
    hashes = {}
    for field in draft['parts']:
        p, i, tag = field['page'], field['box'], field['role']
        require(type(p) is int and type(i) is int and 0 <= i < len(pages[p]['line_regions']), key)
        require(tag in ('H', 'V', 'C') or (tag.isdecimal() and 1 <= int(tag) <= 99), 'Invalid field')
        a, b, *_ = pages[p]['line_regions'][i]
        ocr = pages[p]['raw_text'][a:b]
        require(field['ocr'] == ocr and field['quote'].strip(), f'Changed or blank OCR field: {key}')
        img = images[f'992954/{p}']
        hashes[str(p)] = img['sha']
        require(inside(field['xyxy'], img['w'], img['h']), 'Outside image')
        part = dict(page=p, box=i, quote=field['quote'], ocr=ocr, xyxy=field['xyxy'])
        x, y = field.get('slice', [0, len(ocr)])
        require(type(x) is int and type(y) is int and 0 <= x < y <= len(ocr), 'Invalid OCR slice')
        spans = seen.setdefault((p, i), [])
        require(all(x >= end or y <= start for start, end in spans), 'Overlapping OCR slices')
        spans.append((x, y))
        if (x, y) != (0, len(ocr)):
            part['ocr_slice'] = [x, y]
        groups.setdefault(tag, []).append(part)
    require('H' in groups and '1' in groups, 'Missing heading or first definition')
    pin = dict(receipt_sha256=row['receipt_sha256'], index_heading=row['headword'], index_reading=row['reading'],
               image_sha256=hashes, printed_heading=groups.pop('H'), note=draft['note'])
    for tag, name in [('V', 'variants'), ('C', 'printed_context')]:
        if tag in groups:
            pin[name] = [[part] for part in groups.pop(tag)]
    require(set(groups) == {str(i+1) for i in range(len(groups))}, 'Nonconsecutive senses')
    pin['senses'] = [groups[str(i+1)] for i in range(len(groups))]
    reg.genkai_scan_fields(pin, dict(row, index_id=key, heading=row['headword']), pages, GENKAI)
    return pin


def adjudicate(row, draft, item, page, scan, sha):
    bounds = draft['frame']
    image = reg.load_rgb_scan(scan)
    require(inside(bounds, *image.size), 'Invalid evidence frame')
    word = draft['word'].strip() or None
    pin = dict(outcome=draft['action'], headword=word, prior_headword_draft=row['headword'],
               prior_status=row['review_status'], page=row['page'], receipt_sha256=row['receipt_sha256'],
               image_sha256=sha, marker_bbox=item['marker'], xyxy=bounds,
               rgb_sha256=digest(image.crop(bounds).tobytes()), note=draft['note'])
    if draft.get('reading'):
        pin['reading'] = dict(quote=draft['reading'], xyxy=draft['ruby'])
        require(inside(draft['ruby'], *image.size), 'Invalid reading bounds')
    if draft.get('heading'):
        require(inside(draft['heading'], *image.size), 'Invalid heading bounds')
        pin['headword_xyxy'] = draft['heading']
    if 'abbreviation' in draft:
        require(isinstance(draft['abbreviation'], dict), 'Invalid Setsuyo abbreviation proof')
        pin['abbreviation'] = draft['abbreviation']
    reg.setsuyo_adjudicated_marker(pin, scan, row, page, sha, item['marker'])
    return pin


def compile_review(batch, *, verified_plan=None):
    version = batch['version']
    require(type(version) is int and version > 0, 'Invalid version')
    plan, rows = read_plan(version) if verified_plan is None else verified_plan
    require(plan == batch['plan'], 'Registration plan changed')
    if 'auto' in batch:
        from scripts.scan_auto import verify_saved
        verify_saved(batch, OUT)
    by_key = {row['key']: row for row in rows}
    drafts = {d['key']: d for d in batch['decisions']}
    require(drafts and len(drafts) == len(batch['decisions']), 'Empty or duplicate decisions')
    images = {}
    selected = [by_key[k] for k in drafts if k in by_key]
    numbers = {r['page'] for r in selected if r['dictionary'] == 'genkai'}
    if numbers:
        numbers.update(reg.next_spread(n) for n in list(numbers) if n < 632)
    pages = {p['page']: p for p in source_pages(load_profile('genkai'), sorted(numbers))} if numbers else {}
    setsuyo = {}
    if any(r['dictionary'] == 'setsuyo' for r in selected):
        setsuyo = {p['page']: (p, c) for p, c in setsuyo_original.source_pages()}

    @cache
    def checked_setsuyo_scan(n, sha):
        return setsuyo_original.image_path(*setsuyo[n], sha)

    items = {r['key']: r for r in source_records(selected, images, pages, setsuyo)}
    if drafts.keys() - by_key.keys():
        items.update((r['key'], r) for r in other_volumes(images) if r['key'] in drafts)
    require(drafts.keys() == items.keys(), 'Unknown, withdrawn or already processed candidate')
    output = {}
    resolved_holds = {}
    for k, item in items.items():
        item.pop('_positions', None)
        draft = drafts[k]
        n, pid = item['page'], item['pid']
        sha = images[f'{pid}/{n}']['sha']
        require(draft['receipt'] == item['receipt'] and draft['sha'] == sha and draft['note'].strip(), k)
        action = draft['action']
        if action == 'hold' or pid not in FILES:
            require(action == 'hold' or (action == 'memo' and draft.get('memo', '').strip()), 'Unsupported decision')
            output.setdefault('review-notes.json', {})[k] = dict(draft, source=item)
            continue
        require('auto' in batch or draft.get('inspected') is True, 'Visual confirmation required')
        if pid == '992954':
            require(action == 'transcribe', k)
            allowed_pages = {n, reg.next_spread(n)}
            for part in draft['parts']:
                page = part['page']
                require(type(page) is int and page in allowed_pages and page in pages, 'Incorrect source page')
                register_image(images, pid, page, GENKAI / f'{page}.jpg', part['sha'], pages[page])
            pin = transcribe(by_key[k], draft, pages, images)
        else:
            page, _canvas = setsuyo[n]
            require(action == 'non_headword' or draft.get('heading'), 'Missing headword bounds')
            prior = by_key[k]
            pin = adjudicate(prior, draft, item, page, checked_setsuyo_scan(n, sha), sha)
            if prior['result'] == 'registration_hold':
                require(draft.get('inspected') is True and 'auto' not in batch, 'Manual re-review required')
                resolved_holds[k] = prior['withdrawal']
        output.setdefault(FILES[pid].name, {})[k] = pin
    if resolved_holds:
        output[reg.SETSUYO_REGISTRATION_HOLDS.name] = reg.setsuyo_remaining_registration_holds(resolved_holds)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='mode', required=True)
    create = commands.add_parser('build')
    create.add_argument('version', type=int)
    create.add_argument('--dictionary', action='store_true', help='Match QA dictionaries via PGroonga without requiring OCR')
    create.add_argument('--qa', action='store_true', help='Show preliminary citation overlaps in the isolation DB')
    create.add_argument('--rehearse', action='store_true', help='Run the complete QA write and search checks, then roll back')
    create.add_argument('--vision', type=Path, help='Supplement with separately image-read AI transcriptions')
    create.add_argument('--auto', action='store_true', help='Apply calibrated source-bound corrections, keep unresolved holds')
    create.add_argument('--ocr', action='store_true', help='Check OCR against original scans with OpenCV and Metal')
    create.add_argument('--renderer', choices=('metal', 'cpu', 'compare', 'opencv'), help='Precompute thumbnails on macOS')
    validate = commands.add_parser('check')
    validate.add_argument('batch', type=Path)
    validate.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.mode == 'build':
        if (args.vision or args.rehearse) and not args.auto:
            parser.error('--vision and --rehearse require --auto')
        start = perf_counter()
        report = build(args.version, args.qa or args.auto, args.renderer, args.ocr, args.auto, args.vision, args.dictionary)
        if args.rehearse:
            prepared = perf_counter()
            rehearse(args.version, report)
            print(f'Preparation {prepared-start:.3f}s; total {perf_counter()-start:.3f}s')
    else:
        output = compile_review(load_json(args.batch))
        for filename, additions in output.items():
            save_immutable(args.output / filename, (json.dumps(additions, ensure_ascii=False, indent=2) + '\n').encode())
            print(filename, len(additions))


if __name__ == '__main__':
    main()
