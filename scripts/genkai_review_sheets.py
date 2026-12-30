"""Bind a page's review candidates to the native scan and keep reading bands separate."""
from argparse import ArgumentParser
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
import json

from PIL import Image, ImageDraw
from kokusho_etl.langextract.corpus import load_profile, source_pages
from scripts.editorial_jpeg import decode_region

SCAN_DIR = Path('data/processed/genkai-992954')


def reading_bands(rects, size, split):
    if not split:
        return [rects]
    width, height = size
    groups = [[]]
    for rect in rects:
        if groups[-1]:
            previous = groups[-1][-1]
            forward_tier = rect[0] - previous[2] > width / 6 and rect[1] >= previous[3] - 24
            horizontal_gap = max(rect[0] - previous[2], previous[0] - rect[2])
            vertical_gap = max(rect[1] - previous[3], previous[1] - rect[3])
            column_width = max(rect[2] - rect[0], previous[2] - previous[0])
            # Some old OCR receipts link a body to a distant band in reverse order.
            distant_band = horizontal_gap > 2 * column_width and vertical_gap > height / 6
            if forward_tier or distant_band:
                groups.append([])
        groups[-1].append(rect)
    return groups


def crop_bounds(rects, size):
    width, height = size
    return (max(0, int(min(r[0] for r in rects)) - 70),
            max(0, int(min(r[1] for r in rects)) - 54),
            min(width, int(max(r[2] for r in rects)) + 54),
            min(height, int(max(r[3] for r in rects)) + 90))

def intersects(crop, line):
    left, top, right, bottom = crop
    line_left, line_top, line_right, line_bottom = line
    return left < line_right and line_left < right and top < line_bottom and line_top < bottom

def make_packets(rank, number, output, split):
    with rank.open() as candidates:
        target = next(row for row in map(json.loads, candidates) if row['page'] == number)
    page, = source_pages(load_profile('genkai'), [number])
    return make_page_packets(target, page, output, split)


