"""Reconcile a genkai_proof_snapshot.sql export with receipt-bound OCR profiles.

Produce review inputs only. The normal live partition checks still own publication.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from hashlib import sha256
import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from time import perf_counter

from kokusho_etl.langextract.corpus import load_profile, source_pages
from scripts.plan_genkai_review_batches import checked_ranges, legacy_routes, simple_ranges, write_jsonl


def snapshot(path, *, checksum=None):
    pending, old = {}, {}
    end = None
    decode = json.JSONDecoder().decode
    with path.open('rb') as stream:
        for line in stream:
            if checksum is not None:
                checksum.update(line)
            kind, *row = decode(line.decode('utf-8'))
            if end is not None:
                raise ValueError('Trailing snapshot rows')
            if kind == 'end':
                end, = row
                continue
            if kind not in ('pending', 'old'):
                raise ValueError(kind)
            dest = pending if kind == 'pending' else old
            key, *values = row
            if key in dest:
                raise ValueError(f'Duplicate snapshot row {key}')
            dest[key] = values
    if end != len(pending) or not old:
        raise ValueError('Incomplete snapshot')
    return pending, old


def profiles(path, pending):
    rows = {}
    with path.open() as stream:
        for row in map(json.loads, stream):
            key = row['key']
            if key in pending:
                if key in rows:
                    raise ValueError(f'Duplicate profile {key}')
                rows[key] = row
    return rows


def tasks_for(pending, rows, pages):
    tasks = []
    for key, (_, _, _, _, spans) in pending.items():
        parts = rows.get(key, {}).get('parts', [])
        body = [dict(page=p['page'], start=p['char_start'], end=p['char_end']) for p in parts]
        task = dict(key=key, index_spans=spans, body_spans=body)
        checked_ranges(task, spans, pages)
        tasks.append(task)
    return tasks


def ranges(old, pages=None):
    for previous, (owner, heading, _, _, citations) in old.items():
        for citation in citations:
            if citation is None or (pages is not None and citation[0] not in pages):
                continue
            page, start, end, _, _, boxes = citation
            for a, b in boxes or [(start, end)]:
                if a is not None and b is not None:
                    yield page, a, b, previous, heading, owner


def overlaps(tasks, old):
    # Bucket the candidate intervals, never the full volume. A match in two
    # buckets or in several senses is still just one edge in the owner graph.
    by_page = defaultdict(lambda: defaultdict(list))
    for task in tasks:
        for page, a, b in simple_ranges(task):
            index = by_page[page]
            for block in range(a // 64, (b-1) // 64 + 1):
                index[block].append((a, b, task['key']))
    seen = set()
    for page, a, b, previous, heading, owner in ranges(old, by_page):
        index = by_page[page]
        for block in range(a // 64, (b-1) // 64 + 1):
            for start, end, key in index.get(block, ()):
                if start < b and a < end and key != owner and (key, previous) not in seen:
                    seen.add((key, previous))
                    yield key, previous, heading, owner, page, a, b


def receipt(path):
    raw = path.read_bytes()
    return sha256(raw).hexdigest(), json.loads(raw)


def verified(row, live, read):
    n, reading, head, _, _ = live
    if (row['page'], row['reading'], (row['headword'] or reading).split(';')[0]) != (n, reading, head):
        return False
    name = row['receipt']
    if Path(name).name != name or not row['image_sha256']:
        return False
    digest, data = read(name)
    i = row['receipt_ordinal']
    if (digest != row['receipt_sha256'] or data.get('image_sha256') != row['image_sha256']
            or type(i) is not int or not 0 <= i < len(data.get('records', []))):
        return False
    record = data['records'][i]
    idx = record['index']
    return (idx['index_id'] == row['key'] and idx['page'] == n and idx['reading'] == reading
            and idx['heading'] == row['headword'] and record['status'] == row['status']
            and record.get('checked_excerpt') == row['review'])


def box_index(page):
    result = {}
    for i, (a, b, *rect) in enumerate(page['line_regions']):
        result[a, b] = None if (a, b) in result else (i, rect)
    return result


def bind(row, page, boxes):
    parts = row['parts']
    if not parts or ''.join(p['raw_text'] for p in parts) != row['source_text']:
        return None
    locations = {}
    for p in parts:
        a, b = p['char_start'], p['char_end']
        hit = boxes.get((a, b))
        x, y, w, h = p['image_region']
        if (not hit or (a, b) in locations or hit[1] != [x, y, x+w, y+h]
                or p['page'] != page['page'] or p['source_id'] != '992954'
                or p['source_url'] != page['source_url'] or p['iiif_canvas_id'] != page['iiif_canvas_id']
                or page['raw_text'][a:b] != p['raw_text']):
            return None
        locations[a, b] = hit[0]
    return locations


def classify(group, old, rows, bindings):
    keys = group['keys']
    if any(k not in bindings for k in keys):
        return 'check_proof'
    if not group['previous']:
        return 'independent'
    if len(group['previous']) != 1:
        return 'multiple_owners'
    previous = group['previous'][0]['id']
    owner, _, _, kind, citations = old[previous]
    if owner is not None or kind != 'legacy':
        return 'protected'
    claims = {}
    for k in keys:
        for part in rows[k]['parts']:
            span = (part['page'], part['char_start'], part['char_end'])
            if span in claims:
                return 'shared_box'
            claims[span] = (k, part)
    assignments = defaultdict(list)
    used = set()
    for c in citations:
        if not c or not c[4] or c[5] is not None:
            return 'check_geometry'
        span = tuple(c[:3])
        if span in used or span not in claims or claims[span][1]['raw_text'] != c[3]:
            return 'check_boundary'
        used.add(span)
        k, part = claims[span]
        bbox, url, canvas = c[4]
        if (bbox != part['image_region'] or url != part['source_url']
                or canvas not in (None, part['iiif_canvas_id'])):
            return 'check_geometry'
        assignments[k].append([span[0], bindings[k][span[1:]]])
    if set(assignments) != set(keys):
        return 'check_boundary'
    group['old_boxes'] = dict(assignments)
    return 'partition'


def draft(row):
    """Use literal OCR for fragments, even when the receipt is a paraphrase."""
    body = row['review']
    text = row['source_text']
    head = row['headword'].split(';')[0]
    if not body or not head or row['status'] != 'draft':
        return None
    cut = text.find(head) + len(head)
    if cut < len(head) or cut > 65 or len(text) - cut < 3:
        return None
    # A repeated headword is ambiguous unless anchored at the exact receipt boundary.
    if text.endswith(head + body):
        cut = len(text) - len(body)
    elif (text.count(head) != 1 or not (
            (len(body) >= 4 and text.startswith(body[:4], cut)) or
            re.search(r'[(](?:名|形|副|自動|他動|接頭|接尾|代名|感|數|動|助動)[^)]{0,8}[)](?:[(]規[^)]{0,10}[)])? *$',
                      text[:cut-len(head)]))):
        return None
    prefix, suffix = [], []
    offset = 0
    for i, part in enumerate(row['parts']):
        raw = part['raw_text']
        at = cut - offset
        if 0 < at < len(raw):
            prefix.append([i, raw[:at], 0, at])
            suffix.append([i, raw[at:], at, len(raw)])
        else:
            (prefix if at > 0 else suffix).append([i, raw])
        offset += len(raw)
    return dict(h=prefix, s=[suffix])


def review_inputs(groups, rows, suggestions):
    by_page = defaultdict(list)
    for group in groups:
        if group['review'] not in ('partition', 'independent'):
            continue
        for key in group['keys']:
            row = rows[key]
            citations = []
            for part in row['parts']:
                x, y, w, h = part['image_region']
                citations.append(dict(page=row['page'], start=part['char_start'], end=part['char_end'],
                                      xyxy=[x, y, x+w, y+h], canvas_id=part['iiif_canvas_id'],
                                      quote=part['raw_text']))
            item = dict(key=key, index_id=key, headword=row['headword'], reading=row['reading'],
                        citations=citations, group=group['keys'], previous=group['previous'],
                        old_boxes=group.get('old_boxes', {}).get(key, []), draft_text=row['review'],
                        receipt=row['receipt'], receipt_sha256=row['receipt_sha256'],
                        receipt_ordinal=row['receipt_ordinal'], review_state='unreviewed')
            if key in suggestions:
                raw = ''.join(piece[1] for piece in suggestions[key]['s'][0])
                edits = SequenceMatcher(None, raw, row['review'], autojunk=False).get_opcodes()
                item['body_differences'] = [[a, b, raw[a:b], row['review'][c:d]]
                                            for op, a, b, c, d in edits if op != 'equal']
            by_page[row['page']].append(item)
    for page, items in sorted(by_page.items(), key=lambda t: (-len(t[1]), t[0])):
        yield dict(page=page, items=items)


def image_hashes(scans, numbers, workers):
    def check(n):
        return n, sha256((scans / f'{n}.jpg').read_bytes()).hexdigest()
    with ThreadPoolExecutor(workers) as pool:
        return dict(pool.map(check, sorted(set(numbers))))


def plan(args):
    start = perf_counter()
    checksum = sha256()
    pending, old = snapshot(args.snapshot, checksum=checksum)
    rows = profiles(args.profile, pending)
    numbers = {v[0] for v in pending.values()} | {s['page'] for v in pending.values() for s in v[-1]}
    pages = {p['page']: p for p in source_pages(load_profile('genkai'), sorted(numbers))}
    tasks = tasks_for(pending, rows, pages)
    groups = list(legacy_routes({0: tasks}, overlaps(tasks, old)))
    routed = perf_counter()
    # Group by receipt to release each decoded record set before reading the next.
    by_receipt = defaultdict(list)
    for key, row in rows.items():
        by_receipt[row['receipt']].append(key)
    boxes = cache(lambda n: box_index(pages[n]))
    bindings = {}
    for keys in by_receipt.values():
        read = cache(lambda name: receipt(args.receipts / name))
        for k in keys:
            row = rows[k]
            if verified(row, pending[k], read):
                n = row['page']
                found = bind(row, pages[n], boxes(n))
                if found:
                    bindings[k] = found
    hashes = image_hashes(args.scans, (rows[k]['page'] for k in bindings), args.workers)
    bindings = {k: v for k, v in bindings.items() if hashes[rows[k]['page']] == rows[k]['image_sha256']}
    counts = Counter()
    partitions, suggestions = [], {}
    for group in groups:
        route = classify(group, old, rows, bindings)
        group['review'] = route
        keys = group['keys']
        counts[route] += len(keys)
        if route == 'partition':
            previous = group['previous'][0]['id']
            partitions.append(dict(old_id=int(previous), keys=keys, pending=keys, existing=[],
                                   covered=sum(len(c[3]) for c in old[previous][-1])))
        if route in ('partition', 'independent'):
            for k in keys:
                if suggestion := draft(rows[k]):
                    suggestions[k] = suggestion
    partitions.sort(key=lambda g: (not all(k in suggestions for k in g['keys']),
                                   sum(len(rows[k]['parts']) for k in g['keys']), g['keys']))
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    write_jsonl(out/'routes.jsonl', groups)
    write_jsonl(out/'ranked-ranges.jsonl', review_inputs(groups, rows, suggestions))
    write_jsonl(out/'profile.jsonl', (rows[k] for k in sorted(bindings)))
    for name, data in [('group-live', partitions), ('suggestions', suggestions)]:
        (out/f'{name}.json').write_text(json.dumps(data, ensure_ascii=False, indent=2))
    summary = dict(pending=len(pending), overlap=sum(len(g['keys']) for g in groups if g['previous']),
                   checked=len(bindings), partitions=len(partitions), suggestions=len(suggestions),
                   routes=counts, routing_seconds=routed-start, seconds=perf_counter()-start,
                   snapshot_sha256=checksum.hexdigest())
    (out/'summary.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('profile', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--receipts', type=Path, default=Path('.runtime/genkai-resume-20261219'))
    parser.add_argument('--scans', type=Path, default=Path('data/processed/genkai-992954'))
    parser.add_argument('--workers', type=int, default=4)
    plan(parser.parse_args())
