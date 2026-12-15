"""Rebuild Genkai confusion rules or measure CER on disjoint later spreads."""

import argparse
from collections import Counter
import json
import sys
from pathlib import Path

from rapidfuzz.distance import Levenshtein

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.printed_layout import CONFIG, prepare
from kokusho_etl.storage import load_json
from benchmark_fresh_ocr import TEST, benchmark
from ndlocr import OUTPUT, lite_engine, metal_engine, recognize, recognize_lite, scan_inputs
from ndlocr_fusion import (
    METAL_BIAS,
    METAL_RULES,
    RULES,
    character_bias,
    combine,
    fit,
    fit_context,
    load_rules,
)
from ndlocr_review import propose, reference_groups, samples, score, separate_side_readings

TRAIN = [n for n in range(219, 351) if n != 287]
DEVELOPMENT = {219, 222, 231, 242, 264, 277, 299, 315, 322, 340}


def dataset(numbers, predict, settings):
    profile = load_profile('genkai')
    folder = Path('data/processed') / load_json(CONFIG)['992954']['folder']
    _, pages = prepare(profile, source_pages(profile, numbers))
    metal = settings['recognizer'] == 'PARSeq-MLX'
    scans = scan_inputs(pages, folder, metal)
    for index, (n, (page, image)) in enumerate(zip(numbers, scans, strict=True)):
        if page['page'] != n:
            raise ValueError('Unexpected page order')
        path = folder / f'{n}.jpg'
        if settings['recognizer'] == 'PARSeq-MLX':
            rows = recognize(predict, path, page, lite=True, metal=settings, image=image)
        else:
            rows = recognize_lite(predict, path, page, settings, OUTPUT / f'ahead/992954/{n}.json')
        groups = reference_groups(dict(page=n, source_id='992954', **page['printed_layout']), 'genkai')
        if not groups:
            raise ValueError(f'Missing reference for {n}')
        if settings['recognizer'] == 'PARSeq-MLX' and (index + 1) % 20 == 0:
            import mlx.core as mx

            print(f'{index + 1} scans, MLX peak {mx.get_peak_memory() >> 20} MiB', file=sys.stderr)
        yield rows, groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metal', action='store_true', help='use fresh batched inference on Metal')
    parser.add_argument(
        '--v2',
        action='store_true',
        help='evaluate the earlier Metal decoder and provider-assisted combination',
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        '--fit-bias', action='store_true', help='rebuild Genkai logit adjustments for Metal'
    )
    mode.add_argument(
        '--fit', action='store_true', help='regenerate the checked-in rules instead of scoring'
    )
    args = parser.parse_args()
    if args.fit_bias and not args.metal:
        parser.error('--fit-bias requires --metal')
    if args.metal and not (args.fit or args.fit_bias or args.v2):
        print(json.dumps(benchmark('metal', TEST, 1, pipeline=True), indent=2))
        return
    if args.metal:
        predict, settings = metal_engine('genkai', calibrated=not args.fit_bias, domain=False)
        path = METAL_RULES
    else:
        predict, settings = lite_engine()
        path = RULES
    if args.fit_bias:
        numbers = sorted(set(TRAIN) - DEVELOPMENT)
        examples = (
            example
            for rows, groups in dataset(numbers, predict, settings)
            for example in samples(rows, groups, Counter())
        )
        model = dict(training_pages=numbers, bias=character_bias(examples))
        METAL_BIAS.write_text(json.dumps(model, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        return
    if args.metal and set(load_json(METAL_BIAS)['training_pages']).intersection(TEST):
        raise ValueError('Calibration and test scans overlap')
    if args.fit:
        training = (
            example
            for rows, groups in dataset(TRAIN, predict, settings)
            for example in samples(rows, groups, Counter())
        )
        model = dict(engine=settings, training_pages=TRAIN)
        if args.metal:
            rules = fit_context(training, Levenshtein)
            model['weights'] = rules
        else:
            rules = fit(training, Levenshtein)
            model['provider'] = sorted(k for k, v in rules.items() if v)
            model['lite'] = sorted(k for k, v in rules.items() if not v)
        path.write_text(json.dumps(model, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'Fitted {len(rules)} rules on {len(TRAIN)} spreads')
        return
    if set(load_json(path)['training_pages']).intersection(TEST):
        raise ValueError('Training and test scans overlap')
    rules = load_rules(settings)
    engine = 'metal' if args.metal else 'lite'
    total = Counter()
    for rows, groups in dataset(TEST, predict, settings):
        for row in rows:
            a, b = row['original'], row['ndlocr']
            row['combined'] = combine(a, b, rules, Levenshtein.opcodes, row['input_xywh'])
            row['proposal'] = propose(a, b, Levenshtein.distance)
        if args.metal:
            total['side_readings'] += len(separate_side_readings(rows))
        counts = score(rows, groups, Levenshtein.distance, engine)
        total.update(counts)
        total.update(pages=1, lines=len(rows))
        total[f'combined_wins_over_{engine}'] += counts['combined'] < counts['ndlocr']
    print(json.dumps(total, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
