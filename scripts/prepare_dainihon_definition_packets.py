"""Group unresolved Dainihon definitions by the original scan."""

from argparse import ArgumentParser
from bisect import bisect_left, bisect_right
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache
import json
from pathlib import Path
from time import perf_counter

from PIL import Image, ImageDraw

from scripts.dain_review_sheets import review_tile, review_window, write_review
from scripts.review_sources import checked_scan, review_pages, scan_crops
from kokusho_etl.storage import digest
from scripts.index_dainihon_anchors import SOURCES


def select_pages(inventory, originals, skipped, limit):
    @cache
    def available(source, page):
        scan = originals / source / f'{page}.jpg'
        return scan.is_file() and scan.with_suffix('.iiif.json').is_file()

    frames = defaultdict(list)
    with inventory.open() as stream:
        for line in stream:
            row = json.loads(line)
            if row['id'] in skipped or 'definition' not in row['pending_fields']:
                continue
            for cite in row['heading_citations']:
                source, page = cite.get('source_id'), cite.get('page')
                if source not in SOURCES or not cite.get('bbox') or not isinstance(page, int):
                    continue
                if available(source, page):
                    frames[source, page].append((row, cite))
                    break
    return sorted(frames.items(), key=lambda frame: (-len(frame[1]), frame[0]))[:limit]


