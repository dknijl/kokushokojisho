"""Export the anonymous detail responses for a verified isolation release."""

import argparse
import json
from pathlib import Path

from scripts.check_editorial_registration_http import inventory
from scripts.stage_editorial_registration import DATABASE, connect


def export_details(plan, release):
    if release['status'] != 'verified':
        raise ValueError('Detail export requires a replay-verified isolation release')
    candidates, entries = inventory(plan, release)
    with connect() as conn:
        if conn.info.dbname != DATABASE or conn.info.host != '127.0.0.1':
            raise ValueError('Detail export requires the dedicated isolation database')
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        conn.execute('SET LOCAL ROLE kokusho_anon')
        yield from anonymous_details(conn, candidates, entries)


def anonymous_details(conn, candidates, entries, *, active=None):
    # The replay can supply verified active rows from this same anonymous snapshot.
    ids = [row['id'] for row in entries]
    indexed = {r['indexed_tail_split']['previous_id'] for r in candidates.values() if 'indexed_tail_split' in r}
    ids.extend(sorted(indexed - set(ids)))
    aliases = set()
    for row in candidates.values():
        if 'legacy_ocr_merge' in row:
            aliases.add(row['legacy_ocr_merge']['previous_id'])
        if 'corrected_legacy_ocr' in row:
            aliases.add(row['corrected_legacy_ocr']['audit']['previous_id'])
        if 'legacy_ocr_partition' in row:
            aliases.add(row['legacy_ocr_partition']['previous_id'])
    if aliases.intersection(ids):
        raise ValueError('A legacy URL is also an active entry ID')
    ids.extend(sorted(aliases))

    if active is not None:
        if active.keys() != {r['id'] for r in entries}:
            raise ValueError('Incomplete active detail capture')
        for identifier in ids[:len(entries)]:
            detail = active[identifier]
            if detail['id'] != identifier or 'previous_entry_id' in detail:
                raise ValueError(f'Wrong anonymous detail for {identifier}')
            yield dict(id=identifier, actual=detail)
        ids = ids[len(entries):]
    if ids:
        requested = conn.execute('''SELECT id, api.get_entry(id, '', 'literal') AS actual
            FROM unnest(%s::text[]) WITH ORDINALITY requested(id, position) ORDER BY position''', (ids,))
        for identifier, response in zip(ids, requested, strict=True):
            detail = response['actual']
            if response['id'] != identifier or not detail:
                raise ValueError(f'Missing anonymous detail for {identifier}')
            if identifier in aliases:
                valid = detail['id'] != identifier and detail.get('previous_entry_id') == identifier
            else:
                valid = detail['id'] == identifier and 'previous_entry_id' not in detail
            if not valid:
                raise ValueError(f'Wrong anonymous detail for {identifier}')
            yield response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path)
    parser.add_argument('release', type=Path)
    args = parser.parse_args()
    for response in export_details(args.plan.read_bytes(), json.loads(args.release.read_bytes())):
        print(json.dumps(response, ensure_ascii=False))


if __name__ == '__main__':
    main()
