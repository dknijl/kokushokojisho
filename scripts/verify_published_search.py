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
SETSUYO_SOURCE = '3439535'
IROHA_SOURCES = {'3438233','3438234','3438235'}
DAINIHON_SOURCES = {'1870620', '1870644', '1870670', '1870700', '1870727'}


def use_generic_plan(sources, *, single_character_lookup=False):
    # These editions have very short readings. A custom plan for a single
    # kana can spend seconds scanning entries while the writer lock is held.
    return bool(sources) and (
        sources <= {KAGAKUSHU_SOURCE, SETSUYO_SOURCE}
        or sources <= IROHA_SOURCES
        or (sources <= DAINIHON_SOURCES and single_character_lookup)
    )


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

    single_character_lookup = any(s['sense_id'] is None and len(s['term'].strip()) == 1 for s in searches)
    plan = 'SET LOCAL plan_cache_mode = force_generic_plan;\n' if use_generic_plan(
        sources, single_character_lookup=single_character_lookup) else ''
    query = f'''BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
{plan}SET LOCAL ROLE kokusho_anon;
WITH RECURSIVE items AS (
  SELECT id FROM jsonb_to_recordset({json_argument(identifiers)}) AS i(id text)
), wanted AS (
  SELECT * FROM jsonb_to_recordset({json_argument(searches)})
    AS w(id text, source_id text, term text, sense_id text, serial integer)
), search_pages AS (
  SELECT source_id, term, sense_id IS NOT NULL AS is_sense,
         -1 AS page_offset, true AS has_next,
         jsonb_agg(jsonb_build_object('serial', serial, 'id', id, 'sense_id', sense_id)) AS pending,
         NULL::integer[] AS found
    FROM wanted GROUP BY source_id, term, sense_id IS NOT NULL
  UNION ALL
  SELECT p.source_id, p.term, p.is_sense, probe.page_offset,
         a.hits > probe.page_size AND probe.page_offset < 5000, matches.pending, matches.found
    FROM search_pages p
    -- All target IDs for the same query share each API page. The extra API
    -- lookahead row counts as examined and as evidence that more may follow.
    CROSS JOIN LATERAL (
      SELECT CASE p.page_offset WHEN -1 THEN 0 WHEN 0 THEN 13
                               ELSE least(p.page_offset + 101, 5000) END AS page_offset,
             CASE WHEN p.page_offset = -1 THEN 12 ELSE 100 END AS page_size
    ) probe
    CROSS JOIN LATERAL (
      SELECT array_agg(h.id) AS ids, array_agg(h.sense_id) AS sense_ids,
             count(*) AS hits
        FROM (
          SELECT e.id, NULL::text AS sense_id
            FROM api.search_entries(p.term, 'literal', probe.page_size, probe.page_offset, ARRAY[p.source_id]) e
           WHERE NOT p.is_sense
          UNION ALL
          SELECT s.id, s.sense_id
            FROM api.search_senses(p.term, false, probe.page_size, probe.page_offset, ARRAY[p.source_id]) s
           WHERE p.is_sense
        ) h
    ) a
    CROSS JOIN LATERAL (
      SELECT array_agg(serial) FILTER (WHERE found) AS found,
             jsonb_agg(target) FILTER (WHERE NOT found) AS pending
        FROM (
          SELECT to_jsonb(w) AS target, w.serial, EXISTS (
            SELECT 1 FROM unnest(a.ids, a.sense_ids) AS h(id, sense_id)
             WHERE h.id = w.id AND h.sense_id IS NOT DISTINCT FROM w.sense_id
          ) AS found
          FROM jsonb_to_recordset(p.pending) AS w(serial integer, id text, sense_id text)
        ) targets
    ) matches
   WHERE p.pending IS NOT NULL AND p.has_next
), matched AS (
  SELECT serial, true AS found, page_offset AS last_offset
    FROM search_pages CROSS JOIN LATERAL unnest(found) AS t(serial)
  UNION ALL
  SELECT serial, false, page_offset
    FROM search_pages CROSS JOIN LATERAL jsonb_to_recordset(pending) AS t(serial integer)
   WHERE NOT has_next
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


def verify(paths, *, per_receipt=False):
    """Validate the union once and optionally report each receipt separately."""
    entries = {}
    members = {}
    fingerprints = {}
    for path in paths:
        signed = path.read_bytes()
        receipt = json.loads(signed)
        details = receipt['details']
        if (receipt['status'] != 'passed' or receipt['anonymous'] is not True
                or not details or len(details) != receipt['entries']):
            raise ValueError(f'Expected a complete anonymous verification receipt: {path}')
        fingerprints[str(path)] = digest(signed)
        if per_receipt:
            members[str(path)] = {row['entry']['id'] for row in details}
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
    elapsed = perf_counter()-started

    def report(ids, hashes):
        probes = [q for q in expected if q['id'] in ids]
        return dict(status='passed', role=actual['role'], exact_details=len(ids),
                    verified_ids=sorted(ids), searches=len(probes),
                    bounded_sense_queries=sum(q.get('bounded', False) for q in probes),
                    paged_searches=sum(searches[q['serial']]['last_offset'] > 0 for q in probes),
                    receipt_sha256=hashes, seconds=elapsed)

    if per_receipt:
        return {path: report(ids, {path:fingerprints[path]}) for path, ids in members.items()}
    return report(entries.keys(), fingerprints)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt', type=Path, nargs='+', help='JSON output from scripts/verify-original-review')
    args = parser.parse_args()
    print(json.dumps(verify(args.receipt), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
