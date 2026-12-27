"""Compare JSONL and SQLite selection for the same original-image manifest."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from scripts.render_editorial_packets import index_packets, review_packets


def benchmark_render(index, images, limit):
    """Time complete CLI invocations, including interpreter startup and disk I/O."""
    output = index.parent / 'cards'
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(root), str(root / 'etl')]))
    command = [sys.executable, '-m', 'scripts.render_editorial_packets',
               index, images, '--output', output, '--per-scan', str(limit)]
    timings = {'render': [], 'reuse': []}
    expected = None
    pin = None
    for i in range(7):
        for mode in (timings if i % 2 == 0 else reversed(timings)):
            args = command if mode == 'render' else command + ['--reuse-proof-sha256', pin]
            start = perf_counter()
            result = subprocess.check_output(args, env=env)
            timings[mode].append(perf_counter() - start)
            summary = json.loads(result)
            pin = summary['proof_sha256']
            proof = json.loads((output / 'proof.json').read_bytes())
            evidence = proof['cards'], proof['sheet_sha256']
            if expected is None:
                expected = evidence
            if evidence != expected:
                raise ValueError('Different cards or PNG checksums')
            if mode == 'reuse' and summary['reused_sheets'] != len(evidence[1]):
                raise ValueError('Expected full reuse of verified sheets')
    return {mode + '_seconds': median(samples) for mode, samples in timings.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('packets', type=Path)
    parser.add_argument('images', type=Path)
    parser.add_argument('--per-scan', type=int, default=12)
    parser.add_argument('--render', action='store_true', help='Also time PNG generation and verified reuse')
    args = parser.parse_args()
    if args.per_scan < 1 or args.packets.suffix == '.sqlite':
        parser.error('Expected JSONL input and a positive per-scan limit')
    keys = {(r['source_id'], r['page']) for r in json.loads(args.images.read_bytes())['images']}
    with TemporaryDirectory() as tmp:
        index = Path(tmp) / 'packets.sqlite'
        start = perf_counter()
        index_packets(args.packets, index)
        build = perf_counter() - start
        timings = {args.packets: [], index: []}
        expected = None
        for i in range(9):
            for path in (timings if i % 2 == 0 else reversed(timings)):
                start = perf_counter()
                result = list(review_packets(path, keys, args.per_scan))
                timings[path].append(perf_counter() - start)
                if expected is None:
                    expected = result
                if result != expected:
                    raise ValueError('Different scan order, evidence or tasks')
        count = sum(len(tasks) for *_, tasks in expected)
        if not count:
            raise ValueError('No eligible tasks')
        full, indexed = map(median, timings.values())
        report = dict(scans=len(expected), crops=count, index_bytes=index.stat().st_size,
                      build_seconds=build, jsonl_seconds=full, sqlite_seconds=indexed,
                      selection_speedup=full / indexed)
        if args.render:
            report.update(benchmark_render(index, args.images, args.per_scan))
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
