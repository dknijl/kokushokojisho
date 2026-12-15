"""Verify the local NDL additions through PostgREST after a no-write replay."""
from collections import Counter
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


def check():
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
    if len({row['detail']['id'] for row in rows}) != sum(r['entries'] for r in releases):
        raise ValueError('Incomplete or overlapping releases')
    counts = Counter()
    truncated = []
    for row in rows:
        pid, d = row['pid'], row['detail']
        key, word = d['id'], d['headword']
        if rpc('get_entry', entry_id=key) != d:
            raise ValueError(f'Entry differs: {key}')
        hits = rpc('search_entries', q=word, query_mode='literal', source_ids=[pid], page_size=50, page_offset=0)
        if not any(r['id'] == key and r['headword'] == word for r in hits):
            raise ValueError(f'Missing search hit: {pid} {key} {word}')
        result = rpc('lookup_word', q=word, max_candidates=20)
        if not any(m['entry_id'] == key and m['headword'] == word for m in result['candidates']):
            if not result['truncated']:
                raise ValueError(f'Missing lookup: {pid} {key} {word}')
            truncated.append((key, word))
        counts[pid] += 1
    with connect(publisher=True) as conn:
        for key, word in truncated:
            row = conn.execute("""SELECT rank FROM (
                SELECT entry_id,row_number() OVER (ORDER BY exact_rank,entry_id) AS rank
                FROM published.lookup_candidates(%s,0,0) WHERE end_pos=char_length(%s)
                ) matches WHERE entry_id=%s""", (word, word, int(key))).fetchone()
            if not row or row['rank'] <= 20:
                raise ValueError(f'Lookup ranking mismatch: {key} {word}')
    return dict(scope='local Compose database', releases=releases, verified_entries=len(rows),
                lookup_top_20=len(rows)-len(truncated), lookup_beyond_limit_verified_sql=len(truncated),
                api_checks=['get_entry','search_entries','lookup_word'], checked_by_volume=counts)


if __name__ == '__main__':
    print(json.dumps(check(), indent=2))
