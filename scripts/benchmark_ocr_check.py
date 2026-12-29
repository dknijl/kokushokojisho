"""Time Genkai review round trips or audit line priorities against saved AI readings."""

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter

from rapidfuzz.distance import Levenshtein
from genkai_review_tiers import load_review
from ndlocr_review import letters, reference_groups, samples
from ocr_check import LABELS, levels


def audit(numbers):
    counts = Counter()
    priorities = defaultdict(Counter)
    for n in numbers:
        review = load_review(n, metal=True, combined=True)
        page = review.ordered
        layout = page['printed_layout']
        groups = reference_groups(dict(page=n, source_id='992954', **layout), 'genkai')
        if not groups:
            raise ValueError(f'Missing references for {n}')
        rows = [dict(row, level=level) for row, level in
                zip(layout['mapping'], levels(review.checks.records), strict=True)]
        for reference, selected in samples(rows, groups, counts):
            original = ''.join(page['raw_text'][row['start']:row['end']] for row in selected)
            edits = Levenshtein.distance(reference, letters(original))
            highest = max(row['level'] for row in selected)
            priorities[LABELS[highest]].update(entries=1, mismatches=int(edits > 0))
            starts = [row['start'] for row in selected]
            if any(start not in review.independent for start in starts):
                counts['missing'] += 1
                continue
            counts.update(scored=1, characters=len(reference), provider=edits)
            for key, readings in [('metal', review.independent), ('combined', review.readings)]:
                text = ''.join(readings[start] for start in starts)
                counts[key] += Levenshtein.distance(reference, letters(text))
    return dict(comparisons=counts, by_highest_priority=priorities)


def query(process, command, expected):
    start = perf_counter()
    process.stdin.write(command + b'\n')
    process.stdin.flush()
    for line in expected:
        if process.stdout.readline() != line:
            raise ValueError(f'Session output differs for {command!r}')
    return 1000 * (perf_counter() - start)


def benchmark(n, baseline, repeats, reverse):
    args = [str(n), '--preview', '--metal', '--combined']
    current = Path(__file__).with_name('genkai_review_tiers.py')
    env = dict(os.environ, PYTHONPATH=str(current.parent.resolve()))
    jobs = [('baseline', baseline, []), ('sheet', current, [])]
    outputs, ms = {}, {}
    if reverse:
        jobs.reverse()
    for name, path, flags in [*jobs, ('check', current, ['--check'])]:
        start = perf_counter()
        output = subprocess.check_output([sys.executable, path, *args, *flags], env=env)
        ms[name] = 1000 * (perf_counter() - start)
        outputs[name] = output.splitlines(keepends=True)
    if outputs['baseline'] != outputs['sheet']:
        raise ValueError(f'Review changed on {n}')
    start = perf_counter()
    with subprocess.Popen([sys.executable, current, *args, '--session'], env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        query(proc, b'all', outputs['sheet'])
        ms['first_sheet'] = 1000 * (perf_counter() - start)
        ms['first_check'] = query(proc, b'check', outputs['check'])
        times = defaultdict(list)
        for _ in range(repeats):
            times['repeat_sheet'].append(query(proc, b'all', outputs['sheet']))
            times['repeat_check'].append(query(proc, b'check', outputs['check']))
        proc.stdin.write(b'quit\n')
        proc.stdin.flush()
        if proc.wait(timeout=5):
            raise RuntimeError('Session failed')
    ms.update({name: median(values) for name, values in times.items()})
    return ms


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--audit', action='store_true', help='use registered spreads with references')
    mode.add_argument('--baseline', type=Path, help='previous genkai_review_tiers.py to execute')
    parser.add_argument('--repeats', type=int, default=50)
    parser.add_argument('pages', nargs='+', type=int)
    args = parser.parse_args()
    if args.repeats < 1 or len(set(args.pages)) != len(args.pages):
        parser.error('Use positive repeats and distinct page numbers')
    if args.audit:
        result = audit(args.pages)
    else:
        results = {n: benchmark(n, args.baseline, args.repeats, i % 2) for i, n in enumerate(args.pages)}
        medians = {key: median(r[key] for r in results.values()) for key in results[args.pages[0]]}
        result = dict(repeats=args.repeats, median_ms=medians, pages_ms=results)
    print(json.dumps(result, indent=2))
