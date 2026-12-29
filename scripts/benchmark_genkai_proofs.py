"""Compare equivalent review operations on the same frozen input, excluding DB time."""
import argparse
from collections import defaultdict
from contextlib import nullcontext, redirect_stdout
from io import StringIO
from tempfile import TemporaryDirectory
from unittest.mock import patch
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from scripts import genkai_proof_batches as proof


def compare(name, before, after, repeat):
    times = [[], []]
    for i in range(repeat):
        values = [None, None]
        for j in (i % 2, 1 - i % 2):
            start = perf_counter()
            values[j] = (before, after)[j]()
            times[j].append(perf_counter() - start)
        if values[0] != values[1]:
            raise ValueError(f'Output mismatch in {name}')
    a, b = map(median, times)
    print(json.dumps(dict(stage=name, before_ms=round(a*1000, 2), after_ms=round(b*1000, 2),
                          speedup=round(a/b, 2))), flush=True)


def linear_edges(tasks, old):
    by_page = defaultdict(list)
    for task in tasks:
        for page, a, b in proof.simple_ranges(task):
            by_page[page].append((task['key'], a, b))
    for page, a, b, previous, head, owner in proof.ranges(old):
        for key, start, end in by_page[page]:
            if key != owner and a < end and start < b:
                yield key, previous, head, owner, page, a, b


class LinearBoxes:
    def __init__(self, page):
        self.lines = page['line_regions']

    def get(self, span):
        matches = [(i, line[2:]) for i, line in enumerate(self.lines) if (line[0], line[1]) == span]
        return matches[0] if len(matches) == 1 else None


def complete_plan(args, reference):
    """Uncached baseline uses the same evidence checks and file writers."""
    with TemporaryDirectory() as tmp:
        out = Path(tmp) / 'queue'
        options = argparse.Namespace(snapshot=args.snapshot, profile=args.profile, output=out,
                                     receipts=Path('.runtime/genkai-resume-20261219'),
                                     scans=Path('data/processed/genkai-992954'), workers=4)

        def serial(scans, numbers, workers):
            return {n: sha256((scans / f'{n}.jpg').read_bytes()).hexdigest() for n in numbers}

        overrides = dict(overlaps=linear_edges, box_index=LinearBoxes,
                         cache=lambda f: f, image_hashes=serial) if reference else {}
        with patch.multiple(proof, **overrides) if reference else nullcontext():
            with redirect_stdout(StringIO()):
                proof.plan(options)
        return {file.name: sha256(file.read_bytes()).hexdigest()
                for file in out.iterdir() if file.name != 'summary.json'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('profile', type=Path)
    parser.add_argument('--repeat', type=int, default=3)
    parser.add_argument('--full', action='store_true', help='Compare complete preflight files and wall time')
    args = parser.parse_args()
    if args.full:
        compare('preflight', lambda: complete_plan(args, True), lambda: complete_plan(args, False), args.repeat)
        return
    live, old = proof.snapshot(args.snapshot)
    rows = proof.profiles(args.profile, live)
    numbers = {r[0] for r in live.values()} | {s['page'] for r in live.values() for s in r[-1]}
    pages = {p['page']: p for p in proof.source_pages(proof.load_profile('genkai'), sorted(numbers))}
    tasks = proof.tasks_for(live, rows, pages)
    edges = list(linear_edges(tasks, old))
    unique = list(proof.overlaps(tasks, old))

    def routes(edges):
        return list(proof.legacy_routes({0: tasks}, edges))

    def receipts(reuse):
        def read(name):
            return proof.receipt(Path('.runtime/genkai-resume-20261219') / name)
        lookup = cache(read) if reuse else read
        return [proof.verified(row, live[k], lookup) for k, row in rows.items()]

    def geometry(index):
        lookup = cache(lambda n: index(pages[n]))
        return [proof.bind(row, pages[row['page']], lookup(row['page'])) for row in rows.values()]

    scans = Path('data/processed/genkai-992954')
    requested = [row['page'] for row in rows.values()]

    def hashes(sequence):
        return {n: sha256((scans / f'{n}.jpg').read_bytes()).hexdigest() for n in sequence}

    def check(name, before, after):
        compare(name, before, after, args.repeat)

    check('page_filter', lambda: sum(1 for r in proof.ranges(old) if r[0] in numbers),
          lambda: sum(1 for r in proof.ranges(old, numbers)))
    check('range_join', lambda: {e[:2] for e in linear_edges(tasks, old)},
          lambda: {e[:2] for e in proof.overlaps(tasks, old)})
    check('group_edges', lambda: routes(edges), lambda: routes(unique))
    check('receipt_reuse', lambda: receipts(False), lambda: receipts(True))
    check('box_index', lambda: geometry(LinearBoxes), lambda: geometry(proof.box_index))
    check('image_reuse', lambda: hashes(requested), lambda: hashes(sorted(set(requested))))
    check('image_workers', lambda: hashes(sorted(set(requested))), lambda: proof.image_hashes(scans, requested, 4))


if __name__ == '__main__':
    main()
