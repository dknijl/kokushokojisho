"""Time freshly verified JPEGs with the same pinned layout inputs for each runtime."""

import argparse
import hashlib
from itertools import permutations
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from xml.etree import ElementTree as ET

import cv2
import numpy as np

from benchmark_fresh_ocr import TEST
from benchmark_native_ocr import native
from ndlocr import metal_engine

ROOT = Path('.runtime/ocr-native')


def verified(path, sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f'Changed file: {path}')
    return data


def fresh_python(spec, numbers, preview, predict, settings):
    pages, times = [], []
    for n in numbers:
        # Mirror the Lispect --time boundary, including both file reads and hashes.
        pin = spec['pages'][('preview-' if preview else '') + str(n)]
        start = perf_counter()
        page = json.loads(verified(ROOT / pin['name'], pin['sha']))
        path = Path(spec['folder']) / f'{n}.jpg'
        data = verified(path, page['image_sha256'])
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
        if image is None:
            raise ValueError(f'Bad scan: {path}')
        tree = ET.ElementTree(ET.Element('PAGE'))
        for row in page['lines']:
            box = dict(zip(('X', 'Y', 'WIDTH', 'HEIGHT'), map(str, row['input_xywh']), strict=True))
            ET.SubElement(tree.getroot(), 'LINE', box)
        output = predict(path, image, tree)
        for row, reading in zip(page['lines'], output, strict=True):
            if settings['version'] == 3:
                reading, row['unadapted'] = reading
            row['ndlocr'] = reading
        times.append(1000 * (perf_counter() - start))
        pages.append(dict(page, **settings))
    return pages, times


def compare(book, numbers, preview, previous):
    if not numbers or len(set(numbers)) != len(numbers):
        raise ValueError('Supply distinct pages')
    spec = json.loads((ROOT / 'bundle.json').read_bytes())[book]
    predict, settings = metal_engine(book, domain=not preview, short_prefix=preview, lispect=True)
    programs = {'lispect': Path('.runtime/lispect-ocr')}
    if previous:
        if previous.samefile(programs['lispect']):
            raise ValueError('Supply a separate pre-change executable')
        programs['previous'] = previous
    times = {name: [] for name in ['python', *programs]}
    orders = list(permutations(times))
    identical = 0
    for block, start in enumerate(range(0, len(numbers), 12)):
        batch = numbers[start:start + 12]
        # Every process gets one untimed full recognition. Check the warm-up too.
        inputs = [batch[0], *batch]
        reference = None
        for name in orders[block % len(orders)]:
            if name == 'python':
                pages, ms = fresh_python(spec, inputs, preview, predict, settings)
            else:
                pages, ms, _ = native(book, inputs, preview, binary=programs[name])
            if [p['page'] for p in pages] != inputs or pages[0] != pages[1]:
                raise ValueError(f'Unexpected order or unstable result in {name}')
            if reference is None:
                reference = pages
            elif pages != reference:
                changed = [n for n, x, y in zip(inputs, reference, pages, strict=True) if x != y]
                raise ValueError(f'Fresh outputs differ on {changed}')
            times[name].extend(ms[1:])
        identical += sum(len(p['lines']) for p in reference[1:])
    return dict(book=book, preview=preview, numbers=numbers, identical_rows=identical,
                median_ms={k: median(t) for k, t in times.items()},
                total_seconds={k: sum(t)/1000 for k, t in times.items()},
                faster_than_previous=sum(a < b for a, b in zip(times['lispect'], times['previous'], strict=True))
                if previous else None, ms=times)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('book', choices=['genkai', 'jirin'])
    parser.add_argument('pages', nargs='*', type=int)
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--previous', type=Path, help='saved pre-change Lispect executable')
    args = parser.parse_args()
    if args.preview and (args.book != 'genkai' or not args.pages):
        parser.error('Specify Genkai preview pages')
    selection = args.pages or (TEST if args.book == 'genkai' else [51, 52])
    print(json.dumps(compare(args.book, selection, args.preview, args.previous), indent=2))
