"""Build one review queue for every unresolved Genkai index in a live snapshot."""

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from kokusho_etl.langextract.corpus import load_profile, source_pages
from scripts.genkai_bulk_index import normalized


EXACT_REVIEW = 'confirm_exact_ocr_and_review'


def checked_ranges(record, citations, pages):
    for span in citations:
        page = pages.get(span['page'])
        start, end = span['start'], span['end']
        if (not page or type(start) is not int or type(end) is not int
                or not 0 <= start < end <= len(page['raw_text'])
                or span['quote'] != page['raw_text'][start:end]
                or span['url'] != page['source_url']
                or span['canvas_id'] != page['iiif_canvas_id']
                or span['page_sha256'] != page['input_sha256']):
            raise ValueError(f"Changed OCR evidence for {record['key']} on page {span['page']}")
    return citations


def build(records, pages):
    tasks = {}
    anchors = defaultdict(list)
    for row in records:
        key = row['key']
        index = row['index']
        draft = row['draft'] or {}
        excerpt = row['excerpt'] or {}
        if key in tasks or index['index_id'] != key or index['published_id'] != row['id'] or index['published_senses']:
            raise ValueError(f'Unexpected or repeated unresolved index {key}')
        draft_text = draft.get('review_text') or ''
        primary = checked_ranges(row, index['citations'], pages)
        body = checked_ranges(row, excerpt.get('source_spans', []), pages)
        pinned = (draft.get('source_page_sha256') == pages[row['page']]['input_sha256']
                  and bool(draft.get('receipt_sha256')))
        body_text = ''.join(s['quote'] for s in body)
        scope = body or primary
        corpus_text = ''.join(s['quote'] for s in primary)
        if not scope:
            action = 'localize_from_index'
        elif len({s['page'] for s in scope + primary}) > 1:
            action = 'review_page_break'
        elif pinned and draft_text and draft_text == body_text:
            action = EXACT_REVIEW
        elif pinned and (text := normalized(draft_text)) and text in normalized(corpus_text):
            action = 'confirm_review_and_boundary'
        else:
            action = 'review_transcription_or_boundary'
        task = dict(key=key, id=row['id'], page=row['page'], headword=row['headword'],
                    reading=row['reading'], action=action,
                    draft_text=draft_text if pinned else '', draft_status=draft.get('review_status') if pinned else None,
                    receipt_sha256=draft.get('receipt_sha256') if pinned else None,
                    receipt_ordinal=draft.get('receipt_record_ordinal') if pinned else None,
                    index_proof=index['proof'], index_spans=primary, body_spans=body)
        tasks[key] = task
        if primary:
            first = primary[0]
            anchors[first['page'], first['start'], first['end']].append(task)

    for group in anchors.values():
        if len(group) < 2:
            continue
        for task in group:
            task['action'] = 'review_shared_heading'
            task['shared_with'] = sorted(peer['key'] for peer in group if peer is not task)

    page_batches = defaultdict(list)
    for task in tasks.values():
        page_batches[task['page']].append(task)
    return page_batches


def review_sheets(batches, pages, independent_keys=None):
    """Make native OCR crop inputs for exact matches or independent entries."""
    for number, tasks in batches.items():
        page = pages[number]
        lines = page['line_regions']
        starts = [line[0] for line in lines]
        ends = [line[1] for line in lines]
        ordered = starts == sorted(starts) and ends == sorted(ends)
        items = []
        for task in tasks:
            primary = task['index_spans']
            body = task['body_spans'] or primary
            selected = (task['action'] == EXACT_REVIEW if independent_keys is None
                        else task['key'] in independent_keys)
            if not selected or not primary or any(s['page'] != number for s in primary + body):
                continue
            # Show the start of the provisional heading and the full matching draft.
            # Including the source line after the draft exposes truncation or a following entry.
            first = primary[0]['start']
            ranges = [(first, first + 1), *((s['start'], s['end']) for s in body)]
            if ordered:
                spans = sorted({i for a, b in ranges
                                for i in range(bisect_right(ends, a), bisect_left(starts, b))})
            else:
                spans = [i for i, (a, b, *_) in enumerate(lines)
                         if any(a < end and start < b for start, end in ranges)]
            if not spans:
                continue
            following = spans[-1] + 1
            if following < len(lines):
                spans.append(following)
            citations = []
            for i in spans:
                a, b, *rect = lines[i]
                citations.append(dict(page=number, start=a, end=b, xyxy=rect, quote=page['raw_text'][a:b],
                                      canvas_id=page['iiif_canvas_id'], url=page['source_url'],
                                      page_sha256=page['input_sha256']))
            items.append(dict(task, index_id=task['key'], citations=citations))
        if items:
            yield dict(page=number, items=items)


def simple_ranges(task):
    bounds = sorted({(s['page'], s['start'], s['end'])
                     for s in task['index_spans'] + task['body_spans']})
    runs = []
    for page, start, end in bounds:
        if runs and page == runs[-1][0] and start <= runs[-1][2]:
            _, first, last = runs[-1]
            runs[-1] = (page, first, max(last, end))
        else:
            runs.append((page, start, end))
    return runs


