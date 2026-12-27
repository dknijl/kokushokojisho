"""Make compact original-image review sheets with one JPEG decode per source scan."""
import argparse
from collections import defaultdict
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
import sqlite3
from io import BytesIO
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import json
import math

from PIL import Image, ImageDraw

from kokusho_etl.storage import digest
from scripts.editorial_packets import PRIORITY, rows


def selected_tasks(packet, limit):
    tasks = []
    for task in packet['tasks']:
        if task['category'] != 'headword' or task['reason'] in ('source_mismatch', 'shared_source_anchor'):
            continue
        boxes = [rect for page, _a, _b, rect in task['source_spans'] if page == packet['page'] and rect]
        if not boxes:
            continue
        left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
        right, bottom = max(b[2] for b in boxes), max(b[3] for b in boxes)
        if right - left > 470 or bottom - top > 950:
            continue
        tasks.append(dict(task, bounds=[left, top, right, bottom]))
    return sorted(tasks, key=lambda r: (PRIORITY[r['reason']], r['bounds'][1], -r['bounds'][0], r['id']))[:limit]


def index_packets(packets, output):
    """Build a self-contained snapshot in queue order, including empty scans."""
    if output.suffix != '.sqlite':
        raise ValueError('Use a .sqlite path for the packet index')
    with TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / 'scans.sqlite'
        _write_index(packets, staged)
        # Publish only a committed snapshot, without replacing an earlier queue.
        output.hardlink_to(staged)


def _write_index(packets, output):
    with closing(sqlite3.connect(output)) as db, db:
        db.execute('BEGIN')
        db.execute("""CREATE TABLE scans (
            source TEXT, page INTEGER, position INTEGER, url TEXT, canvas TEXT,
            tasks BLOB, PRIMARY KEY (source, page))""")
        for position, packet in enumerate(rows(packets)):
            tasks = selected_tasks(packet, len(packet['tasks']))
            db.execute('INSERT INTO scans VALUES (?, ?, ?, ?, ?, ?)', (
                packet['source_id'], packet['page'], position, packet['url'],
                packet['canvas_id'], b'\n'.join(
                    json.dumps(task, ensure_ascii=False, separators=(',', ':')).encode() for task in tasks)))


