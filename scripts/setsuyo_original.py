"""Offline extraction for the 1937 節用集 only. Never publishes or opens a database."""
import json
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from kokusho_etl import jisho_goi
from kokusho_etl.langextract.baseline import project_predictions
from kokusho_etl.langextract.corpus import line_regions
from kokusho_etl.ocr import prepare_pages
from kokusho_etl.providers import artifact, check_rights, source_config
from kokusho_etl.storage import canonical, digest, load_json, save_immutable
from scripts.fetch_printed_scans import image_url

PID = '3439535'
BATCH = 'd7a7d2ef47cd0279575c778349127e5604adb2e244fe351636b0aba311122561'
VERSION = 'setsuyo-original-1937-v1'
ROOT = Path('data/processed/setsuyo_original')
REVIEW = Path('docs/evidence/setsuyo_original_review.jsonl')
# 節用集終 on 106. 107 begins the supplementary lists of months and streets.
BODY = set(range(3, 107)) - {101}
SCANS = BODY | {101, 107}
KANJI = re.compile(r'[㐀-䶿一-鿿][㐀-䶿一-鿿々]{0,4}')


def edition_check():
    """Resolve public-table locations locally. No spelling is transferred between editions."""
    lock = load_json(jisho_goi.LOCK)['datasets']['bunmei']
    table = jisho_goi.parse_table(jisho_goi.load_object(lock['sha256']).decode())
    public, errors = jisho_goi.build_entries('bunmei', table)
    pids = {loc['pid'] for item in public for loc in item['locations']}
    for err in errors:
        for cell in err['row']['cells']:
            for link in cell['links']:
                if link.startswith('https://dl.ndl.go.jp/'):
                    pids.add(jisho_goi.ndl_location(link, '')['pid'])
    if pids != {'1286982'} or len(public) != 6244 or len(errors) != 1:
        raise ValueError('Recheck Bunmei edition coverage')
    existing = load_json(Path('docs/evidence/setsuyo-101.json'))
    if (existing['source_url'] != f'https://dl.ndl.go.jp/pid/{PID}/1/101'
            or existing['publication']['entries'] != 15):
        raise ValueError('Recheck existing image publication')
    return dict(public_edition=lock['title'], public_pids=sorted(pids),
                public_table_sha256=lock['sha256'], located_rows=len(public),
                held_rows=len(errors), excluded_original_page=101,
                existing_entries=existing['publication']['entries'],
                existing_held=existing['metrics']['held'])


def source_pages():
    source = source_config('ndl', PID)
    batch = load_json(Path('data/raw/batches') / f'{BATCH}.json')
    for record in (source, batch['source']):
        check_rights(record)
        if (record['external_id'] != PID or record['rights'] != 'PDM'
                or record['edition_label'] != '本文 · 育徳財団 · 1937'):
            raise ValueError('Unexpected edition or rights')
    if digest(canonical(batch)) != BATCH:
        raise ValueError('Batch changed')
    raw = json.loads(artifact(batch, 'fulltext.json'))
    manifest = json.loads(artifact(batch, 'manifest.json'))
    meta = {m['label']: m['value'] for m in manifest['metadata']}
    if (manifest['@id'] != source['iiif_manifest_url']
            or meta.get('Persistent ID') != f'info:ndljp/pid/{PID}'
            or meta.get('Title') != '節用集.本文' or meta.get('Publisher') != '育徳財団'
            or meta.get('Publication Date') != '昭和12'
            or [m['value'] for m in manifest['metadata'] if m['label'] == 'Access Restrictions'] != ['PDM']):
        raise ValueError('Manifest mismatch')
    rows = prepare_pages(source, raw, manifest)
    canvases = {c['@id']: c for c in manifest['sequences'][0]['canvases']}
    if len(rows) != 115:
        raise ValueError('Incomplete 1937 volume')
    for (pid, source_id, n, text, url, cid), row in zip(rows, raw['list'], strict=True):
        canvas = canvases[cid]
        boxes = line_regions(text, row['coordjson'], canvas)
        if text.strip() and not boxes:
            raise ValueError(f'Unaligned OCR on {n}')
        page = dict(id=pid, source_id=source_id, page=n, raw_text=text, source_url=url,
                    iiif_canvas_id=cid, batch_id=BATCH, input_sha256=digest(text.encode()),
                    line_regions=boxes)
        yield page, canvas


def image_location(page, canvas, pin):
    """Check the pinned scan metadata and return the local image location."""
    n = page['page']
    url = image_url(canvas, page)
    if n in (101, 103):
        ref = load_json(Path('config/extraction/setsuyo-101.json'))
        if pin != ref['image_sha256' if n == 101 else 'example_image_sha256']:
            raise ValueError('Existing scan differs from image transcription')
        path = Path('data/processed/setsuyo-3439535') / f'{n}.jpg'
    else:
        path = ROOT / 'iiif' / f'{n}.jpg'
        if load_json(path.with_suffix('.iiif.json')) != dict(
                canvas=page['iiif_canvas_id'], url=url, batch_id=BATCH,
                ocr_sha256=page['input_sha256'], sha256=pin):
            raise ValueError(f'Scan receipt differs on {n}')
    return path


