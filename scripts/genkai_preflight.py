"""Freeze the public OCR evidence before reconciling a reviewed Genkai spread."""
import argparse
import json
from pathlib import Path

from psycopg.types.json import Jsonb

from kokusho_etl.database import connect
from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.image_page import prepare_section


def snapshot(conn, number, dry_run):
    profile = load_profile('genkai')
    _, (page,) = prepare_section(profile, source_pages(profile, [number]))
    slots = page['lineage']['slots']
    rows = conn.execute("""
        SELECT detail FROM published.entry_details
        WHERE jsonb_path_exists(detail,
          '$.senses[*].citations[*] ? (@.source_id == $pid && @.page == $page)', %s)
        ORDER BY lexeme_id
    """, (Jsonb(dict(pid='992954', page=number)),)).fetchall()
    previous = [row['detail'] for row in rows]
    if any(row.get('machine_extraction') for row in previous):
        raise ValueError(f'{number} already has published machine extractions')
    path = Path(f'data/processed/genkai-992954/{number}-before.json')
    if path.exists():
        if json.loads(path.read_bytes()) != previous:
            raise ValueError(f'Public data diverged from {path}')
    elif not dry_run:
        with path.open('x', encoding='utf-8') as out:
            json.dump(previous, out, ensure_ascii=False)
            out.write('\n')
    print(number, 'slots', len(slots), 'held', sum(bool(s['hold']) for s in slots),
          'previous', len(previous), 'dry_run', dry_run)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', required=True, type=int, nargs='+')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    with connect(publisher=True) as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        for number in args.page:
            snapshot(conn, number, args.dry_run)
