"""Compare fresh Lite inference to reuse after layout review, including partial misses."""
import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.printed_layout import CONFIG, prepare
from kokusho_etl.storage import load_json
from ndlocr import OUTPUT, lite_engine, preview_rows, recognize, recognize_lite


def benchmark(numbers, repeats):
    profile = load_profile('genkai')
    folder = Path('data/processed') / load_json(CONFIG)['992954']['folder']
    predict, settings = lite_engine()
    for n in numbers:
        path = folder / f'{n}.jpg'
        ahead = OUTPUT / 'ahead/992954' / f'{n}.json'
        cache = load_json(ahead)
        _, (page,) = prepare(profile, source_pages(profile, [n]))
        misses = list(preview_rows(page,settings,cache)).count(None)
        expected = recognize(predict, path, page, lite=True)
        times = {'fresh': [], 'reuse': [], 'prepare_and_fresh': [], 'prepare_and_reuse': []}
        for i in range(repeats):
            for mode in (('fresh','reuse') if i % 2 == 0 else ('reuse','fresh')):
                start = perf_counter()
                _, (page,) = prepare(profile, source_pages(profile, [n]))
                ready = perf_counter()
                if mode == 'fresh':
                    rows = recognize(predict, path, page, lite=True)
                else:
                    rows = recognize_lite(predict, path, page, settings, ahead)
                end = perf_counter()
                times[mode].append(1000 * (end - ready))
                times['prepare_and_'+mode].append(1000 * (end - start))
                if rows != expected:
                    raise ValueError(f'Changed recognition on {n} ({mode})')
        ms = {k:median(v) for k,v in times.items()}
        print(json.dumps(dict(page=n, lines=len(rows), misses=misses, repeats=repeats,
                              reordered=cache['ordered_sha256'] != page['input_sha256'],
                              median_ms=ms, recognition_speedup=ms['fresh']/ms['reuse'])), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pages', nargs='+', type=int)
    parser.add_argument('--repeats', type=int, default=5)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('Need at least one repeat')
    benchmark(args.pages, args.repeats)
