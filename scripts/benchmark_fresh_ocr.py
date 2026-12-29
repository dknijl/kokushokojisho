"""Time fresh image recognition and score it against disjoint Genkai references."""

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from rapidfuzz.distance import Levenshtein

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.printed_layout import CONFIG, prepare
from kokusho_etl.storage import load_json
from ndlocr_fusion import METAL_BIAS
from ndlocr import lite_engine, metal_engine, recognize, scan_inputs
from ndlocr_review import reference_groups, samples, letters

TEST = [n for n in range(354, 501) if n != 404]


def benchmark(engine, numbers, repeats, pipeline=False, compare_lispect=False):
    if compare_lispect and (engine != 'metal' or pipeline):
        raise ValueError('Compare standalone Genkai Metal v3 recognition only')
    if engine in ('metal', 'metal-v2'):
        training = set(load_json(METAL_BIAS)['training_pages'])
        if engine == 'metal':
            spec = load_json(METAL_BIAS.with_name('genkai-metal-v3.json'))
            training.update(spec['training_pages'], spec['development_pages'])
        if training.intersection(numbers):
            raise ValueError('Training and test scans overlap')
    start = perf_counter()
    if compare_lispect:
        predict, settings = metal_engine('genkai', lispect=True)
    else:
        predict, settings = (
            metal_engine('genkai', domain=engine == 'metal') if engine != 'lite' else lite_engine()
        )
    setup = perf_counter() - start
    if compare_lispect:
        baseline, original = metal_engine('genkai', lispect=False)
        if original != settings:
            raise ValueError('Models or calibration differ between schedules')
        baseline_times = []
    profile = load_profile('genkai')
    folder = Path('data/processed') / load_json(CONFIG)['992954']['folder']
    _, pages = prepare(profile, source_pages(profile, numbers))
    if [p['page'] for p in pages] != sorted(numbers):
        raise ValueError('Missing or duplicate page')
    metrics = Counter()
    timings = []
    scored = []
    for iteration in range(repeats):
        # Include all waits for decoding and GPU completion. Keep scoring out
        # of the pipeline so it cannot hide JPEG work between timed calls.
        start = perf_counter()
        for index, (page, image) in enumerate(scan_inputs(pages, folder, pipeline)):
            path = folder / f'{page["page"]}.jpg'
            if compare_lispect:
                # Both passes decode the JPEG independently. Alternate which runs first.
                pair = [(predict, timings), (baseline, baseline_times)]
                if (iteration + index) % 2:
                    pair.reverse()
                results = []
                for run, seconds in pair:
                    begin = perf_counter()
                    rows = recognize(run, path, page, lite=True, metal=settings)
                    seconds.append(perf_counter() - begin)
                    results.append(rows)
                if results[0] != results[1]:
                    raise ValueError(f'Lispect changed recognition on {path}')
                if not iteration:
                    scored.append((page, rows))
                continue
            rows = recognize(
                predict,
                path,
                page,
                lite=True,
                image=image,
                metal=settings if engine != 'lite' else None,
            )
            end = perf_counter()
            timings.append(end - start)
            if not iteration:
                scored.append((page, rows))
            start = end
    for page, rows in scored:
        n = page['page']
        groups = reference_groups(dict(page=n, source_id='992954', **page['printed_layout']), 'genkai')
        if not groups:
            raise ValueError(f'Missing reference on spread {n}')
        metrics.update(lines=len(rows), pages=1)
        if engine == 'metal':
            metrics['changed_lines'] += sum(row['unadapted'] != row['ndlocr'] for row in rows)
            metrics['blanked_lines'] += sum(
                bool(letters(row['unadapted'])) and not letters(row['ndlocr']) for row in rows
            )
        for reference, selected in samples(rows, groups, metrics):
            hypothesis = letters(''.join(r['ndlocr'] for r in selected))
            if engine == 'metal':
                unadapted = letters(''.join(r['unadapted'] for r in selected))
                before = Levenshtein.distance(reference, unadapted)
                after = Levenshtein.distance(reference, hypothesis)
                metrics.update(
                    unadapted_errors=before,
                    better=int(after < before),
                    worse=int(after > before),
                    equal=int(after == before),
                )
            metrics.update(
                characters=len(reference),
                entries=1,
                errors=Levenshtein.distance(reference, hypothesis),
            )
    result = dict(
        engine=engine,
        pipeline=pipeline,
        settings=settings,
        setup_seconds=setup,
        first_seconds=timings[0],
        mean_seconds=sum(timings) / len(timings),
        median_seconds=median(timings),
        repeats=repeats,
        numbers=sorted(numbers),
        metrics=metrics,
        cer=metrics['errors'] / metrics['characters'],
        seconds=timings,
    )
    if compare_lispect:
        result.update(baseline_seconds=baseline_times, baseline_median_seconds=median(baseline_times),
                      median_speedup=median(baseline_times) / median(timings),
                      total_speedup=sum(baseline_times) / sum(timings),
                      identical_rows=metrics['lines'] * repeats)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('engine', choices=['lite', 'metal-v2', 'metal'])
    parser.add_argument('pages', nargs='*', type=int, help='default: all 146 evaluation spreads')
    parser.add_argument('--repeats', type=int, default=1)
    parser.add_argument('--compare-lispect', action='store_true',
                        help='time both encoder schedules and require exact fresh row parity')
    parser.add_argument(
        '--pipeline', action='store_true', help='Overlap JPEG decode with Metal inference'
    )
    args = parser.parse_args()
    if args.compare_lispect and (args.engine != 'metal' or args.pipeline):
        parser.error('--compare-lispect requires metal without --pipeline')
    if args.pipeline and args.engine == 'lite':
        parser.error('--pipeline requires Metal')
    if args.repeats < 1 or set(args.pages) - set(TEST):
        parser.error('Use positive repeats and held-out spreads 354–500 except 404')
    print(json.dumps(benchmark(args.engine, args.pages or TEST, args.repeats, args.pipeline,
                               args.compare_lispect), indent=2))