def image_path(page, canvas, pin):
    path = image_location(page, canvas, pin)
    if digest(path.read_bytes()) != pin:
        raise ValueError(f"Image changed on {page['page']}")
    return path


def mark_components(points):
    """8-connected red components at quarter scale. Return full-size image rectangles."""
    while points:
        stack = [points.pop()]
        pixels = []
        while stack:
            x, y = stack.pop()
            pixels.append((x, y))
            for u in range(x-1, x+2):
                for v in range(y-1, y+2):
                    if (u, v) in points:
                        points.remove((u, v))
                        stack.append((u, v))
        if len(pixels) < 15:
            continue
        xs, ys = zip(*pixels)
        x, y = 4*min(xs), 4*min(ys)
        w, h = 4*(max(xs)-min(xs)+1), 4*(max(ys)-min(ys)+1)
        # Exclude running headings, vertical red joins and tiny specks.
        if 260 <= x <= 4120 and 400 <= y <= 2430 and 24 <= w <= 76 and 12 <= h <= 48 and w >= h:
            yield (x+w//2, y+h//2), [x, y, w, h]


def markers(path, canvas):
    data = subprocess.check_output(['djpeg', '-scale', '1/4', '-rgb', str(path)])
    magic, dims, maxval, rgb = data.split(b'\n', 3)
    width, height = map(int, dims.split())
    if (magic != b'P6' or maxval != b'255' or len(rgb) != width*height*3
            or [width, height] != [(canvas[k]+3)//4 for k in ('width', 'height')]):
        raise ValueError('Decoded scan and IIIF dimensions differ')
    pixels = zip(rgb[::3], rgb[1::3], rgb[2::3])
    red = {(i % width, i // width) for i, (r, g, b) in enumerate(pixels)
           if r > 128 and r-g > 53 and r-b > 72}
    components = list(mark_components(red))
    if len(dict(components)) != len(components):
        raise ValueError('Duplicate marker centres')
    return dict(sorted(components, key=lambda pair: (-pair[0][0], pair[0][1])))


def align(page, marks):
    """Find possible heading starts by character pitch, bounded by the next red dot."""
    candidates = defaultdict(list)
    seen = set()
    for a, b, x, y, right, bottom in page['line_regions']:
        if (x, y, right, bottom) in seen:
            continue
        seen.add((x, y, right, bottom))
        height = bottom - y
        if not 90 <= right-x <= 270 or not 76 <= height/(b-a) <= 190:
            continue
        near = sorted((v, u) for u, v in marks
                      if 9 <= u-x <= 161 and u < right+10 and y-45 <= v < bottom-54)
        for i, (v, u) in enumerate(near):
            start = a + max(0, round((v-y)*(b-a)/height))
            end = a + round((near[i+1][0]-y)*(b-a)/height) if i+1 < len(near) else b
            quote = page['raw_text'][start:end]
            if abs(y+height*(start-a)/(b-a)-v) <= 54 and KANJI.fullmatch(quote):
                candidates[u, v].append((start, quote))
    return candidates


def citation(page, field, start, quote):
    end = start + len(quote)
    if not quote or start < 0 or page['raw_text'][start:end] != quote:
        raise ValueError('Field differs from original OCR')
    # A subspan inherits the source OCR box, never a guessed glyph rectangle.
    (x, y, right, bottom), = [box[2:] for box in page['line_regions']
                              if box[0] <= start and end <= box[1]]
    return dict(page_id=page['id'], page=page['page'], field=field,
                start=start, end=end, quote=quote, bbox=[x, y, right-x, bottom-y],
                source_url=page['source_url'], canvas_id=page['iiif_canvas_id'])


def extract(page, marks, heads):
    """A marker and an image-checked exact OCR span are both necessary, neither alone suffices."""
    if (page['page'] not in BODY or page['source_id'] != PID
            or page['id'] != f'{PID}_{page["page"]}'):
        raise ValueError('Out of scope')
    candidates = align(page, marks)
    selected = set()
    claimed = set()
    entries, held = [], []
    for x, y, start, head, *extra in heads:
        fields = extra[0] if extra else {}
        if len(extra) > 1 or fields.keys() - {'reading', 'definition'}:
            raise ValueError('Unknown field in review')
        # A single box can include both 小師 and its smaller gloss 弟子.
        phrase = head
        if 'definition' in fields and fields['definition'][0] == start + len(head):
            phrase += fields['definition'][1]
        if ((x, y) in selected or (x, y) not in marks or len(head) < 2
                or not any(a == start and q in {head, phrase} for a, q in candidates[x, y])):
            raise ValueError(f'Unmatched or reused heading at {page["id"]} {x},{y} {head}')
        selected.add((x, y))
        parts = [citation(page, 'headword', start, head)]
        for name, (a, q) in fields.items():
            part = citation(page, name, a, q)
            left, top, width, _ = part['bbox']
            dx, dy = left + width/2 - x, top - y
            if name == 'reading':
                nearby = 28 < dx < 139 and -38 < dy < 87 and re.fullmatch(r'[ァ-ヺヽヾー]+', q)
            elif part['bbox'] == parts[0]['bbox']:
                nearby = a == start+len(head)
            else:
                nearby = -84 < dx < 95 and 65*len(head) <= dy <= 165*len(head)
            if not nearby:
                raise ValueError('Field is outside this heading')
            parts.append(part)
        for c in parts:
            span = set(range(c['start'], c['end']))
            if claimed & span:
                raise ValueError('Source characters claimed twice')
            claimed.update(span)
        senses = ([dict(label=None, definition_original=fields['definition'][1])]
                  if 'definition' in fields else [])
        entries.append(dict(id=f'{page["id"]}_{x}_{y}', source_id=PID, page=page['page'],
                            headword=head, headword_original=head, written_form=head,
                            reading=fields['reading'][1] if 'reading' in fields else None,
                            part_of_speech=None, senses=senses, marker_bbox=marks[x, y],
                            original_text=''.join(c['quote'] for c in parts), citations=parts,
                            parser_version=VERSION, status='machine_extracted', ocr_status='uncorrected'))
    for xy, bbox in marks.items():
        if xy in selected:
            continue
        choices = candidates.get(xy, [])
        if not choices:
            reason = 'no_aligned_kanji_span'
        elif len(choices) > 1:
            reason = 'competing_ocr_boxes'
        elif len(choices[0][1]) == 1:
            reason = 'single_character_boundary_unverified'
        else:
            reason = 'glyph_or_boundary_unconfirmed'
        held.append(dict(page_id=page['id'], page=page['page'], source_id=PID,
                         source_url=page['source_url'], canvas_id=page['iiif_canvas_id'],
                         marker_bbox=bbox, reason=reason,
                         candidates=[citation(page, 'candidate', a, q) for a, q in choices]))
    return entries, held, sum(len(q) > 1 for options in candidates.values() for _, q in options)


def generate():
    versions = edition_check()
    ledger = [json.loads(row) for row in REVIEW.read_bytes().splitlines()]
    if [r['page'] for r in ledger] != sorted(SCANS) or any(
            r['heads'] for r in ledger if r['page'] not in BODY):
        raise ValueError('Incomplete or overlapping scan ledger')
    review = {r['page']: r for r in ledger}
    pages, entries, held = [], [], []
    for page, canvas in source_pages():
        n = page['page']
        if n in SCANS:
            page['image_sha256'] = review[n]['sha256']
            path = image_path(page, canvas, page['image_sha256'])
        if n in BODY:
            marks = markers(path, canvas)
            new, pending, multi = extract(page, marks, review[n]['heads'])
            entries.extend(new)
            held.extend(pending)
            page.update(scope='body', markers=len(marks), entries=len(new),
                        held=len(pending), multi_character_proposals=multi)
        elif n == 101:
            page.update(scope='already_published_page')
        elif 107 <= n <= 110:
            page.update(scope='supplement_held')
        else:
            page.update(scope='outside_body')
        pages.append(page)
    _, audit = project_predictions(entries, pages)
    if audit['issues']:
        raise ValueError('Field provenance check failed')
    counts = dict(pages=len(pages), text_pages=sum(bool(p['raw_text'].strip()) for p in pages),
                  characters=sum(len(p['raw_text']) for p in pages), images=len(ledger),
                  scopes=dict(Counter(p['scope'] for p in pages)),
                  body_pages_with_entries=len({e['page'] for e in entries}),
                  markers=sum(p.get('markers', 0) for p in pages),
                  multi_character_proposals=sum(p.get('multi_character_proposals', 0) for p in pages),
                  entries=len(entries), with_reading=sum(bool(e['reading']) for e in entries),
                  with_definition=sum(bool(e['senses']) for e in entries),
                  held_markers=len(held), reasons=dict(Counter(h['reason'] for h in held)))
    if counts['markers'] != len(entries)+len(held):
        raise ValueError('Incomplete marker accounting')
    output = {'entries': entries, 'held': held, 'pages': pages}
    report = dict(source_id=PID, batch_id=BATCH, parser=VERSION, editions=versions,
                  review_sha256=digest(REVIEW.read_bytes()), counts=counts, audit=audit,
                  sha256={})
    return output, report


def main():
    output, report = generate()
    for name, records in output.items():
        data = b''.join(canonical(r)+b'\n' for r in records)
        save_immutable(ROOT / f'{name}.jsonl', data)
        report['sha256'][name] = digest(data)
    save_immutable(ROOT / 'report.json', canonical(report)+b'\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