def review_packets(path, keys, limit):
    if path.suffix != '.sqlite':
        for packet in rows(path):
            key = packet['source_id'], packet['page']
            if key in keys:
                yield key, packet['url'], packet['canvas_id'], selected_tasks(packet, limit)
        return

    query = 'SELECT position, url, canvas, tasks FROM scans WHERE source=? AND page=?'
    with closing(sqlite3.connect(path.absolute().as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        matches = [(pos, key, url, canvas, tasks) for key in keys
                   for pos, url, canvas, tasks in db.execute(query, key)]
    for _, key, url, canvas, tasks in sorted(matches):
        # One decoder call for the requested prefix, even for an empty scan.
        prefix = b','.join(tasks.split(b'\n', limit)[:limit])
        yield key, url, canvas, json.loads(b'[' + prefix + b']')


def tile(image, rect):
    left, top, right, bottom = rect
    bounds = (max(0, math.floor(left) - 38), max(0, math.floor(top) - 14),
              min(image.width, math.ceil(right) + 55), min(image.height, math.ceil(bottom) + 45))
    l, t, r, b = bounds
    if not (l < r and t < b):
        raise ValueError(f'OCR crop falls outside the source image: {rect}')
    return image.crop(bounds), bounds


def render_scan(raw, key, spec):
    result = []
    with Image.open(BytesIO(raw)) as origin:
        scan = origin if origin.mode == 'RGB' else origin.convert('RGB')
        for task in spec['tasks']:
            crop, bounds = tile(scan, task['bounds'])
            record = dict(task, source_id=key[0], page=key[1], url=spec['url'],
                          image_sha256=spec['sha256'], crop_bounds=bounds,
                          rgb_sha256=digest(crop.tobytes()))
            result.append((record, crop))
    return result


def render(images, grouped, *, repeated=False, workers=4):
    def process(key):
        spec = grouped[key]
        if repeated:
            return [item for task in spec['tasks']
                    for item in render_scan(images[key], key, dict(spec, tasks=[task]))]
        return render_scan(images[key], key, spec)

    # map preserves queue order, including the slot numbers on each sheet.
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return [item for batch in pool.map(process, grouped) for item in batch]


def draw_heading_pointer(draw, origin, bounds, heading):
    """Point to the OCR heading from the sheet margins without covering print."""
    offset, header = origin
    left, top, right, bottom = bounds
    x = offset + round((heading[0] + heading[2]) / 2 - left)
    y = header + round(heading[1] - top)
    if offset <= x < offset + right-left and header <= y < header + bottom-top:
        color = '#b11c24'
        draw.polygon(((x-4,header-10),(x+4,header-10),(x,header-2)),fill=color)
        gutter = offset + right-left
        draw.polygon(((gutter+8,y-4),(gutter+8,y+4),(gutter+1,y)),fill=color)


def write_sheets(output, assembled, workers):
    def write_sheet(i):
        cards = []
        group = assembled[i:i+4]
        sheet = Image.new('RGB',(sum(p.width+12 for _,p in group),
                                max(p.height for _,p in group)+28),'white')
        draw = ImageDraw.Draw(sheet)
        offset = 0
        name = f'review-{i//4+1:02}.png'
        for n,(record,pic) in enumerate(group,i+1):
            draw.text((offset+1,2),f"{n} / {record['source_id']} / {record['page']}",fill='black')
            sheet.paste(pic,(offset,24))
            heading = next(rect for page, _a, _b, rect in record['source_spans'] if page == record['page'] and rect)
            draw_heading_pointer(draw,(offset,24),record['crop_bounds'],heading)
            cards.append(dict(record,slot=n,sheet=name,sheet_x=offset,sheet_y=24))
            offset += pic.width+12
        sheet.save(output/name,compress_level=2)
        return cards, name, digest((output/name).read_bytes())

    records, hashes = [], {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for cards, name, checksum in pool.map(write_sheet, range(0, len(assembled), 4)):
            records.extend(cards)
            hashes[name] = checksum
    return records, hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('packets', type=Path)
    parser.add_argument('--index', type=Path, help='Build a standalone .sqlite snapshot and exit')
    parser.add_argument('images', type=Path, nargs='?', help='Pinned IIIF source images')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--per-scan', type=int, default=12)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--compare', action='store_true')
    args = parser.parse_args()
    if args.index:
        if args.images or args.output or args.compare:
            parser.error('--index is a separate preparation step')
        index_packets(args.packets, args.index)
        return
    if not args.images or not args.output:
        parser.error('rendering requires images and --output')
    if args.per_scan < 1 or args.workers < 1:
        parser.error('--per-scan and --workers must be positive')
    start = perf_counter()
    manifest = json.loads(args.images.read_bytes())['images']
    keys = {(r['source_id'],r['page']):r for r in manifest}
    if len(keys) != len(manifest):
        raise ValueError('Repeated source image')
    inputs = {}
    grouped = {}
    for key, url, canvas, tasks in review_packets(args.packets, keys, args.per_scan):
        spec = keys[key]
        path = Path(spec['path'])
        raw = path.read_bytes()
        if digest(raw) != spec['sha256'] or canvas != spec['canvas']:
            raise ValueError(f'Changed source image: {key}')
        if tasks:
            inputs[key] = raw
            grouped[key] = dict(tasks=tasks, url=url, sha256=spec['sha256'])
    if not grouped:
        raise ValueError('No source-aligned candidates in the selected scans')
    assembled = render(inputs, grouped, workers=args.workers)
    report = dict(scans=len(grouped), crops=len(assembled), prepare_seconds=perf_counter()-start)
    if args.compare:
        timings = defaultdict(list)
        expected = [r for r, _ in assembled]
        for repeat in (False, True, True, False, False, True):
            begin = perf_counter()
            values = render(inputs, grouped, repeated=repeat, workers=args.workers)
            timings['per_crop' if repeat else 'per_scan'].append(perf_counter()-begin)
            if [r for r, _ in values] != expected:
                raise ValueError('The two crop methods do not produce the same pixels')
        report['trials'] = dict(timings)
        report['speedup'] = median(timings['per_crop']) / median(timings['per_scan'])
    args.output.mkdir(parents=True, exist_ok=True)
    report['cards'], report['sheet_sha256'] = write_sheets(args.output, assembled, args.workers)
    (args.output/'proof.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='cards'},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
