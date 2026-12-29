"""Bind older Setsuyoshu publication receipts to the verified red-mark inventory."""

import argparse
import json
import os
from pathlib import Path
import subprocess

from PIL import Image

from kokusho_etl.storage import digest, save_immutable
from scripts import setsuyo_original as original
from scripts.prepare_editorial_registration import marker_key
from scripts.verify_published_search import json_argument


def inventory():
    report = json.loads((original.ROOT / 'report.json').read_bytes())
    result = {}
    for name in ('entries', 'held'):
        data = (original.ROOT / f'{name}.jsonl').read_bytes()
        if digest(data) != report['sha256'][name]:
            raise ValueError(f'Setsuyoshu {name} inventory changed')
        for row in map(json.loads, data.splitlines()):
            row.setdefault('page_id', f'{row["source_id"]}_{row["page"]}')
            key = marker_key(row)
            if key in result:
                raise ValueError(f'Duplicate original marker: {key}')
            result[key] = row
    return result


def prove(details):
    markers = inventory()
    requested = {markers[d['extraction_id']]['page'] for d in details}
    pages = {p['page']: (p, canvas) for p, canvas in original.source_pages() if p['page'] in requested}
    if pages.keys() != requested or len({d['id'] for d in details}) != len(details):
        raise ValueError('Missing source page or duplicate published ID')

    result = []
    for detail in details:
        key = detail['extraction_id']
        row = markers[key]
        page, canvas = pages[row['page']]
        extraction = detail['machine_extraction']
        receipt = extraction['editorial_receipt']
        if extraction['engine'] != 'editorial-registration' or extraction['source_entry_key'] != key:
            raise ValueError(f'Published receipt does not identify this marker: {key}')
        l, t, r, b = receipt['crop']
        x, y, width, height = row['marker_bbox']
        if not (l <= x < x + width <= r and t <= y < y + height <= b):
            raise ValueError(f'Marker not contained in the published original crop: {key}')
        center = x + width / 2
        citations = [c for field in extraction['fields'] if field['name'] == 'headword'
                     for v in field['values'] if v['text'] == detail['headword']
                     for c in v['citations']]
        if not any(c['source_id'] == original.PID and c['page'] == page['page']
                   and c['canvas_id'] == page['iiif_canvas_id'] and c['quote'] == detail['headword']
                   and c['bbox'][0] <= center <= c['bbox'][0] + c['bbox'][2]
                   and -40 <= c['bbox'][1] - y <= 85 for c in citations):
            raise ValueError(f'Published heading is not immediately below its marker: {key}')
        path = original.image_path(page, canvas, receipt['image_sha256'])
        with Image.open(path) as scan:
            if not (0 <= l < r <= scan.width and 0 <= t < b <= scan.height):
                raise ValueError(f'Published crop is outside the original scan: {key}')
            with scan.crop((l, t, r, b)).convert('RGB') as crop:
                if digest(crop.tobytes()) != receipt['crop_rgb_sha256']:
                    raise ValueError(f'Published original crop changed: {key}')
        result.append(dict(id=int(detail['id']), prior=detail, mark=row['marker_bbox']))
    return result


def published_candidates(packet, review):
    """Look up only the published entries that can conflict with this review."""
    rows = {r['key']: r for r in packet}
    if len(rows) != len(packet):
        raise ValueError('Duplicate candidate in the Setsuyoshu review packet')
    wanted = []
    for item in review['decisions']:
        if item['action'] != 'headword':
            continue
        row = rows[item['key']]
        if item['receipt'] != row['receipt'] or item['sha'] != row['sha']:
            raise ValueError(f'Candidate receipt does not match the packet: {item["key"]}')
        wanted.append(dict(key=item['key'], page=row['page'], mark=row['marker']))
    if not wanted or len({r['key'] for r in wanted}) != len(wanted):
        raise ValueError('Expected distinct approved Setsuyoshu headings')

    query = f'''BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
WITH requested AS (
  SELECT key,page,(mark->>0)::int+(mark->>2)::int/2 cx,(mark->>1)::int+(mark->>3)::int/2 cy
  FROM jsonb_to_recordset({json_argument(wanted)}) AS t(key text,page int,mark jsonb)
), existing AS MATERIALIZED (
  SELECT d.lexeme_id,d.detail,
    coalesce(d.detail#>>'{{machine_extraction,citations,0,page}}',d.detail#>>'{{senses,0,citations,0,page}}')::int page,
    d.detail#>'{{machine_extraction,red_mark}}' mark,
    regexp_match(d.detail->>'extraction_id','^3439535_[0-9]+_([0-9]+)_([0-9]+)$') legacy
  FROM published.entry_rank r JOIN published.entry_details d USING(lexeme_id)
  WHERE r.sources ? '3439535'
)
SELECT jsonb_build_object('key',n.key,'page',n.page,'id',a.lexeme_id::text,'detail',a.detail,
                          'mark',a.mark,'legacy',a.legacy)
FROM existing a JOIN requested n USING(page)
WHERE (a.mark IS NULL AND a.legacy IS NULL)
   OR (abs(coalesce((a.mark->>0)::int+(a.mark->>2)::int/2,a.legacy[1]::int)-n.cx)<=12
   AND abs(coalesce((a.mark->>1)::int+(a.mark->>3)::int/2,a.legacy[2]::int)-n.cy)<=12)
ORDER BY n.key,a.lexeme_id;
ROLLBACK;
'''
    command = ['docker', '--context', os.environ.get('DOCKER_CONTEXT', 'colima'), 'exec', '-i',
               'kojimaru-db-1', 'psql', '-XAtq', '-U', 'postgres', '-d', 'kokusho', '-v', 'ON_ERROR_STOP=1']
    result = subprocess.run(command, input=query.encode(), stdout=subprocess.PIPE, check=True).stdout
    return [json.loads(line) for line in result.splitlines()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, help='Published details JSONL, or the review packet with --review')
    parser.add_argument('output', type=Path)
    parser.add_argument('--review', type=Path, help='Find production conflicts for the packet and prove missing positions')
    parser.add_argument('--conflicts', type=Path, help='Save the live matches as JSONL when using --review')
    args = parser.parse_args()
    if args.conflicts and not args.review:
        parser.error('--conflicts requires --review')
    if args.review:
        candidates = published_candidates(json.loads(args.input.read_bytes()), json.loads(args.review.read_bytes()))
        if args.conflicts:
            audit = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in candidates)
            save_immutable(args.conflicts, audit.encode())
        unique = {r['id']: r['detail'] for r in candidates if r['mark'] is None and r['legacy'] is None}
        details = list(unique.values())
    else:
        details = [json.loads(line) for line in args.input.read_bytes().splitlines()]
        if not details:
            raise ValueError('Expected at least one published detail')
    proofs = prove(details) if details else []
    save_immutable(args.output, (json.dumps(proofs, ensure_ascii=False, indent=2) + '\n').encode())
    print(f'{len(proofs)} checked Setsuyoshu markers')


if __name__ == '__main__':
    main()
