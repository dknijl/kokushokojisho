"""Compare JSONL and SQLite selection for the same original-image manifest."""
import argparse
import json
import os
import select
import subprocess
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from kokusho_etl.storage import digest
from scripts.render_editorial_packets import index_packets, review_packets


def benchmark_worker(command, env, output, evidence, watch):
    """Measure client round trips. Check bytes outside the timed interval."""
    args = command + ['--serve']
    if watch:
        args.append('--watch-local')
    samples = {name: [] for name in ('cold', 'rewrite', 'repair', 'unchanged')}
    name = next(iter(evidence[1]))
    for _ in range(7):
        start = perf_counter()
        with subprocess.Popen(args, env=env, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as worker:
            def request(payload):
                worker.stdin.write(json.dumps(payload) + '\n')
                worker.stdin.flush()
                response = json.loads(worker.stdout.readline())
                if 'error' in response:
                    raise ValueError(response['error'])
                return response

            try:
                result = request({})
                samples['cold'].append(perf_counter() - start)
                for mode in ('rewrite', 'repair', 'unchanged'):
                    if mode == 'repair':
                        (output / name).unlink()
                    if mode == 'unchanged':
                        # Establish the watch only after verifying all bytes.
                        request({'reuse_proof_sha256': result['proof_sha256']})
                    start = perf_counter()
                    result = request({} if mode == 'rewrite' else
                                     {'reuse_proof_sha256': result['proof_sha256']})
                    samples[mode].append(perf_counter() - start)
                    if mode == 'unchanged' and result.get('verification') != ('local_watch' if watch else 'sha256'):
                        raise ValueError('Requested verification mode unavailable')
                    raw = (output / 'proof.json').read_bytes()
                    if (digest(raw) != result['proof_sha256'] or json.loads(raw)['cards'] != evidence[0]
                            or result['sheet_sha256'] != evidence[1]
                            or any(digest((output / file).read_bytes()) != sha
                                   for file, sha in evidence[1].items())):
                        raise ValueError('Resident output differs from standalone rendering')
            finally:
                worker.stdin.close()
    return {mode + '_seconds': median(values) for mode, values in samples.items()}


def benchmark_render(index, images, limit, resident=False):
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
    report = {mode + '_seconds': median(samples) for mode, samples in timings.items()}
    if resident:
        report['resident'] = benchmark_worker(command, env, output, expected, False)
        if hasattr(select, 'kqueue') and len(expected[1]) + len(json.loads(images.read_bytes())['images']) + 1 <= 128:
            report['resident_watch'] = benchmark_worker(command, env, output, expected, True)
    return report


def benchmark_uncached(packets, index, images, limit):
    """Time startup and full disk verification without the resident caches."""
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(root), str(root / 'etl')]))
    trials = {'jsonl': (packets, [], []), 'sqlite': (index, [], [])}
    expected = None
    for i in range(7):
        for name in (trials if i % 2 == 0 else reversed(trials)):
            source, cold, checks = trials[name]
            with TemporaryDirectory(dir=index.parent) as tmp:
                output = Path(tmp)
                command = [sys.executable, '-m', 'scripts.render_editorial_packets',
                           source, images, '--output', output, '--per-scan', str(limit),
                           '--serve', '--no-cache']
                start = perf_counter()
                with subprocess.Popen(command, env=env, stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, text=True) as worker:
                    try:
                        worker.stdin.write('{}\n')
                        worker.stdin.flush()
                        result = json.loads(worker.stdout.readline())
                        cold.append(perf_counter() - start)
                        if 'error' in result:
                            raise ValueError(result['error'])
                        pin = result['proof_sha256']
                        start = perf_counter()
                        worker.stdin.write(json.dumps({'reuse_proof_sha256': pin}) + '\n')
                        worker.stdin.flush()
                        result = json.loads(worker.stdout.readline())
                        checks.append(perf_counter() - start)
                    finally:
                        worker.stdin.close()
                raw = (output / 'proof.json').read_bytes()
                if (worker.returncode or result.get('verification') != 'sha256'
                        or digest(raw) != pin or result['proof_sha256'] != pin):
                    raise ValueError('Full validation failed')
                proof = json.loads(raw)
                evidence = proof['cards'], proof['sheet_sha256']
                if expected is None:
                    expected = evidence
                if evidence != expected or any(digest((output / file).read_bytes()) != sha
                                               for file, sha in evidence[1].items()):
                    raise ValueError('Uncached output differs')
    return {name: dict(cold_seconds=median(cold), verify_seconds=median(checks))
            for name, (_, cold, checks) in trials.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('packets', type=Path)
    parser.add_argument('images', type=Path)
    parser.add_argument('--per-scan', type=int, default=12)
    parser.add_argument('--render', action='store_true', help='Also time PNG generation and verified reuse')
    parser.add_argument('--resident', action='store_true', help='Include standalone and resident rendering')
    parser.add_argument('--no-cache', action='store_true', help='Time empty output and full disk verification')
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
        if args.no_cache:
            report['uncached'] = benchmark_uncached(args.packets, index, args.images, args.per_scan)
        if args.render or args.resident:
            report.update(benchmark_render(index, args.images, args.per_scan, args.resident))
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
