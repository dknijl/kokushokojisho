"""Make compact original-image review sheets with one JPEG decode per source scan."""
import argparse
from collections import defaultdict
from contextlib import closing, nullcontext
from concurrent.futures import ThreadPoolExecutor, as_completed
import sqlite3
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import json
import math
import os
import sys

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
        if len(boxes) == 1:
            left, top, right, bottom = boxes[0]
        else:
            xs, ys, ends, bases = zip(*boxes)
            left, top, right, bottom = min(xs), min(ys), max(ends), max(bases)
        if right - left > 470 or bottom - top > 950:
            continue
        tasks.append(((PRIORITY[task['reason']], top, -left, task['id']),
                      task, [left, top, right, bottom]))
    tasks.sort(key=lambda item: item[0])
    return [dict(task, bounds=bounds) for _, task, bounds in tasks[:limit]]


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


def review_packets(path, keys, limit, workers=8):
    if path.suffix != '.sqlite':
        from scripts.editorial_native import selected_rows
        selected = selected_rows(path, keys, workers)
        for packet in (rows(path) if selected is None else selected):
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


def crop_bounds(image, rect):
    left, top, right, bottom = rect
    bounds = (max(0, math.floor(left) - 38), max(0, math.floor(top) - 14),
              min(image.width, math.ceil(right) + 55), min(image.height, math.ceil(bottom) + 45))
    l, t, r, b = bounds
    if not (l < r and t < b):
        raise ValueError(f'OCR crop falls outside the source image: {rect}')
    return bounds


def render_scan(raw, key, spec, *, partial=True, cache=None):
    from PIL import Image
    from scripts.editorial_jpeg import decode_region

    result = []
    with Image.open(BytesIO(raw)) as origin:
        boxes = [crop_bounds(origin, task['bounds']) for task in spec['tasks']]
        pixels = {}
        if cache:
            for box in boxes:
                if entry := cache.crops.get((spec['sha256'], box)):
                    pixels[box] = entry
        missing = [box for box in boxes if box not in pixels]
        region = None
        if partial and missing and origin.format == 'JPEG' and origin.mode == 'RGB' and raw.endswith(b'\xff\xd9'):
            region = decode_region(raw, origin.size, missing)
        scan, x, y = region or (origin, 0, 0)
        for task, bounds in zip(spec['tasks'], boxes, strict=True):
            if bounds not in pixels:
                l, t, r, b = bounds
                crop = scan.crop((l-x, t-y, r-x, b-y))
                if crop.mode != 'RGB':
                    crop = crop.convert('RGB')
                pixels[bounds] = crop, digest(crop.tobytes())
                if cache:
                    cache.crops.put((spec['sha256'], bounds), pixels[bounds], crop.width*crop.height*4 + 512)
            crop, checksum = pixels[bounds]
            record = dict(task, source_id=key[0], page=key[1], url=spec['url'],
                          image_sha256=spec['sha256'], crop_bounds=bounds,
                          rgb_sha256=checksum)
            result.append((record, crop))
    return result


def render(images, grouped, *, repeated=False, workers=4):
    def process(key):
        spec = grouped[key]
        if repeated:
            return [item for task in spec['tasks']
                    for item in render_scan(images[key], key, dict(spec, tasks=[task]), partial=False)]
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


def write_sheet(output, i, group, cache=None, key=None):
    from PIL import Image, ImageDraw

    cards = []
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
    from scripts.editorial_native import encode_sheet
    data = encode_sheet(sheet)
    if data is None:
        sheet.save(output / name, compress_level=2)
        data = (output / name).read_bytes()
    else:
        (output / name).write_bytes(data)
    result = cards, name, digest(data)
    if cache:
        cache.sheets.put(key, (result, data), len(data) + len(json.dumps(result)))
    return result


def collect_sheets(results):
    records, hashes = [], {}
    for cards, name, checksum in results:
        records.extend(cards)
        hashes[name] = checksum
    return records, hashes


def write_sheets(output, assembled, workers):
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(write_sheet, output, i, assembled[i:i+4])
                   for i in range(0, len(assembled), 4)]
        return collect_sheets(f.result() for f in futures)


