"""Prepare direct Dainihon review cards, including rejected cached candidates."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
from time import time, monotonic

from PIL import Image, ImageDraw
from kokusho_etl.storage import digest
from scripts.editorial_review_queue import source_pages
from scripts.review_sources import checked_scan, review_pages, scan_crops

PENDING = """
SELECT lexeme_id, detail FROM published.entry_details
WHERE detail->'senses' = '[]'::jsonb
  AND detail#>>'{machine_extraction,fields,0,values,0,citations,0,source_id}'
      IN ('1870620','1870644','1870670','1870700','1870727')
ORDER BY lexeme_id
"""


def active_ids(root, work, now, *, own_batch=None):
    # A previous selection is not a decision. Only defer current assignments.
    paths = [*root.glob('*/active-scope.json'), *root.glob('*/*/active-scope.json'),
             *work.glob('dain-anchor-recovery-*/body-review-manifest.json')]
    for path in paths:
        if own_batch is not None and path.is_relative_to(own_batch):
            continue
        if now - path.stat().st_mtime > 3600:
            continue
        for row in json.loads(path.read_bytes()):
            # Other dictionaries also write active-scope.json. Their cards
            # may nest the ID under entry or use a non-numeric marker key.
            if not isinstance(row, dict):
                continue
            entry = row.get('entry') or {}
            ident = row.get('id', row.get('lexeme_id', entry.get('id') if isinstance(entry, dict) else None))
            if isinstance(ident, (str, int)) and str(ident).isascii() and str(ident).isdigit():
                yield int(ident)
            elif path.parent.name == 'dain' or path.name == 'body-review-manifest.json':
                raise ValueError(f'Missing Dainihon assignment ID in {path}')


def candidate(row, scans):
    old = row['detail']['machine_extraction']['citations']
    field = next(f for f in row['detail']['machine_extraction']['fields'] if f['name']=='headword')
    c = field['values'][0]['citations'][0]
    s, p = c['source_id'], c['page']
    path = scans/s/f'{p}.jpg'
    if not path.is_file() or not path.with_suffix('.iiif.json').is_file():
        return 'missing_scan', None
    if any(z['page'] != p or z['source_id'] != s for z in old):
        return 'cross_page', None
    boxes = [z.get('bbox') for z in old]
    if not boxes or not all(boxes):
        return 'missing_bbox', None
    l, t = min(b[0] for b in boxes), min(b[1] for b in boxes)
    r, b = max(b[0]+b[2] for b in boxes), max(b[1]+b[3] for b in boxes)
    if r-l > 700 or b-t > 1600:
        return 'oversize_anchor', None
    return 'candidate', dict(row, source_id=s, page=p, anchor_page=p, source_path=str(path), anchor=[l,t,r,b])


def render(selected, pinned):
    groups = defaultdict(list)
    for row in selected:
        groups[row['source_id'], row['page']].append(row)
    pages = dict(review_pages(groups))

    def group(key):
        page = pages[key]
        text = page['raw_text']
        if text != pinned[key]['text']:
            raise ValueError(f'OCR changed on {key}')
        rows, rects = [], []
        with checked_scan(Path(groups[key][0]['source_path']), page['iiif_canvas_id'], page['input_sha256']) as (im, data, sha):
            for row in groups[key]:
                l,t,r,b = row['anchor']
                x0, x1 = max(0,math.floor(l)-825), min(im.width,math.ceil(r)+18)
                y0, y1 = max(0,math.floor(t)-350), min(im.height,math.ceil(max(b+500,t+1000)))
                prior = [(z['char_start'],z['char_end']) for c in row['detail']['machine_extraction']['citations']
                         for z in c.get('ocr_ranges', [dict(char_start=c['span_start'],char_end=c['span_end'])])]
                boxes = [dict(start=a,end=e,bbox=[x,y,xx-x,yy-y],quote=text[a:e],page=key[1],page_id=page['id'])
                         for a,e,x,y,xx,yy in page['line_regions']
                         if x0<=x<xx<=x1 and y0<=y<yy<=y1 and not any(a<v and u<e for u,v in prior)]
                if not boxes:
                    continue
                boxes.sort(key=lambda z:(-z['bbox'][0],z['bbox'][1]))
                rects.append((x0,y0,x1,y1))
                rows.append(dict(row,image_sha256=sha,image_size=list(im.size),rect=list(rects[-1]),
                                 body_only=boxes,body_citations=boxes,body_text=''.join(z['quote'] for z in boxes)))
            return {r['lexeme_id']:(dict(r,rgb_sha256=digest(tile.tobytes())),tile)
                    for r,tile in zip(rows,scan_crops(im,data,rects),strict=True)}

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = {k:v for batch in pool.map(group, groups) for k,v in batch.items()}
    return [results[r['lexeme_id']] for r in selected if r['lexeme_id'] in results]


def prepare(conn, folder, root):
    start = monotonic()
    if (folder/'body-review-manifest.json').exists():
        raise FileExistsError('Use a fresh review folder')
    conn.execute('SET TRANSACTION READ ONLY')
    conn.execute('SET LOCAL enable_seqscan=off')
    rows = conn.execute(PENDING).fetchall()
    conn.rollback()
    active = set(active_ids(root, folder.parent, time()))
    counts, eligible = Counter(), []
    for row in rows:
        if row['lexeme_id'] in active:
            counts['active'] += 1
            continue
        status, item = candidate(row, root/'scans')
        counts[status] += 1
        if item:
            eligible.append(item)
    eligible.sort(key=lambda r:(r['anchor'][3]-r['anchor'][1],r['source_id'],r['page'],r['anchor'][0]))
    pinned = source_pages(folder.parent/'ocr-candidate-layer-20261227-2019/source-pages.jsonl')
    pairs = render(eligible[:32], pinned)
    out = [dict(row,slot=i) for i,(row,_) in enumerate(pairs,1)]

    def save(first):
        tiles = [tile for _,tile in pairs[first:first+4]]
        sheet = Image.new('RGB',(sum(c.width for c in tiles)+8*(len(tiles)-1),max(c.height for c in tiles)+25),'white')
        draw, x = ImageDraw.Draw(sheet), 0
        for i,tile in enumerate(tiles,first+1):
            draw.text((x+2,4),str(i),fill='black')
            sheet.paste(tile,(x,25))
            x += tile.width+8
        sheet.save(folder/f'body-sheet-{first//4}.png',compress_level=1)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(save,range(0,len(out),4)))
    (folder/'body-review-manifest.json').write_text(json.dumps(out,ensure_ascii=False))
    result = dict(counts=counts,selected=len(out),seconds=monotonic()-start)
    (folder/'queue-audit.json').write_text(json.dumps(result))
    return result