def crop_recipe(target, page, split):
    identity = (target, page['input_sha256'], page['iiif_canvas_id'], page['line_regions'], split)
    return sha256(json.dumps(identity, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def sheet_digests(folder, count):
    paths = [folder / 'packets.json', *(folder / f'sheet-{i}.jpg' for i in range(1, count + 1))]
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in paths}


def make_batch(rank, output, split, workers, resume=False):
    with rank.open() as candidates:
        records = list(map(json.loads, candidates))
    numbers = {record['page'] for record in records}
    if not numbers or len(numbers) != len(records):
        raise ValueError('Expected one ranked record for each selected page')
    pages = {page['page']: page for page in source_pages(load_profile('genkai'), sorted(numbers))}
    manifest = output / 'batch-cache.json'
    implementation = sha256(Path(__file__).read_bytes()).hexdigest() if resume else None
    cache = {}
    if resume and manifest.is_file():
        previous = json.loads(manifest.read_bytes())
        if previous['implementation'] == implementation:
            cache = previous['pages']

    def render(target):
        number = target['page']
        page = pages[number]
        folder = output / str(number)
        if not resume:
            result = make_page_packets(target, page, folder, split)
            return dict(result=result, page=number)
        recipe = crop_recipe(target, page, split)
        source = read_scan(number)
        _, image_hash, sidecar = source
        sidecar_hash = sha256(sidecar).hexdigest()
        witness = cache.get(str(number))
        if (witness and (witness['recipe'], witness['image'], witness['sidecar'])
                == (recipe, image_hash, sidecar_hash)):
            try:
                if sheet_digests(folder, witness['result']['sheets']) == witness['files']:
                    return dict(witness, reused=True)
            except FileNotFoundError:
                pass
        result = make_page_packets(target, page, folder, split, source=source)
        return dict(page=number, result=result, recipe=recipe, image=image_hash,
                    sidecar=sidecar_hash, files=sheet_digests(folder, result['sheets']))

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rendered = list(pool.map(render, records))
    if resume:
        with NamedTemporaryFile(mode='w', dir=output, encoding='utf-8', delete=False) as scratch:
            json.dump(dict(implementation=implementation, pages={r['page']: r for r in rendered}),
                      scratch, indent=2)
            scratch.write('\n')
        Path(scratch.name).replace(manifest)
    return [dict(page=r['page'], **r['result'], **({'reused': True} if r.get('reused') else {}))
            for r in rendered]


def nearby_boxes(bounds, lines, sorted_x):
    found = set()
    x_positions, box_ids = sorted_x
    for crop in bounds:
        stop = bisect_left(x_positions, crop[2])
        found.update(i for i in box_ids[:stop] if intersects(crop, lines[i][2:]))
    return sorted(found)


def read_scan(number):
    path = SCAN_DIR / f'{number}.jpg'
    raw = path.read_bytes()
    return raw, sha256(raw).hexdigest(), path.with_suffix('.iiif.json').read_bytes()


def make_page_packets(target, page, output, split, *, source=None):
    number = target['page']
    assert page['page'] == number
    lines = page['line_regions']
    by_range = {(a,b):i for i,(a,b,*_) in enumerate(lines)}
    sorted_x = tuple(zip(*sorted((line[2], i) for i, line in enumerate(lines))))
    raw = page['raw_text']
    encoded, image_hash, metadata = source or read_scan(number)
    sidecar = json.loads(metadata)
    if (image_hash, page['iiif_canvas_id'], page['input_sha256']) != (
            sidecar['sha256'], sidecar['canvas'], sidecar['ocr_sha256']):
        raise ValueError(f'Original image or OCR changed for page {number}')
    output.mkdir(parents=True,exist_ok=True)
    records = []
    tiles = {}
    with Image.open(BytesIO(encoded)) as original:
        # Determine the union before decoding. Use exactly the same rectangles
        # for cropping, preserving full-page coordinates in the review record.
        crops_by_slot = []
        for row in target['items']:
            cited = set()
            for cite in row['citations']:
                a,b=cite['start'],cite['end']
                assert (cite['page'],cite['canvas_id'],cite['quote']) == (number,sidecar['canvas'],raw[a:b])
                box=by_range[a,b]
                assert list(lines[box][2:])==cite['xyxy']
                cited.add(box)
            rects = [cite['xyxy'] for cite in row['citations']]
            groups = reading_bands(rects, original.size, split)
            bounds = tuple(crop_bounds(group, original.size) for group in groups)
            for crop_box, group in zip(bounds, groups, strict=True):
                assert all(crop_box[0]<=l<r<=crop_box[2] and crop_box[1]<=t<b<=crop_box[3] for l,t,r,b in group)
            crops_by_slot.append((bounds, cited))
        rectangles = [box for bounds, _ in crops_by_slot for box in bounds]
        region = decode_region(encoded, original.size, rectangles) if rectangles and original.mode == 'RGB' else None
        scan, dx, dy = region or (original, 0, 0)
        for slot,row in enumerate(target['items'],1):
            bounds, cited = crops_by_slot[slot - 1]
            if bounds not in tiles:
                crops = []
                for l, t, r, b in bounds:
                    with scan.crop((l-dx, t-dy, r-dx, b-dy)).convert('RGB') as crop:
                        pane = Image.new('RGB', (crop.width + 12, crop.height + 25), 'white')
                        pane.paste(crop, (6, 25))
                        crops.append((pane, sha256(crop.tobytes()).hexdigest()))
                tiles[bounds] = (crops, [])
            crops, members = tiles[bounds]
            crop_groups = [dict(bounds=crop_box, rgb_sha256=checksum,
                                label=str(slot) if len(bounds) == 1 else f'{slot}:{i}/{len(bounds)}')
                           for i, (crop_box, (_, checksum)) in enumerate(zip(bounds, crops, strict=True), 1)]
            members.append(crop_groups)
            boxes = []
            for i in nearby_boxes(bounds, lines, sorted_x):
                a, b, *xyxy = lines[i]
                boxes.append(dict(box=i,a=a,b=b,raw_text=raw[a:b],rect=xyxy,receipt=i in cited))
            assert {b['box'] for b in boxes if b['receipt']}==cited
            records.append(dict(slot=slot,g=row,image_sha256=image_hash,canvas=sidecar['canvas'],
                                crops=crop_groups,boxes=boxes))

    rendered = []
    for crops, members in tiles.values():
        tile = []
        for i, (pane, _) in enumerate(crops):
            labels = [member[i]['label'] for member in members]
            label = ', '.join(labels)
            if len(labels) > 1:
                for member in members:
                    member[i]['sheet_label'] = label
            draw = ImageDraw.Draw(pane)
            label_width = int(draw.textlength(label)) + 9
            if label_width > pane.width:
                wider = Image.new('RGB', (label_width, pane.height), 'white')
                wider.paste(pane, (0, 0))
                pane = wider
                draw = ImageDraw.Draw(pane)
            draw.text((4, 4), label, fill='black')
            tile.append(pane)
        rendered.append(tile)

    pixels = 0
    sheet_paths = []
    for start in range(0, len(rendered), 4):
        panes=[p for row in rendered[start:start+4] for p in row]
        width,height=sum(p.width for p in panes),max(p.height for p in panes)
        with Image.new('RGB',(width,height),'white') as sheet:
            x=0
            for pane in panes:
                sheet.paste(pane,(x,0))
                x+=pane.width
            sheet_path = output / f'sheet-{start//4+1}.jpg'
            sheet.save(sheet_path, quality=97)
            sheet_paths.append(sheet_path)
        pixels+=width*height
    (output/'packets.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
    return dict(candidates=len(records),distinct_tiles=len(rendered),sheets=len(sheet_paths),pixels=pixels,
                spans=sum(sum(b['receipt'] for b in r['boxes']) for r in records),
                bytes=sum(p.stat().st_size for p in sheet_paths))

if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('rank',type=Path)
    parser.add_argument('page',help='A page number, or "all" to render the ranked pages together')
    parser.add_argument('output',type=Path)
    parser.add_argument('--full-rectangle',action='store_true')
    parser.add_argument('--workers',type=int,default=6)
    parser.add_argument('--resume',action='store_true',help='Reuse batch sheets whose inputs and outputs still match')
    args=parser.parse_args()
    start=perf_counter()
    if args.workers < 1:
        parser.error('--workers must be positive')
    if args.page == 'all':
        pages = make_batch(args.rank, args.output, not args.full_rectangle, args.workers, args.resume)
        result = dict(pages=len(pages), candidates=sum(p['candidates'] for p in pages),
                      sheets=sum(p['sheets'] for p in pages), results=pages)
    else:
        if args.resume:
            parser.error('--resume requires page selection "all"')
        try:
            number = int(args.page)
        except ValueError:
            parser.error('page must be a number or "all"')
        result=make_packets(args.rank,number,args.output,not args.full_rectangle)
    print(json.dumps(dict(result,seconds=perf_counter()-start)))