def read_proof(output, proof_sha256):
    raw = (output / 'proof.json').read_bytes()
    if digest(raw) != proof_sha256:
        raise ValueError('Previous proof does not match its pinned SHA-256')
    return json.loads(raw)


def matching_sheets(proof, grouped):
    expected = [dict(task, source_id=key[0], page=key[1], url=spec['url'],
                     image_sha256=spec['sha256'])
                for key, spec in grouped.items() for task in spec['tasks']]
    derived = {'crop_bounds', 'rgb_sha256', 'slot', 'sheet', 'sheet_x', 'sheet_y'}

    for i in range(0, len(expected), 4):
        name = f'review-{i//4+1:02}.png'
        cards = proof['cards'][i:i+4]
        if any(c['sheet'] != name or c['slot'] != n for n, c in enumerate(cards, i+1)):
            continue
        if [{k: v for k, v in c.items() if k not in derived} for c in cards] != expected[i:i+4]:
            continue
        yield i // 4, cards, name, proof['sheet_sha256'].get(name)


def reusable_sheets(output, proof_sha256, grouped, workers, executor=None):
    """Use only pinned records with identical ordered tasks and intact files."""
    proof = read_proof(output, proof_sha256)

    def check(item):
        index, cards, name, checksum = item
        try:
            if digest((output / name).read_bytes()) == checksum:
                return index, (cards, name, checksum)
        except FileNotFoundError:
            pass

    with (nullcontext(executor) if executor else ThreadPoolExecutor(max_workers=workers)) as pool:
        return dict(item for item in pool.map(check, matching_sheets(proof, grouped)) if item)


def verify_files(files, workers, executor):
    from scripts.editorial_native import verify_hashes

    verified = verify_hashes(files, workers)
    if verified is not None:
        return verified

    def check(item):
        path, checksum = item
        try:
            return digest(path.read_bytes()) == checksum
        except FileNotFoundError:
            return False

    with (nullcontext(executor) if executor else ThreadPoolExecutor(max_workers=workers)) as pool:
        return all(pool.map(check, files))


def verify_uncached(args, keys, selected, executor):
    """Rebuild the task list from disk and hash all original images and PNGs."""
    proof = read_proof(args.output, args.reuse_proof_sha256)
    files, grouped = [], {}
    for key, url, canvas, tasks in selected:
        spec = keys[key]
        if canvas != spec['canvas']:
            raise ValueError(f'Changed source image: {key}')
        files.append((Path(spec['path']), spec['sha256']))
        if tasks:
            grouped[key] = dict(tasks=tasks, url=url, sha256=spec['sha256'])
    count = sum(len(spec['tasks']) for spec in grouped.values())
    if (not count or count != len(proof['cards']) or count != proof['crops']
            or len(grouped) != proof['scans']):
        return None
    sheets = {name: checksum for _, _, name, checksum in matching_sheets(proof, grouped)}
    if len(sheets) != (count+3)//4 or sheets != proof['sheet_sha256']:
        return None
    files.extend((args.output / name, checksum) for name, checksum in sheets.items())
    if verify_files(files, args.workers, executor):
        return dict(scans=len(grouped), crops=count, sheet_sha256=sheets,
                    reused_sheets=len(sheets), verification='sha256',
                    proof_sha256=args.reuse_proof_sha256)


def sheet_keys(grouped):
    # The slot determines both label numbering and sheet name.
    records = [(key, spec['sha256'], spec['url'], task)
               for key, spec in grouped.items() for task in spec['tasks']]
    for i in range(0, len(records), 4):
        yield digest(json.dumps([i, records[i:i+4]], ensure_ascii=False).encode())


