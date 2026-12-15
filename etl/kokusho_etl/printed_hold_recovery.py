"""Reconcile v5 held headers into an offline, additive review set. Never publish."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from . import structured
from .ocr import prepare_pages
from .providers import artifact
from .provisional import public_detail, read_structured_artifact, retained_source
from .storage import canonical, digest, save_immutable

PIDS = ('863016', '1870620', '1870644', '1870670', '1870700', '1870727')
OUT = Path('data/processed/printed_hold_recovery')
VERSION = 'printed-hold-recovery-v1'
KANA = re.compile(r'[ぁ-ゖゝゞ]+')
# The first '(' in this OCR represents a mark over the first kana. Only
# consume it in front of a complete reading, paired spelling and POS.
JIRIN = re.compile(
    r'\(([ぁ-ゖゝゞ]+(?:[-－・·][ぁ-ゖゝゞ]+)*)'
    r'(?:\[([一-龥々]{1,12})\]|「([一-龥々]{1,12})」|〔([一-龥々]{1,12})〕)'
    r'\((名|副|形|感|代|接頭|接尾)\)'
)
TITLE = re.compile(r'([ぁ-ゖゝゞ]{2,5})[-－・]([ぁ-ゖゝゞ]{2,5})')
# Fail closed on image/OCR disagreements found during development. See
# docs/evidence/printed_hold_recovery.md for the crops and readings.
EXCLUDED_PAGES = {('863016', 51): 'existing_lx', ('863016', 52): 'existing_lx',
                  ('863016', 53): 'existing_lx', ('863016', 326): 'image_disagreement'}
EXCLUDED_HEADS = {
    '863016_422_2423_526', '863016_422_2869_518', '863016_815_2279_454',
    '1870670_483_4972_559', '1870727_256_3936_654', '1870644_340_4336_584',
    '863016_422_1012_591', '863016_815_1245_1869', '1870620_29_4728_2321',
    '1870644_340_4321_3151', '863016_422_2025_541',
}
# Keys checked directly on the cited images. This is positive evidence only
# for the heading, never a waiver of layout, body or overlap checks.
IMAGE_KEYS = {
    '863016_422_2745_518': ('せいか', '正價'),
    '863016_422_2670_521': ('せいか', '勢家'),
    '863016_422_1255_584': ('せいき', '制規'),
    '863016_422_1214_586': ('せいき', '星輝'),
    '1870620_29_4773_3153': ('あきのたもと', '秋袂'),
    '1870644_340_5202_598': ('こころのはり', '心針'),
    '1870670_483_5490_559': ('たまのかんばせ', '玉顏'),
    '1870700_412_4715_591': ('はなのこずゑ', '花梢'),
    '1870727_256_4043_654': ('むねがやける', '胸燒'),
}


def split_reading(tokens):
    """Dainihon prints bold kana groups, a separate spelling, then small text."""
    i = 0
    while i < len(tokens) and KANA.fullmatch(tokens[i]['quote']):
        i += 1
    if not 2 <= i <= 5 or len(tokens) < i + 2 or len(tokens[0]['quote']) < 2:
        return None
    written = tokens[i]['quote']
    if not re.fullmatch(r'[一-龥々]{2,8}', written) or written in structured.POS_TOKENS:
        return None
    # Vertical boxes are aligned and close. The spelling must be separate,
    # with visible space on both sides. Do not interpret a damaged POS as text.
    if len(tokens[i + 1]['quote']) < 3 or tokens[i + 1]['quote'][0] in '〓■○●曰':
        return None
    for j, (a, b) in enumerate(zip(tokens, tokens[1:i+2]), 1):
        x, y, w, h = a['bbox']
        nx, ny, nw, _ = b['bbox']
        gap = (ny - y - h) / max(w, nw)
        if abs(x - nx) > .45 * max(w, nw) or not (.1 if j >= i else -.12) <= gap <= .9:
            return None
    reading = ''.join(t['quote'] for t in tokens[:i])
    return reading, written, None, len(reading) + len(written)


def candidate(line, kind):
    if not line['at_head_indent'] or not line['segments']:
        return None
    if kind == 'jirin':
        match = JIRIN.match(line['text'])
        if not match:
            return None
        original, a, b, c, pos = match.groups()
        written = a or b or c
        end = match.end()
        method = 'jirin_marked_heading'
    elif kind == 'dainihon':
        result = split_reading(line['segments'])
        if not result:
            return None
        original, written, pos, end = result
        method = 'dainihon_grouped_kana'
    else:
        return None
    reading = re.sub('[-－・·]', '', original)
    if not 2 <= len(reading) <= 24:
        return None
    return dict(headword=written, written_form=written, reading=reading,
                headword_original=original, part_of_speech=pos,
                heading_method=method, header_end=end)


def held_indices(lines, kind, expected):
    """Locate old records by ordered occurrence, even when the same kana repeats."""
    found = []
    starts = []
    for i, line in enumerate(lines):
        if not line['at_head_indent']:
            continue
        if structured.parse_heading(line, kind):
            starts.append(i)
            continue
        first = line['segments'][0]
        text = first['quote']
        if ((len(text) > 1 and re.fullmatch(r'[{〔]?[ぁ-ゖゝゞー]+(?:[-－・][ぁ-ゖゝゞー]+)*', text))
                or structured.POS.search(line['text'], 0, 65)):
            found.append((i, text))
            starts.append(i)
    if [t for _, t in found] != [x['text'] for x in expected]:
        raise ValueError('v5 held heading sequence changed')
    return [i for i, _ in found], dict(zip(starts, starts[1:]))


def neighbours(lines, heads, kind, width):
    """Require corroboration from a page-local repeated stem or a running title."""
    if kind == 'dainihon':
        keys = {i: (lines[i]['segments'][0]['quote'], h['headword'][0])
                for i, h in heads.items()}
        support = Counter(keys.values())
        return {i for i, (stem, glyph) in keys.items() if support[stem, glyph] >= 2
                and support[stem, glyph] * 2 > sum(n for (s, g), n in support.items()
                                                  if g == glyph)}
    titles = []
    for line in lines:
        for s in line['segments']:
            x, y, _, _ = s['bbox']
            m = TITLE.fullmatch(s['quote'])
            if m and (x < .18 * width or x > .78 * width):
                titles.append((x, y, {m[1][:2], m[2][:2]}))
    supported = set()
    for i, h in heads.items():
        x, y, _, _ = lines[i]['segments'][0]['bbox']
        if any((tx >= .48 * width) == (x >= .48 * width) and abs(ty-y) <= 190
               and h['reading'][:2] in prefixes for tx, ty, prefixes in titles):
            supported.add(i)
    return supported


def boundary(lines, i, stop, width):
    """Only traverse adjacent body columns ending before a known same-tier start."""
    if stop is None or stop - i > 7:
        return False
    x0, y0, w0, _ = lines[i]['segments'][0]['bbox']
    _, final_y, _, _ = lines[stop]['segments'][0]['bbox']
    if abs(y0 - final_y) > w0:
        return False
    for j in range(i+1, stop+1):
        x, y, w, _ = lines[j]['segments'][0]['bbox']
        prev_x = lines[j-1]['segments'][0]['bbox'][0]
        if ((x0 >= .48*width) != (x >= .48*width) or abs(y-y0) > 3*w
                or not .5*w <= prev_x-x <= 1.8*w):
            return False
        heading_y = y0 + (final_y - y0) * (j-i)/(stop-i)
        # On curved leaves a second heading can miss the global indent.
        # Treat a new kana box or POS as a stop even in an indented column.
        first = lines[j]['segments'][0]['quote']
        if j < stop and (lines[j]['at_head_indent'] or y < heading_y + .4*w0
                         or KANA.fullmatch(first) or structured.POS.search(lines[j]['text'])):
            return False
    for line in lines[i:stop]:
        # An OCR box lying inside the previous box can be the definition
        # of another heading. Never append it as a second clause.
        for a, b in zip(line['segments'], line['segments'][1:]):
            _, y, w, h = a['bbox']
            if b['bbox'][1] < y + h - .12*w:
                return False
    return True


def definition_ok(text):
    """Leave number markers, annotations, fragments and unbalanced quotes held."""
    if len(text) < 3 or not text.endswith(('。', '」')) or not re.fullmatch(
            r'[一-龥々〆ぁ-ゖゝゞァ-ヺー。、・「」()\n]+', text):
        return False
    if structured.NUMBER.search(text) or text[0] in '。、・」)' or '「」' in text:
        return False
    expected = []
    for c in text:
        if c in '「(':
            expected.append('」' if c == '「' else ')')
        elif c in '」)' and (not expected or expected.pop() != c):
            return False
    return not expected


def corroboration(uid, kind, heading, body, comparative_keys):
    pair = heading['reading'], heading['headword']
    if uid in IMAGE_KEYS:
        if IMAGE_KEYS[uid] != pair:
            raise ValueError('Image-checked heading has changed')
        return 'image_key'
    if kind == 'jirin':
        # A second OCR witness may only corroborate the key. Neither word
        # forms nor text, part of speech or senses are copied across works.
        if pair in comparative_keys:
            return 'dainihon_v5_pair'
    elif heading['headword'][-1] in body:
        return 'written_tail_repeated'
    return None


def recover_page(pid, row, canvas, expected, occupied, known, comparative_keys):
    kind = structured.ADAPTERS[pid][0]
    lines = structured.coordinate_lines(row, canvas, structured.ADAPTERS[pid])
    held, following = held_indices(lines, kind, expected)
    heads = {i: h for i in held if (h := candidate(lines[i], kind))}
    supported = neighbours(lines, heads, kind, canvas['width'])
    pairs = Counter((h['reading'], h['headword']) for h in heads.values())
    page = row['page']
    recovered, pending = [], []
    for i, old in zip(held, expected):
        seg = lines[i]['segments'][0]
        x, y, _, _ = map(int, seg['bbox'])
        uid = f'{pid}_{page}_{x}_{y}'
        h = heads.get(i)
        stop = following.get(i)
        reason = EXCLUDED_PAGES.get((pid, page))
        if not reason:
            if uid in EXCLUDED_HEADS:
                reason = 'image_disagreement'
            elif not h:
                reason = 'unsupported_heading'
            elif i not in supported:
                reason = 'no_local_support'
            elif ((h['reading'], h['headword']) in known or
                  pairs[h['reading'], h['headword']] != 1):
                reason = 'duplicate_pair'
            elif (h['header_end'] >= len(lines[i]['text'])
                  or not boundary(lines, i, stop, canvas['width'])
                  or (stop in held and stop not in heads)):
                reason = 'ambiguous_boundary'
        proposal = {}
        if not reason:
            sections = lines[i:stop]
            original = '\n'.join(l['text'] for l in sections)
            definition = original[h['header_end']:].strip()
            citations = [dict(c, canvas_id=canvas['@id']) for l in sections for c in l['segments']]
            boxes = {tuple(c['bbox']) for c in citations}
            support = corroboration(uid, kind, h, definition, comparative_keys)
            if len(boxes) < len(citations) or any(
                    a['start'] < c['end'] and c['start'] < a['end'] or a['bbox'] == c['bbox']
                    for a in occupied for c in citations):
                reason = 'occupied_or_duplicate_evidence'
            elif not definition_ok(definition):
                reason = 'ambiguous_body'
            elif not support:
                reason = 'unconfirmed_ocr'
                proposal = dict(proposed_key=h, citations=citations)
            else:
                if any(row['contents'][c['start']:c['end']] != c['quote'] for c in citations):
                    raise ValueError('Citation mismatch')
                recovered.append(dict(h, id=uid, source_id=pid, page=page,
                                      original_text=original, citations=citations,
                                      senses=structured.split_senses(definition),
                                      ocr_status='uncorrected', status='machine_extracted',
                                      parser_version=VERSION, old_ordinal=old['old_ordinal'],
                                      corroboration=support))
                if support == 'dainihon_v5_pair':
                    recovered[-1]['comparison_ids'] = comparative_keys[h['reading'], h['headword']]
                occupied.extend(citations)
        if reason:
            pending.append(dict(old, recovery_reason=reason, first_segment=seg, **proposal))
    return recovered, pending


def comparison_index(volumes):
    keys = defaultdict(list)
    for pid in PIDS[1:]:
        raw = read_structured_artifact(Path('data/processed/structured'), volumes[pid]['artifact_id'])
        source = json.loads(raw)
        if source['source_id'] != pid:
            raise ValueError('Wrong comparison source')
        for e in source['entries']:
            keys[e['reading'], e['headword']].append(e['id'])
    return keys


def recover_volume(audit, comparative_keys):
    pid = audit['source_id']
    if pid not in PIDS:
        raise ValueError('Unsupported edition')
    old, identity = retained_source(pid, audit['artifact_id'])
    if (old['parser_sha256'] != digest(Path(structured.__file__).read_bytes())
            or old['artifact_sha256'] != audit['ocr_artifact_sha256']
            or len(old['unresolved']) != audit['unresolved_records']
            or len(old['entries']) != audit['entries']):
        raise ValueError('Extraction baseline has changed')
    raw = (Path('data/raw/batches') / (old['batch_id'] + '.json')).read_bytes()
    if digest(raw) != old['batch_id']:
        raise ValueError('Input batch has changed')
    batch = json.loads(raw)
    manifest = json.loads(artifact(batch, 'manifest.json'))
    text = artifact(batch, 'fulltext.json')
    if digest(text) != old['artifact_sha256'] or manifest['@id'] != old['source']['iiif_manifest_url']:
        raise ValueError('Different source')
    ocr = json.loads(text)
    if len(prepare_pages(old['source'], ocr, manifest)) != audit['ocr_pages']:
        raise ValueError('OCR inventory has changed')
    canvases = {int(c['label']): c for c in manifest['sequences'][0]['canvases']}
    expected, occupied, known = defaultdict(list), defaultdict(list), defaultdict(set)
    entries, pending = [], []
    for n, item in enumerate(old['unresolved']):
        item = dict(item, old_ordinal=n)
        if item['reason'] == 'unresolved_heading':
            expected[item['page_id']].append(item)
        elif item['reason'] == 'incomplete_or_ambiguous_boundary':
            pending.append(dict(item, recovery_reason='previous_boundary'))
        else:
            raise ValueError('Unexpected legacy failure')
    for e in old['entries']:
        known[e['page']].add((e['reading'], e['headword']))
        for c in e['citations']:
            occupied[c['page']].append(c)
    for row in ocr['list']:
        page = row['page']
        if canvases[page]['@id'] != f'https://dl.ndl.go.jp/api/iiif/{pid}/canvas/{page}':
            raise ValueError('Unexpected canvas')
        added, held = recover_page(pid, row, canvases[page], expected[row['id']],
                                   occupied[page], known[page], comparative_keys)
        entries.extend(added)
        pending.extend(held)
    if sorted(x['old_ordinal'] for x in entries + pending) != list(range(len(old['unresolved']))):
        raise ValueError('Unaccounted or duplicate decision')
    result = dict(source_id=pid, source=old['source'], batch_id=old['batch_id'],
                  artifact_sha256=old['artifact_sha256'], baseline=identity,
                  parser_version=VERSION, parser_sha256=digest(Path(__file__).read_bytes()),
                  scope='additive_review_only', entries=entries, unresolved=pending)
    data = canonical(result)
    sha = digest(data)
    source = dict(old['source'], id=pid)
    ids = {public_detail(e, source, identity)['id'] for e in old['entries']}
    for e in entries:
        d = public_detail(e, source, sha)
        if d['id'] in ids or not d['senses'][0]['citations']:
            raise ValueError('Conflicting public ID or missing citations')
        ids.add(d['id'])
    save_immutable(OUT / pid / (sha + '.json'), data)
    return dict(source_id=pid, edition_label=source['edition_label'],
                baseline=identity, artifact_id=sha, batch_id=old['batch_id'],
                ocr_sha256=old['artifact_sha256'], pages=len(canvases), old_entries=len(old['entries']),
                old_holds=len(old['unresolved']), candidates=len(entries),
                candidate_pages=len({e['page'] for e in entries}), remaining_holds=len(pending),
                hold_reasons=dict(Counter(x['recovery_reason'] for x in pending)),
                corroboration=dict(Counter(e['corroboration'] for e in entries)),
                citations=sum(len(e['citations']) for e in entries))


def main():
    audit = json.loads(Path('docs/evidence/dictionary-coverage.json').read_bytes())
    volumes = {v['source_id']: v for v in audit['volumes']}
    keys = comparison_index(volumes)
    report = dict(scope='v5 OCR hold decisions, offline only. Counts do not measure missing words.',
                  parser_sha256=digest(Path(__file__).read_bytes()),
                  baseline_parser_sha256=digest(Path(structured.__file__).read_bytes()),
                  volumes=[recover_volume(volumes[pid], keys) for pid in PIDS])
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