def save_sheet(tiles, path):
    width = max(tile.width for _, tile in tiles) + 4
    height = max(tile.height for _, tile in tiles) + 22
    sheet = Image.new('RGB', (width * min(4, len(tiles)), height * ((len(tiles) + 3) // 4)), 'white')
    labels = ImageDraw.Draw(sheet)
    for index, (slot, tile) in enumerate(tiles):
        top, left = divmod(index, 4)
        labels.text((left * width + 2, top * height + 2), str(slot), fill='black')
        sheet.paste(tile, (left * width, top * height + 19))
    sheet.save(path, quality=92)


def review_top(cite, fragments):
    """Include the start of the printed row when nearby columns locate it."""
    x, y, _, _ = cite['bbox']
    default = max(0, int(y) - 145)
    starts = sorted(round(top) for left, top, right, bottom in (fragment['bbox'] for fragment in fragments)
                    if x - 850 < left < x + 375
                    and y - 720 <= top <= y + 65
                    and 17 <= right - left <= 155 and bottom - top >= 255)
    if len(starts) < 5:
        return default

    def support(top):
        return bisect_right(starts, top + 35) - bisect_left(starts, top - 35)

    start = max(starts, key=support)
    if support(start) < 5:
        return default
    return max(0, min(default, start - 45))


def edge_fragment(cite, fragments, width, height):
    """Suggest the next printed row or leaf from a jump in OCR order."""
    x, y, w, h = cite['bbox']
    if cite.get('evidence_kind') == 'ndl_ocr':
        spans = [(cite['span_start'], cite['span_end'], cite['quote'])]
    else:
        spans = [(o['char_start'], o['char_end'], o['raw_text']) for o in cite.get('ocr_ranges', [])]
    anchor = None
    for fragment in fragments:
        l, t, r, b = fragment['bbox']
        if not (x < r and l < x + w and y < b and t < y + h):
            continue
        if any(fragment['start'] <= a < end <= fragment['end']
               and fragment['text'][a - fragment['start']:end - fragment['start']] == text
               for a, end, text in spans):
            anchor = fragment
            break
    if anchor is None:
        return None
    for fragment in fragments[anchor['i'] + 1:anchor['i'] + 25]:
        l, t, r, b = fragment['bbox']
        if not 0 <= l < r <= width or not 0 <= t < b <= height:
            continue
        # Column order resets to the right at a new row and to the top just
        # across the gutter at a new leaf. Page numbers can precede the line.
        if (l > x + width * 0.21 and y + 250 < t < y + 1050
                or x >= width / 2 and x - width * 0.15 < l < x - 140 and y - t > height * 0.43):
            return fragment
    return None


def prepare(inventory, originals, output, limit, skipped, *, edge_context=False, review_sheets=False):
    started = perf_counter()
    # Respect live assignments only in the shared production workspace.
    # Historical manifests must never permanently disqualify an empty entry.
    root = originals.resolve().parent
    if originals.name == 'scans' and output.resolve().is_relative_to(root):
        from time import time
        from scripts.dain_direct_review import active_ids
        dot = Path.home() / 'temp/dot/kojimaru'
        if output.name == 'dain' and output.parent.name.startswith('priority-editorial-'):
            review_sheets = True
        own_batch = root / output.resolve().relative_to(root).parts[0]
        assigned = active_ids(root, dot, time(), own_batch=own_batch)
        skipped = set(skipped).union(map(str, assigned))
    frames = select_pages(inventory, originals, skipped, limit)
    if not frames:
        raise ValueError('No pending definitions with a cached original')
    output.mkdir()
    pages = dict(review_pages(key for key, _ in frames))

    def render(job):
        (source, number), entries, offset = job
        cards = []
        page = pages[source, number]
        scan = originals / source / f'{number}.jpg'
        raw = page['raw_text']
        fragments = [dict(i=i, start=a, end=b, text=raw[a:b], bbox=box)
                     for i, (a, b, *box) in enumerate(page['line_regions'])]
        ordered = sorted(entries, key=lambda pair: (round(pair[1]['bbox'][1] / 350), -pair[1]['bbox'][0]))
        edge_cards = []
        with checked_scan(scan, page['iiif_canvas_id'], page['input_sha256']) as (original, jpeg, image_sha):
            tiles = []
            boxes = []
            for row, cite in ordered:
                if cite['canvas_id'] != page['iiif_canvas_id']:
                    raise ValueError(f'Published heading points at a different canvas: {row["id"]}')
                if cite.get('evidence_kind') == 'ndl_ocr':
                    a, b = cite['span_start'], cite['span_end']
                    if not 0 <= a < b <= len(raw) or raw[a:b] != cite['quote']:
                        raise ValueError(f'Published heading differs from the captured OCR: {row["id"]}')
                x, y, w, h = cite['bbox']
                if not (0 <= x < x + w <= original.width and 0 <= y < y + h <= original.height):
                    raise ValueError(f'Published heading lies outside its source scan: {row["id"]}')
                boxes.append((max(0, int(x) - 570), review_top(cite, fragments),
                              min(original.width, int(x + w) + 115), min(original.height, int(y + h) + 695)))
            for (row, cite), bounds in zip(ordered, boxes, strict=True):
                l, t, r, b = bounds
                slot = offset + len(cards) + 1
                header = dict(slot=slot, id=row['id'], key=row['key'], heading=row['headword'], reading=row['reading'],
                              source=cite, receipt_sha256=row['receipt_sha256'], source_id=source, page=number,
                              region=list(bounds), rgb_sha256=None, scan=str(scan),
                              original_sha256=image_sha, ocr_sha256=page['input_sha256'])
                header['ocr_fragments'] = [
                    fragment for fragment in fragments
                    if (l < fragment['bbox'][2] and fragment['bbox'][0] < r
                        and t < fragment['bbox'][3] and fragment['bbox'][1] < b)
                ]
                cards.append(header)

            proposals = defaultdict(list)
            if edge_context:
                for card in cards:
                    fragment = edge_fragment(card['source'], fragments, *original.size)
                    if fragment is None:
                        continue
                    l, t, r, b = fragment['bbox']
                    bounds = (max(0, int(l) - 275), max(0, int(t) - 150),
                              min(original.width, int(r) + 58), min(original.height, int(b) + 580))
                    proposals[bounds].append((card, fragment))

            windows = [review_window(c,original.size) for c in cards] if review_sheets else []
            crops = scan_crops(original, jpeg, boxes + list(proposals) + windows)
            for card in cards:
                tile = next(crops)
                card['rgb_sha256'] = digest(tile.tobytes())
                tile.thumbnail((316, 438))
                tiles.append((card['slot'], tile))
            edge_tiles = []
            for bounds, matches in proposals.items():
                tile = next(crops)
                tile_sha = digest(tile.tobytes())
                for card, anchor in matches:
                    edge_cards.append(dict(slot=card['slot'], id=card['id'], source_id=source, page=number,
                        region=bounds, anchor=anchor, rgb_sha256=tile_sha,
                        original_sha256=image_sha, ocr_sha256=page['input_sha256']))
                tile.thumbnail((316, 438))
                edge_tiles.append(('/'.join(str(card['slot']) for card, _ in matches), tile))
            wide = [review_tile(c,fragments,next(crops)) for c in cards] if windows else []
        for i in range(0, len(tiles), 16):
            save_sheet(tiles[i:i+16], output / f'{source}-{number}-{i//16+1}.jpg')

        if edge_context:
            for i in range(0, len(edge_tiles), 16):
                save_sheet(edge_tiles[i:i+16], output / f'edge-{source}-{number}-{i//16+1}.jpg')
        return cards, edge_cards, wide

    # Assign slots before dispatch so page completion order cannot change proof bytes.
    jobs = []
    offset = 0
    for key, entries in frames:
        jobs.append((key, entries, offset))
        offset += len(entries)
    with ThreadPoolExecutor(max_workers=min(3, len(jobs))) as pool:
        groups = list(pool.map(render, jobs))
    cards = [card for group, _, _ in groups for card in group]
    (output / 'packet.json').write_text(json.dumps(cards, ensure_ascii=False) + '\n')
    summary = dict(entries=len(cards), originals=len(frames), seconds=perf_counter()-started,
                   document_pages=[dict(source_id=source,page=page,entries=len(entries))
                                   for (source, page), entries in frames])
    if edge_context:
        edges = [edge for _, group, _ in groups for edge in group]
        (output / 'edge-context.json').write_text(json.dumps(edges, ensure_ascii=False) + '\n')
        summary['edge_context'] = len(edges)
        summary['edge_windows'] = len({(e['source_id'], e['page'], e['region']) for e in edges})
    if review_sheets:
        summary['review_sha256'] = write_review(output,cards,[v for _,_,wide in groups for v in wide])
        summary['seconds'] = perf_counter()-started
    (output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    return summary


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path)
    parser.add_argument('originals', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--pages', type=int, default=4)
    parser.add_argument('--skip-packet', type=Path, action='append', default=[])
    parser.add_argument('--edge-context', action='store_true',
                        help='Render possible continuations at row and leaf boundaries for image review')
    parser.add_argument('--review-sheets', action='store_true',
                        help='Build broad review sheets and OCR lines from the same decoded pages')
    args = parser.parse_args()
    if args.pages < 1:
        parser.error('--pages must be positive')
    skipped = {row['id'] for path in args.skip_packet for row in json.loads(path.read_bytes())}
    print(json.dumps(prepare(args.inventory, args.originals, args.output, args.pages, skipped,
                             edge_context=args.edge_context, review_sheets=args.review_sheets), ensure_ascii=False))


if __name__ == '__main__':
    main()
