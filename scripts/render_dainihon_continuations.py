"""Show the cited original spans outside a Dainihon review packet's main window."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from time import perf_counter

from PIL import Image, ImageDraw

from kokusho_etl.storage import digest
from scripts.index_dainihon_anchors import SOURCES
from scripts.prepare_editorial_registration import source_pages


def contains(outer, inner):
    left, top, right, bottom = outer
    x, y, width, height = inner
    return left <= x < x + width <= right and top <= y < y + height <= bottom


def windows(references, width, height):
    """Merge nearby rectangles on the same scan without spanning distant leaves."""
    groups = []
    for row in sorted(references, key=lambda r: (r['bbox'][1], -r['bbox'][0], r['start'])):
        x, y, w, h = row['bbox']
        rectangle = [x, y, x + w, y + h]
        for group in groups:
            joined = [min(a, b) for a, b in zip(group['bounds'][:2], rectangle[:2], strict=True)]
            joined += [max(a, b) for a, b in zip(group['bounds'][2:], rectangle[2:], strict=True)]
            if joined[2] - joined[0] <= 480 and joined[3] - joined[1] <= 1350:
                group['bounds'] = joined
                group['references'].append(row)
                break
        else:
            groups.append(dict(bounds=rectangle, references=[row]))
    for group in groups:
        l, t, r, b = group['bounds']
        group['bounds'] = [max(0, int(l) - 86), max(0, int(t) - 45),
                           min(width, int(r) + 86), min(height, int(b) + 60)]
    return groups


def cached_asset(directory, source, page):
    image = directory / source / f"{page}.jpg"
    receipt = image.with_suffix(".iiif.json")
    if not image.is_file() or not receipt.is_file():
        return None
    metadata = json.loads(receipt.read_bytes())
    return dict(path=str(image), sha256=metadata["sha256"], canvas=metadata["canvas"])


def render(selection, packet, manifest, output, cached_originals=None):
    start = perf_counter()
    selection_data, packet_data, manifest_data = (path.read_bytes() for path in (selection, packet, manifest))
    selected = {r['id']: r for r in json.loads(selection_data)}
    cards = json.loads(packet_data)
    assets = {(r['source_id'], r['page']): r for r in json.loads(manifest_data)['images']}
    recovered = {}
    targets = defaultdict(dict)
    missing = []
    for card in cards:
        row = selected[card['key']]
        source = row['source_id']
        if source not in SOURCES or (source, row['page']) != (card['source_id'], card['page']):
            raise ValueError(f'Candidate and review window disagree: {card["key"]}')
        refs = {}
        for field in ('entry_citations', 'citations'):
            for cite in row.get(field) or []:
                if not cite.get('bbox') or not cite.get('quote'):
                    continue
                page = cite['page']
                if page == card['page'] and contains(card['bounds'], cite['bbox']):
                    continue
                identity = (cite['start'], cite['end'], tuple(cite['bbox']), cite['quote'])
                refs.setdefault(page, {})[identity] = cite
        for page, spans in refs.items():
            if cached_originals is not None and (source, page) not in assets:
                asset = cached_asset(cached_originals, source, page)
                if asset:
                    assets[source, page] = recovered[source, page] = asset
            if (source, page) in assets:
                targets[source, page][card['slot']] = list(spans.values())
            else:
                missing.append(dict(slot=card['slot'], key=card['key'], source_id=source, page=page,
                                    reason='original_image_missing', references=list(spans.values())))

    output.mkdir()
    records = []
    for source in sorted({source for source, _ in targets}):
        pages = sorted(page for sid, page in targets if sid == source)
        profile = dict(dictionary='coordinate', source_id=source, volume='', examples=[])
        for page in source_pages(profile, pages):
            number = page['page']
            asset = assets[source, number]
            path = Path(asset['path'])
            sidecar = json.loads(path.with_suffix('.iiif.json').read_bytes())
            if (digest(path.read_bytes()) != asset['sha256']
                    or sidecar['canvas'] != asset['canvas'] or page['iiif_canvas_id'] != asset['canvas']
                    or sidecar['ocr_sha256'] != page['input_sha256']):
                raise ValueError(f'Original scan proof changed: {source}/{number}')
            raw = page['raw_text']
            with Image.open(path) as opened:
                scan = opened.convert('RGB')
            for slot, cites in sorted(targets[source, number].items()):
                aligned = []
                for c in cites:
                    a, b = c['start'], c['end']
                    if not 0 <= a < b <= len(raw) or raw[a:b] != c['quote'] or not contains([0, 0, *scan.size], c['bbox']):
                        missing.append(dict(slot=slot, source_id=source, page=number,
                                            reason='original_range_changed', references=[c]))
                    else:
                        aligned.append(c)
                for index, group in enumerate(windows(aligned, *scan.size), 1):
                    region = scan.crop(group['bounds'])
                    name = f'slot-{slot}-{source}-{number}-{index}.jpg'
                    preview = Image.new('RGB', (region.width, region.height + 22), 'white')
                    preview.paste(region, (0, 22))
                    ImageDraw.Draw(preview).text((6, 4), f'{slot} / {number}', fill='black')
                    preview.save(output / name, quality=94)
                    records.append(dict(group, slot=slot, source_id=source, page=number, file=name,
                                        canvas=asset['canvas'], image_sha256=asset['sha256'],
                                        raw_ocr_sha256=page['input_sha256'], rgb_sha256=digest(region.tobytes())))
    result = dict(cards=records, holds=missing, packet_sha256=digest(packet_data),
                  selection_sha256=digest(selection_data), image_manifest_sha256=digest(manifest_data),
                  recovered_cache=[dict(source_id=s, page=p, **asset)
                                   for (s, p), asset in sorted(recovered.items())],
                  covered_source_ranges=sum(len(r['references']) for r in records), seconds=perf_counter() - start)
    (output / 'continuations.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('selection', 'packet', 'manifest', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--cached-originals', type=Path, help='Look up missing cited scans in SOURCE/PAGE.jpg')
    report = render(**vars(parser.parse_args()))
    print(f'{len(report["cards"])} windows, {report["covered_source_ranges"]} source ranges, '
          f'{len(report["holds"])} holds, {report["seconds"]:.3f}s')


if __name__ == '__main__':
    main()
