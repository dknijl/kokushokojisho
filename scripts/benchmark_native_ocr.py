"""Compare fresh native and Python Metal recognition on identical scans."""

import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter

from benchmark_fresh_ocr import TEST
from genkai_read_ahead import prepare_ahead
from ndlocr import CONFIG, load_json, load_profile, metal_engine, prepare, recognize, source_pages

BINARY = Path('.runtime/kojimaru-ocr')


def launches(numbers):
    """Measure CLI startup through exit on pages with existing immutable output."""
    timings = []
    for i, n in enumerate(numbers):
        receipt = Path(f'data/processed/ndlocr/metal-v3/992954/{n}.json')
        expected = load_json(receipt)
        commands = [
            [sys.executable, 'scripts/ndlocr.py', 'genkai', str(n), '--engine', 'metal'],
            [BINARY, 'genkai', str(n), '--json'],
        ]
        ms = [0, 0]
        for index in ((1, 0) if i % 2 else (0, 1)):
            start = perf_counter()
            output = subprocess.check_output(commands[index])
            ms[index] = 1000 * (perf_counter() - start)
            if index and json.loads(output) != expected:
                raise ValueError(f'Native output differs from the immutable receipt for {n}')
        timings.append([n, *ms])
    old = median(t[1] for t in timings)
    new = median(t[2] for t in timings)
    return dict(page_python_native_ms=timings, python_median_ms=old, native_median_ms=new,
                speedup=old / new)


def native(book, numbers, preview, *, binary=None):
    start = perf_counter()
    cmd = [binary or BINARY, book, *map(str, numbers), '--time', '--json']
    if preview:
        cmd.append('--preview')
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    elapsed = perf_counter() - start
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode())
    times = []
    for line in proc.stderr.decode().splitlines():
        if line.endswith(' ms'):
            n, count, ms, _ = line.split()
            times.append((int(n), int(count), float(ms)))
    pages = [json.loads(line) for line in proc.stdout.splitlines()]
    if [(p['page'], len(p['lines'])) for p in pages] != [(n, c) for n, c, _ in times]:
        raise ValueError('Incomplete native timing output')
    return pages, [t for _, _, t in times], elapsed


def benchmark(book, numbers, preview):
    profile = load_profile(book)
    pid = profile['source_id']
    folder = Path('data/processed') / load_json(CONFIG)[pid]['folder']
    raw = source_pages(profile, numbers)
    pages = ([prepare_ahead(p, folder) for p in raw] if preview else prepare(profile, raw)[1])
    if [p['page'] for p in pages] != numbers:
        raise ValueError('Missing, unordered or duplicate pages')
    predict, settings = metal_engine(book, domain=not preview, short_prefix=preview, lispect=True)
    native_ms, python_ms, native_wall = [], [], []
    lines = 0
    # Alternate order by block. The native process starts with cold model objects
    # on each invocation. Python keeps its models loaded throughout.
    for start in range(0, len(numbers), 12):
        ns = numbers[start:start + 12]
        first = (start // 12) % 2 == 0
        if first:
            actual, times, elapsed = native(book, ns, preview)
        expected = []
        for page in pages[start:start + len(ns)]:
            n = page['page']
            before = perf_counter()
            rows = recognize(predict, folder / f'{n}.jpg', page, lite=True, metal=settings)
            python_ms.append((perf_counter() - before) * 1000)
            layout = page['printed_layout']
            result = dict(settings, source_id=pid, page=n, url=page['source_url'],
                          image_sha256=layout['image_sha256'], ocr_sha256=layout['ocr_sha256'],
                          ordered_sha256=page['input_sha256'], lines=rows)
            if preview:
                result['geometry'] = 'estimated'
            expected.append(result)
            lines += len(rows)
        if not first:
            actual, times, elapsed = native(book, ns, preview)
        for ref, got in zip(expected, actual, strict=True):
            if got != ref:
                changed = [i for i, (a, b) in enumerate(zip(ref['lines'], got['lines'])) if a != b]
                raise ValueError(f"Changed page {ref['page']}, mismatched rows {changed[:10]}")
        native_ms.extend(times)
        native_wall.append(elapsed)
    return dict(book=book, preview=preview, pages=numbers, identical_rows=lines,
                native_median_ms=median(native_ms), python_median_ms=median(python_ms),
                median_speedup=median(python_ms) / median(native_ms),
                total_speedup=sum(python_ms) / sum(native_ms),
                native_ms=native_ms, python_ms=python_ms, native_process_seconds=native_wall)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('book', choices=['genkai', 'jirin'])
    parser.add_argument('pages', type=int, nargs='*')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--lispect', action='store_true', help='compare the Lispect-only reader')
    parser.add_argument('--launch', action='store_true', help='time fresh Genkai processes including startup')
    args = parser.parse_args()
    if args.lispect:
        BINARY = Path('.runtime/lispect-ocr')
    if args.preview and (args.book != 'genkai' or not args.pages):
        parser.error('Specify Genkai preview pages')
    if args.launch:
        if args.preview or args.book != 'genkai':
            parser.error('Launch comparison requires inspected Genkai pages')
        result = launches(args.pages or [354, 401, 421, 499] * 2)
    else:
        numbers = args.pages or (TEST if args.book == 'genkai' else [51, 52])
        result = benchmark(args.book, numbers, args.preview)
    result['binary'] = BINARY.name
    print(json.dumps(result, indent=2))
