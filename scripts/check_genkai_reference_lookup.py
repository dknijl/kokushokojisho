"""Check unresolved literal references via anonymous lookup without changing their text."""
import argparse
import base64
from collections import Counter
from hashlib import sha256
import json

from kokusho_etl.langextract.corpus import load_profile
from kokusho_etl.langextract.genkai_binding import load_catalog
if __package__:
    from .check_genkai_anonymous import EVIDENCE, ROLE, execute_anon
else:
    from check_genkai_anonymous import EVIDENCE, ROLE, execute_anon


def lookup(terms):
    encoded = base64.b64encode(json.dumps(sorted(terms)).encode()).decode()
    return execute_anon(f"""
        BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
        SET LOCAL ROLE {ROLE};
        WITH words AS (
            SELECT jsonb_array_elements_text(convert_from(decode('{encoded}','base64'),'UTF8')::jsonb) term
        ), hits AS MATERIALIZED (
            SELECT term,api.lookup_word(term,20)->'candidates' candidates FROM words
        )
        SELECT jsonb_build_object('role',current_user,'results',jsonb_object_agg(term,
            (SELECT coalesce(jsonb_agg(jsonb_build_object(
                'index_id',c#>>'{{headword_index,entry_id}}','entry_id',c->>'entry_id',
                'rank',n,'match_type',c->>'match_type','form_type',c->>'form_type',
                'headword',c->>'headword','reading',c->>'reading',
                'has_sense',jsonb_array_length(c->'senses')>0) ORDER BY n),'[]'::jsonb)
             FROM jsonb_array_elements(candidates) WITH ORDINALITY AS items(c,n)
             WHERE c#>>'{{headword_index,entry_id}}' LIKE 'GENKAI:%' AND c->>'form_type'<>'inflected')
        )) FROM hits;
        ROLLBACK;
    """)['results']


def compare(rows, results, catalog):
    checked = []
    for row in rows:
        if row['status'] != 'missing' or row['targets']:
            continue
        candidates = []
        seen = set()
        for hit in results[row['term']]:
            key = hit['index_id']
            if key == row['index_id'] or hit['form_type'] == 'inflected':
                continue
            entry = catalog[key]
            if key in seen or not 1 <= hit['rank'] <= 20:
                raise ValueError('Invalid reference lookup result')
            seen.add(key)
            candidates.append(dict(hit, source=f"https://dl.ndl.go.jp/pid/992954/1/{entry['page']}"))
        status = 'none' if not candidates else 'single' if len(candidates) == 1 else 'multiple'
        citation = {k: row[k] for k in ('index_id','entry_id','term','source','quote','range','record_sha256')}
        checked.append(dict(**citation, status=status, candidates=candidates))
    return checked


def audit():
    raw = (EVIDENCE / 'genkai-references.json').read_bytes()
    evidence = json.loads(raw)
    catalog = load_catalog(load_profile('genkai'))
    if evidence['index_sha256'] != catalog['sha256']:
        raise ValueError('Changed index')
    rows = [r for r in evidence['rows'] if r['status'] == 'missing']
    results = lookup({r['term'] for r in rows})
    checked = compare(rows, results, {e['key']: e for e in catalog['entries']})
    if len(checked) != evidence['counts']['missing']:
        raise ValueError('Incomplete reference check')
    return dict(scope='Anonymous lookup_word top 20 for literal misses. Candidates only. No automatic links.',
                role=ROLE, reference_sha256=sha256(raw).hexdigest(), database_written=False,
                counts=Counter(r['status'] for r in checked), rows=checked)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true')
    args = parser.parse_args()
    report = audit()
    if args.save:
        (EVIDENCE / 'genkai-reference-lookups.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(report['counts'])