def write_overlap_query(path, batches):
    with path.open('x') as out:
        out.write('BEGIN;\nCREATE TEMP TABLE spans(key text,page int,a int,b int);\n'
                  'COPY spans FROM STDIN CSV;\n')
        writer = csv.writer(out, lineterminator='\n')
        for tasks in batches.values():
            for task in tasks:
                for span in simple_ranges(task):
                    writer.writerow((task['key'], *span))
        out.write('\\.\nCREATE INDEX ON spans (page,a,b);\nANALYZE spans;\n')
        query = Path(__file__).with_name('genkai_review_overlaps.sql').read_text()
        projection, prior = query.split('    FROM published.entry_details\n', 1)
        _, ranges = prior.split('), ranges AS (', 1)
        # Whole-volume preparation touches most source pages. Select this edition
        # once, then use the same OCR range checks as the single-page preflight.
        out.write(projection + """    FROM published.entry_rank rank
    JOIN published.entry_details USING (lexeme_id)
    WHERE rank.sources ? '992954'
      AND (detail#>>'{senses,0,citations,0,source_id}' = '992954'
        OR detail#>>'{machine_extraction,citations,0,source_id}' = '992954')
), ranges AS (""" + ranges)
        out.write('\nROLLBACK;\n')


def legacy_routes(batches, overlaps):
    tasks = {t['key']: t for group in batches.values() for t in group}
    owners = defaultdict(set)
    candidate_overlaps = defaultdict(set)
    for key, previous, heading, owner, page, a, b in overlaps:
        task = tasks[key]
        if not any(s['page'] == page and s['start'] < b and a < s['end']
                   for s in task['index_spans'] + task['body_spans']):
            raise ValueError(f'Unexpected legacy range for {key}: {previous}')
        owners[previous].add(key)
        candidate_overlaps[key].add((previous, heading, owner))

    visited = set()
    for key in tasks:
        if key in visited:
            continue
        pending = [key]
        candidates, previous_entries = set(), set()
        while pending:
            member = pending.pop()
            if member in visited:
                continue
            candidates.add(member)
            visited.add(member)
            for entry in candidate_overlaps[member] - previous_entries:
                previous_entries.add(entry)
                pending.extend(owners[entry[0]] - visited)
        if any(owner is not None for _, _, owner in previous_entries):
            action = 'review_indexed_overlap'
        elif len(candidates) > 1:
            action = 'review_legacy_partition'
        elif len(previous_entries) > 1:
            action = 'review_legacy_duplicates'
        elif previous_entries:
            action = 'review_legacy_owner'
        else:
            action = 'no_legacy_overlap'
        yield dict(action=action, keys=sorted(candidates),
                   previous=[dict(id=old, heading=head, owner=owner)
                             for old, head, owner in sorted(previous_entries, key=lambda e: e[0])])


def write_jsonl(path, records):
    with path.open('x') as out:
        for record in records:
            out.write(json.dumps(record, ensure_ascii=False) + '\n')
    return sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--overlaps', type=Path, help='Plan dependency groups from the live overlap query output')
    args = parser.parse_args()
    began = perf_counter()
    raw = args.snapshot.read_bytes()
    records = [json.loads(line) for line in raw.splitlines()]
    if not records:
        raise ValueError('Empty live Genkai snapshot')
    numbers = {r['page'] for r in records}
    for r in records:
        numbers.update(s['page'] for s in r['index']['citations'])
        numbers.update(s['page'] for s in (r['excerpt'] or {}).get('source_spans', []))
    pages = {p['page']: p for p in source_pages(load_profile('genkai'), sorted(numbers))}
    batches = build(records, pages)
    counts = Counter(t['action'] for tasks in batches.values() for t in tasks)
    args.output.mkdir(parents=True, exist_ok=True)
    queue = args.output / 'batches.jsonl'
    ordered = sorted(batches.items(), key=lambda p: (-sum(t['action'] == EXACT_REVIEW for t in p[1]), p[0]))
    queue_hash = write_jsonl(queue, (dict(page=page, tasks=tasks) for page,tasks in ordered))
    sheets = sorted(review_sheets(batches, pages), key=lambda p: (-len(p['items']), p['page']))
    ranked = args.output / 'ranked-ranges.jsonl'
    sheet_hash = write_jsonl(ranked, sheets)
    write_overlap_query(args.output / 'check-all-overlaps.sql', batches)
    result = dict(indexes=sum(counts.values()), pages=len(batches), by_action=counts,
                  snapshot_sha256=sha256(raw).hexdigest(), queue_sha256=queue_hash,
                  sheet_candidates=sum(len(s['items']) for s in sheets), sheet_pages=len(sheets),
                  sheet_input_sha256=sheet_hash,
                  seconds=perf_counter()-began)
    if args.overlaps:
        overlaps = args.overlaps.read_bytes()
        routes = list(legacy_routes(batches, map(json.loads, overlaps.splitlines())))
        counts = Counter()
        path = args.output / 'publication-routes.jsonl'
        for route in routes:
            counts[route['action']] += len(route['keys'])
        route_hash = write_jsonl(path, routes)
        keys = {key for route in routes if route['action'] == 'no_legacy_overlap' for key in route['keys']}
        independent = sorted(review_sheets(batches, pages, independent_keys=keys),
                             key=lambda p: (-len(p['items']), p['page']))
        target = args.output / 'independent-ranked-ranges.jsonl'
        independent_hash = write_jsonl(target, independent)
        result.update(publication_routes=counts, legacy_groups=len(routes),
                      overlap_sha256=sha256(overlaps).hexdigest(),
                      independent_sheet_candidates=sum(len(s['items']) for s in independent),
                      independent_sheet_pages=len(independent),
                      independent_sheet_sha256=independent_hash,
                      routes_sha256=route_hash, seconds=perf_counter()-began)
    summary = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    (args.output/'summary.json').write_text(summary)
    print(summary, end='')


if __name__ == '__main__':
    main()
