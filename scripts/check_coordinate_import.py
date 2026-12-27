"""Check the local NDL releases, or selected extraction IDs, through PostgREST."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import urllib.request

from kokusho_etl.database import connect
from kokusho_etl.storage import canonical
from scripts.import_coordinates import run


def rpc(method, **args):
    req = urllib.request.Request('http://api:3000/rpc/' + method, data=canonical(args),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def coordinate_rows():
    releases = [run(), run(images=True)]
    if not all(r['status'] == 'verified' for r in releases):
        raise ValueError('Missing release')
    with connect(publisher=True) as conn:
        rows = conn.execute("""SELECT r.detail->>'source_id' AS pid,d.detail
            FROM published.provisional_releases r
            CROSS JOIN LATERAL jsonb_array_elements_text(r.detail->'entry_ids') x
            JOIN published.entry_details d ON d.lexeme_id=x::bigint
            WHERE r.artifact_id=ANY(%s) ORDER BY pid, d.lexeme_id""",
            ([r['preview'] for r in releases],)).fetchall()
    count = sum(r['entries'] for r in releases)
    if len(rows) != count or len({row['detail']['id'] for row in rows}) != count:
        raise ValueError('Incomplete or overlapping releases')
    return releases, rows


def selected_rows(conn, keys):
    if not keys or len(set(keys)) != len(keys):
        raise ValueError('Expected distinct extraction IDs')
    rows = conn.execute("""SELECT coalesce(detail#>>'{senses,0,citations,0,source_id}',
            detail#>>'{machine_extraction,citations,0,source_id}') AS pid, detail
        FROM published.entry_details
        WHERE detail->>'extraction_id'=ANY(%s) AND detail->>'id'=lexeme_id::text""", (keys,)).fetchall()
    if (Counter(row['detail']['extraction_id'] for row in rows) != Counter(keys)
            or any(not row['pid'] for row in rows)):
        raise ValueError('Missing or ambiguous extraction ID or citation')
    return rows


def verify_group(group):
    (pid, word), details = group
    for key, detail in details.items():
        if rpc('get_entry', entry_id=key) != detail:
            raise ValueError(f'Entry differs: {key}')
    missing = set(details)
    offset = 0
    while missing:
        hits = rpc('search_entries', q=word, query_mode='literal', source_ids=[pid],
                   page_size=50, page_offset=offset)
        for hit in hits:
            if hit['id'] in missing and hit['headword'] == details[hit['id']]['headword']:
                missing.remove(hit['id'])
        if len(hits) < 50:
            break
        offset += 50
    if missing:
        raise ValueError(f'Missing search hit: {pid} {sorted(missing)} {word}')
    result = rpc('lookup_word', q=word, max_candidates=20)
    found = {(m['entry_id'], m['headword']) for m in result['candidates']}
    absent = [(key, word) for key, d in details.items() if (key, d['headword']) not in found]
    if absent and not result['truncated']:
        raise ValueError(f'Missing lookup: {pid} {absent}')
    return absent


def check(keys=None, workers=2):
    if keys is None:
        releases, rows = coordinate_rows()
    else:
        releases = []
        with connect(publisher=True) as conn:
            rows = selected_rows(conn, keys)
    groups = defaultdict(dict)
    counts = Counter()
    for row in rows:
        pid, detail = row['pid'], row['detail']
        # KRM registers the source entry ID as a lookup form, even for compound headings.
        word = detail['transcription']['entry_id'] if detail['extraction_id'].startswith('krm:') else detail['headword']
        groups[pid, word][detail['id']] = detail
        counts[pid] += 1
    with ThreadPoolExecutor(max_workers=workers) as pool:
        truncated = [pair for absent in pool.map(verify_group, groups.items()) for pair in absent]
    if truncated:
        with connect(publisher=True) as conn:
            for key, word in truncated:
                row = conn.execute("""SELECT rank FROM (
                    SELECT entry_id,row_number() OVER (ORDER BY exact_rank,entry_id) AS rank
                    FROM published.lookup_candidates(%s,0,0) WHERE end_pos=char_length(%s)
                    ) matches WHERE entry_id=%s""", (word, word, int(key))).fetchone()
                if not row or row['rank'] <= 20:
                    raise ValueError(f'Lookup ranking mismatch: {key} {word}')
    return dict(scope='local Compose database' if keys is None else 'selected extraction IDs',
                releases=releases, verified_entries=len(rows), queries=len(groups),
                lookup_top_20=len(rows)-len(truncated), lookup_beyond_limit_verified_sql=len(truncated),
                api_checks=['get_entry','search_entries','lookup_word'], checked_by_volume=counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--key', action='append', help='Check this extraction ID without full source replay (repeatable)')
    parser.add_argument('--workers', type=int, default=2, choices=range(1, 7))
    args = parser.parse_args()
    print(json.dumps(check(args.key, args.workers), indent=2))
