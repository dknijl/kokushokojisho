"""Render ranked Kagakushu marks without retaining full scans between pages."""
import argparse
from collections import defaultdict
from contextlib import nullcontext
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageDraw

from kokusho_etl.storage import digest


def render(triage, ranking, output, limit):
    triage_data = triage.read_bytes()
    ranking_data = ranking.read_bytes()
    summary = json.loads(ranking.with_name('summary.json').read_bytes())
    if (digest(triage_data) != summary['triage_sha256']
            or digest(ranking_data) != summary['results_sha256']):
        raise ValueError('Ranked marks do not match the recorded triage and ranking')
    frames = {row['page']: row for row in map(json.loads, triage_data.splitlines())}
    selected = list(map(json.loads, ranking_data.splitlines()[:limit]))
    if not selected:
        raise ValueError('No ranked marks selected')
    by_page = defaultdict(list)
    for slot, mark in enumerate(selected, 1):
        by_page[mark['page']].append((slot, mark))
    tiles = {}
    for page, marks in by_page.items():
        tiles.update(render_page(frames[page], marks))
    ordered = [tiles[slot] for slot in range(1, len(selected) + 1)]
    output.mkdir()
    for offset in range(0, len(ordered), 3):
        write_sheet(output / f'sheet-{offset // 3 + 1}.jpg', ordered[offset:offset + 3])
    cards = [card for card, _ in ordered]
    (output / 'packet.json').write_text(
        json.dumps(cards, ensure_ascii=False, separators=(',', ':')) + '\n')
    return len(cards), len(by_page)


def render_page(frame, marks):
    path = Path(frame['image'])
    raw = path.read_bytes()
    if digest(raw) != frame['image_sha256']:
        raise ValueError(f'Original scan changed: {path}')
    points = {(m['point']['x'], m['point']['y']) for m in frame['points']
              if m['status'] == '付近にOCR見出し枠なし'}
    tiles = {}
    with Image.open(BytesIO(raw)) as original, (
        nullcontext(original) if original.mode == 'RGB' else original.convert('RGB')
    ) as scan:
        for slot, mark in marks:
            x, y = mark['xy']
            if mark['image_sha256'] != frame['image_sha256'] or (x, y) not in points:
                raise ValueError(f'Ranked mark changed: page {frame["page"]}, ({x}, {y})')
            bounds = (max(0, x - 331), max(0, y - 222),
                      min(scan.width, x + 392), min(scan.height, y + 900))
            with scan.crop(bounds) as crop:
                pic = crop.resize((round(crop.width * .68), round(crop.height * .68)),
                                  Image.Resampling.LANCZOS)
                card = dict(slot=slot, page=frame['page'], point=[x, y], bounds=bounds,
                            canvas=frame['canvas'], image_sha256=frame['image_sha256'],
                            ocr_sha256=frame['ocr_sha256'], crop_rgb_sha256=digest(crop.tobytes()),
                            sheet_size=list(pic.size), rank=mark['score'])
            tiles[slot] = card, pic
    return tiles


def mark_target(draw, x, y, half_width=21, half_height=16):
    """Bracket a red mark on the sheet without covering its center."""
    for horizontal in (-1, 1):
        corner_x = x + horizontal * half_width
        for vertical in (-1, 1):
            corner_y = y + vertical * half_height
            draw.line(((corner_x - horizontal * 7, corner_y), (corner_x, corner_y),
                       (corner_x, corner_y - vertical * 7)), fill='#114db5', width=2)


def write_sheet(path, tiles):
    with Image.new('RGB', (sum(pic.width + 22 for _, pic in tiles),
                          max(pic.height for _, pic in tiles) + 36), 'white') as sheet:
        draw = ImageDraw.Draw(sheet)
        offset = 0
        for card, pic in tiles:
            l, t, r, b = card['bounds']
            x, y = card['point']
            dx = offset + 12 + round((x - l) * pic.width / (r - l))
            dy = 30 + round((y - t) * pic.height / (b - t))
            draw.text((offset + 2, 2), f'{card["slot"]} / p{card["page"]} / {l},{t}', fill='black')
            draw.polygon([(dx - 5, 18), (dx + 5, 18), (dx, 28)], fill='#114db5')
            draw.polygon([(offset + 1, dy - 5), (offset + 10, dy), (offset + 1, dy + 5)],
                         fill='#114db5')
            sheet.paste(pic, (offset + 12, 30))
            mark_target(draw, dx, dy)
            offset += pic.width + 22
        sheet.save(path, quality=93)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('triage', type=Path)
    parser.add_argument('ranking', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--limit', type=int, default=24)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error('--limit must be positive')
    cards, scans = render(args.triage, args.ranking, args.output, args.limit)
    print(f'{cards} marks from {scans} scans')


if __name__ == '__main__':
    main()
