"""Verify approved facsimile receipts against the public database's anonymous search functions."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from time import perf_counter

from kokusho_etl.storage import digest


KAGAKUSHU_SOURCE = '2538644'


def json_argument(value):
    encoded = json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    tag = '$editorial_receipt$'
    while tag in encoded:
        tag = tag[:-1] + '_$'
    return f'{tag}{encoded}{tag}::jsonb'


def sense_search_term(definition):
    """Derive an API-sized query without changing the stored definition."""
    normalized = re.sub(r'[\x00-\x1f\x7f-\x9f]', ' ', definition)
    # The sense API accepts up to 16 whitespace-separated terms and 512 characters.
    return ' '.join(normalized.split(maxsplit=16)[:16])[:512].rstrip()


def verification_query(entries):
    identifiers = []
    searches = []
    sources = set()
    for source_id, entry in entries:
        sources.add(source_id)
        entry_id = entry['id']
        identifiers.append(dict(id=entry_id))
        terms = dict.fromkeys([entry['headword'], entry.get('reading'),
                              *(form['text'] for form in entry['forms'])])
        for term in filter(None, terms):
            searches.append(dict(id=entry_id, source_id=source_id, term=term, sense_id=None))
        for sense in entry['senses']:
            definition = sense['definition_original']
            term = sense_search_term(definition)
            searches.append(dict(id=entry_id, source_id=source_id, term=term, sense_id=sense['id'],
                                 bounded=term != definition))
    for serial, search in enumerate(searches, 1):
        search['serial'] = serial

    # Generic plans avoid costly parameter-specific plans for this edition's
    # short headings and senses. Mixed and other source batches keep auto.
    plan = 'SET LOCAL plan_cache_mode = force_generic_plan;\n' if sources == {KAGAKUSHU_SOURCE} else ''
    query = f'''BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
{plan}SET LOCAL ROLE kokusho_anon;
WITH RECURSIVE items AS (
  SELECT id FROM jsonb_to_recordset({json_argument(identifiers)}) AS i(id text)
), wanted AS (
  SELECT * FROM jsonb_to_recordset({json_argument(searches)})
    AS w(id text, source_id text, term text, sense_id text, serial integer)
), first_terms AS (
  SELECT DISTINCT source_id, term, sense_id IS NOT NULL AS is_sense FROM wanted
), first_hits AS MATERIALIZED (
  SELECT t.*, a.ids, a.sense_ids, a.hits
    FROM first_terms t
   CROSS JOIN LATERAL (
     SELECT array_agg(h.id) AS ids, array_agg(h.sense_id) AS sense_ids, count(*) AS hits
     FROM (
       SELECT e.id, NULL::text AS sense_id
         FROM api.search_entries(t.term, 'literal', 12, 0, ARRAY[t.source_id]) e
        WHERE NOT t.is_sense
       UNION ALL
       SELECT s.id, s.sense_id
         FROM api.search_senses(t.term, false, 12, 0, ARRAY[t.source_id]) s
        WHERE t.is_sense
     ) h
   ) a
), search_pages AS (
  SELECT w.*, 0 AS page_offset,
         EXISTS (SELECT 1 FROM unnest(h.ids, h.sense_ids) AS p(id,sense_id)
                 WHERE p.id = w.id AND p.sense_id IS NOT DISTINCT FROM w.sense_id) AS found,
         h.hits, 1 AS step
    FROM wanted w JOIN first_hits h ON h.source_id = w.source_id AND h.term = w.term
                                 AND h.is_sense = (w.sense_id IS NOT NULL)
  UNION ALL
  SELECT p.id, p.source_id, p.term, p.sense_id, p.serial, probe.page_offset,
         coalesce(a.found, false), a.hits, least(p.step + 1, 2)
    FROM search_pages p
    -- The API returns page_size+1 rows. Include the lookahead in the match
    -- and advance past it, so a broader search does not repeat checked rows.
    CROSS JOIN LATERAL (
      SELECT least(p.page_offset + CASE WHEN p.step < 2 THEN 13 ELSE 101 END, 5000) AS page_offset,
             100 AS page_size
    ) probe
    CROSS JOIN LATERAL (
      SELECT bool_or(h.id = p.id AND h.sense_id IS NOT DISTINCT FROM p.sense_id) AS found,
             count(*) AS hits
        FROM (
          SELECT e.id, NULL::text AS sense_id
            FROM api.search_entries(p.term, 'literal', probe.page_size, probe.page_offset, ARRAY[p.source_id]) e
           WHERE p.sense_id IS NULL
          UNION ALL
          SELECT s.id, s.sense_id
            FROM api.search_senses(p.term, false, probe.page_size, probe.page_offset, ARRAY[p.source_id]) s
           WHERE p.sense_id IS NOT NULL
        ) h
    ) a
   WHERE NOT p.found AND p.page_offset < 5000
     AND p.hits > CASE WHEN p.step < 2 THEN 12 ELSE 100 END
), matched AS (
  SELECT serial, bool_or(found) AS found, max(page_offset) AS last_offset
    FROM search_pages GROUP BY serial
)
SELECT jsonb_build_object(
  'role', current_user,
  'details', (SELECT jsonb_agg(jsonb_build_object('id', id, 'entry', api.get_entry(id, '', 'literal')))
                FROM items),
  'searches', (SELECT jsonb_agg(to_jsonb(matched)) FROM matched)
);
ROLLBACK;
'''
    return query, searches


def verify(paths):
    entries = {}
    fingerprints = {}
    for path in paths:
        signed = path.read_bytes()
        receipt = json.loads(signed)
        details = receipt['details']
        if (receipt['status'] != 'passed' or receipt['anonymous'] is not True
                or not details or len(details) != receipt['entries']):
            raise ValueError(f'Expected a complete anonymous verification receipt: {path}')
        fingerprints[str(path)] = digest(signed)
        for row in details:
            entry = row['entry']
            reference = (row['source_id'], entry)
            if entry['id'] in entries and entries[entry['id']] != reference:
                raise ValueError(f'Conflicting receipts for {entry["id"]}')
            entries[entry['id']] = reference

    started = perf_counter()
    query, expected = verification_query(entries.values())
    command = ['docker', '--context', os.environ.get('DOCKER_CONTEXT', 'colima'), 'exec', '-i',
               'kojimaru-db-1', 'psql', '-XAtq', '-U', 'postgres', '-d', 'kokusho',
               '-v', 'ON_ERROR_STOP=1']
    output = subprocess.run(command, input=query.encode(), check=True, stdout=subprocess.PIPE).stdout
    actual = json.loads(output)
    details = {row['id']: row['entry'] for row in actual['details']}
    searches = {row['serial']: row for row in actual['searches']}
    if actual['role'] != 'kokusho_anon' or details.keys() != entries.keys() or len(searches) != len(expected):
        raise ValueError('Returned role, details, or search scope differs from the verification request')
    for entry_id, (_, entry) in entries.items():
        if details[entry_id] != entry:
            raise ValueError(f'Published detail differs: {entry_id} {entry["headword"]}')
    for search in expected:
        if not searches.get(search['serial'], {}).get('found'):
            raise ValueError(f'Published search differs: {search["id"]} {search["term"]!r}')
    return dict(status='passed', role=actual['role'], exact_details=len(details),
                verified_ids=sorted(details), searches=len(searches),
                bounded_sense_queries=sum(search.get('bounded', False) for search in expected),
                paged_searches=sum(row['last_offset'] > 0 for row in searches.values()),
                receipt_sha256=fingerprints, seconds=perf_counter()-started)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt', type=Path, nargs='+', help='JSON output from scripts/verify-original-review')
    args = parser.parse_args()
    print(json.dumps(verify(args.receipt), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