def render_sheets(output, inputs, grouped, workers, reused=None, cache=None):
    """Start PNGs as their crops arrive, retaining the original slot order."""
    reused = reused or {}
    count = sum(len(spec['tasks']) for spec in grouped.values())
    groups = [[None] * min(4, count-i) for i in range(0, count, 4)]
    sheets = dict(reused)
    if len(reused) == len(groups):
        return (*collect_sheets(reused[i] for i in range(len(groups))), perf_counter())
    # Initialize Pillow once before starting concurrent plugin loads.
    from PIL import Image
    Image.preinit()
    # A late decode error must not leave earlier sheets paired with an old proof.
    with TemporaryDirectory(dir=output) as temp, ThreadPoolExecutor(max_workers=workers) as pool:
        staged = Path(temp)
        slots, writes = {}, {}
        keys = list(sheet_keys(grouped)) if cache else []
        for index, key in enumerate(keys):
            if index not in sheets and (entry := cache.sheets.get(key)):
                result, data = entry
                (staged / result[1]).write_bytes(data)
                sheets[index] = result
        offset = 0
        for key, spec in grouped.items():
            needed = [(n, task) for n, task in enumerate(spec['tasks'], offset)
                      if n // 4 not in sheets]
            offset += len(spec['tasks'])
            if needed:
                positions, tasks = zip(*needed)
                job = pool.submit(render_scan, inputs[key], key, dict(spec, tasks=tasks), cache=cache)
                slots[job] = positions
        for scan in as_completed(slots):
            for slot, item in zip(slots.pop(scan), scan.result(), strict=True):
                index, pos = divmod(slot, 4)
                group = groups[index]
                group[pos] = item
                if None not in group:
                    writes[index] = pool.submit(write_sheet, staged, index*4, group,
                                                cache, keys[index] if cache else None)
                    groups[index] = None
        prepared = perf_counter()
        for index, job in writes.items():
            sheets[index] = job.result()
        for index in sheets.keys() - reused.keys():
            name = sheets[index][1]
            (staged / name).replace(output / name)
    return (*collect_sheets(sheets[i] for i in range(len(groups))), prepared)


def load_scans(packets, keys, limit, workers):
    return load_selected(review_packets(packets, keys, limit, workers), keys, workers)


def load_selected(selected, keys, workers, executor=None):
    def load(packet):
        key, url, canvas, tasks = packet
        spec = keys[key]
        raw = Path(spec['path']).read_bytes()
        if digest(raw) != spec['sha256'] or canvas != spec['canvas']:
            raise ValueError(f'Changed source image: {key}')
        return key, raw, dict(tasks=tasks, url=url, sha256=spec['sha256'])

    inputs, grouped = {}, {}
    with (nullcontext(executor) if executor else ThreadPoolExecutor(max_workers=workers)) as pool:
        for key, raw, spec in pool.map(load, selected):
            if spec['tasks']:
                inputs[key] = raw
                grouped[key] = spec
    if not grouped:
        raise ValueError('No source-aligned candidates in the selected scans')
    return inputs, grouped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('packets', type=Path)
    parser.add_argument('--index', type=Path, help='Build a standalone .sqlite snapshot and exit')
    parser.add_argument('images', type=Path, nargs='?', help='Pinned IIIF source images')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--per-scan', type=int, default=12)
    parser.add_argument('--workers', type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument('--reuse-proof-sha256', help='Trusted digest of the previous output/proof.json')
    parser.add_argument('--watch-local', action='store_true', help='Use kqueue for unchanged local files after hash verification')
    parser.add_argument('--no-cache', action='store_true', help='Disable all resident image and proof caches')
    parser.add_argument('--serve', action='store_true', help='Process JSON lines on stdin until EOF')
    parser.add_argument('--compare', action='store_true')
    args = parser.parse_args()
    if args.watch_local:
        import select
        if args.no_cache or not args.serve or not hasattr(select, 'kqueue'):
            parser.error('--watch-local requires --serve with caching and kqueue')
    if args.serve and (args.compare or args.index or args.reuse_proof_sha256):
        parser.error('--serve accepts normal render requests only')
    if args.reuse_proof_sha256 and (args.index or args.compare):
        parser.error('Proof reuse is only available for normal rendering')
    if args.index:
        if args.images or args.output or args.compare:
            parser.error('--index is a separate preparation step')
        index_packets(args.packets, args.index)
        return
    if not args.images or not args.output:
        parser.error('rendering requires images and --output')
    if args.per_scan < 1 or args.workers < 1:
        parser.error('--per-scan and --workers must be positive')
    if args.serve:
        from scripts.editorial_cache import RenderCache
        session = nullcontext(None) if args.no_cache else closing(RenderCache(args.watch_local))
        with session as cache, ThreadPoolExecutor(max_workers=args.workers) as executor:
            serve(args, executor, cache)
    else:
        print(json.dumps(run_request(args), ensure_ascii=False, indent=2))


def serve(args, executor, cache):
    default = args.per_scan
    for line in sys.stdin:
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or request.keys() - {'per_scan', 'reuse_proof_sha256'}:
                raise ValueError('Expected per_scan and/or reuse_proof_sha256')
            limit = request.get('per_scan', default)
            if type(limit) is not int or limit < 1 or limit > sys.maxsize:
                raise ValueError('Invalid per_scan')
            pin = request.get('reuse_proof_sha256')
            if pin is not None and (not isinstance(pin, str) or len(pin) != 64):
                raise ValueError('Invalid proof digest')
            args.per_scan, args.reuse_proof_sha256 = limit, pin
            result = run_request(args, cache, executor)
        except Exception as exc:
            result = {'error': str(exc)}
        print(json.dumps(result, ensure_ascii=False), flush=True)


def request_selection(args):
    manifest = json.loads(args.images.read_bytes())['images']
    keys = {(r['source_id'],r['page']):r for r in manifest}
    if len(keys) != len(manifest):
        raise ValueError('Repeated source image')
    # On a fresh render, load Pillow while the native JSONL reader releases the GIL.
    if not args.reuse_proof_sha256 and args.workers > 1 and 'PIL.ImageDraw' not in sys.modules and args.packets.suffix != '.sqlite':
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(list, review_packets(args.packets, keys, args.per_scan, args.workers))
            from PIL import Image, ImageDraw
            Image.preinit()
            selected = pending.result()
    else:
        selected = list(review_packets(args.packets, keys, args.per_scan, args.workers))
    return keys, selected


def run_request(args, cache=None, executor=None):
    start = perf_counter()
    if cache:
        keys, selected = cache.select((args.packets, args.images), args.per_scan,
                                      lambda: request_selection(args))
    else:
        keys, selected = request_selection(args)
    if args.no_cache and args.reuse_proof_sha256:
        result = verify_uncached(args, keys, selected, executor)
        if result:
            return dict(result, prepare_seconds=perf_counter()-start)
    if cache and args.reuse_proof_sha256:
        result = cache.verify(args.reuse_proof_sha256, keys, selected, executor)
        if result:
            return dict(result, prepare_seconds=perf_counter()-start,
                        reused_sheets=len(result['sheet_sha256']))
    inputs, grouped = load_selected(selected, keys, args.workers, executor)
    args.output.mkdir(parents=True, exist_ok=True)
    report = dict(scans=len(grouped), crops=sum(len(spec['tasks']) for spec in grouped.values()))
    if args.compare:
        from statistics import median

        assembled = render(inputs, grouped, workers=args.workers)
        report['prepare_seconds'] = perf_counter()-start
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
        report['cards'], report['sheet_sha256'] = write_sheets(args.output, assembled, args.workers)
    else:
        reused = {}
        if args.reuse_proof_sha256:
            reused = reusable_sheets(args.output, args.reuse_proof_sha256, grouped, args.workers, executor)
            report['reused_sheets'] = len(reused)
        report['cards'], report['sheet_sha256'], prepared = render_sheets(
            args.output, inputs, grouped, args.workers, reused, cache)
        report['prepare_seconds'] = prepared - start
    proof = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode()
    with TemporaryDirectory(dir=args.output) as temp:
        staged = Path(temp) / 'proof.json'
        staged.write_bytes(proof)
        staged.replace(args.output / 'proof.json')
    report['proof_sha256'] = digest(proof)
    del report['cards']
    if cache:
        cache.remember(report, keys, selected, args.output)
    return report


if __name__ == '__main__':
    main()
