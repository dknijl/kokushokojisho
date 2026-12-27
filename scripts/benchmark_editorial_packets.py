"""Compare JSONL and SQLite selection for the same original-image manifest."""
import argparse
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from scripts.render_editorial_packets import index_packets, review_packets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('packets', type=Path)
    parser.add_argument('images', type=Path)
    parser.add_argument('--per-scan', type=int, default=12)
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
        print(json.dumps(dict(scans=len(expected), crops=count, index_bytes=index.stat().st_size,
                              build_seconds=build, jsonl_seconds=full, sqlite_seconds=indexed,
                              selection_speedup=full / indexed), indent=2))


if __name__ == '__main__':
    main()
