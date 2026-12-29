"""Display original OCR in reading order, beside independent index anchors.

No page text or dictionary fields are filled from these suggestions.
"""
import argparse
from functools import cached_property
import json
import sys
from pathlib import Path
from kokusho_etl.langextract.corpus import load_profile,source_pages
from kokusho_etl.langextract.printed_layout import CONFIG, GENKAI_LAST_LEAF, prepare, reorder
from kokusho_etl.langextract.genkai_binding import review_entries
from kokusho_etl.storage import digest
if __package__:
    from .genkai_locations import locate,estimate
else:
    from genkai_locations import locate,estimate

AHEAD = Path('data/processed/ndlocr/ahead/992954')
METAL_AHEAD = Path('data/processed/ndlocr/ahead-metal/992954')


def preview(raw,folder,leaves=None,revision=None):
    """Try a spread before registering it. Never change publication inputs."""
    key=str(raw['page'])
    if key == '632' and raw['source_id'] == '992954' and leaves is None and revision is None:
        leaves = [list(GENKAI_LAST_LEAF)]
        headings = []
        for box in [*range(63,73),74]:
            a,b,*rect = raw['line_regions'][box]
            headings.append(dict(box=box, tier=1, quote=raw['raw_text'][a:b], xyxy=rect,
                                 note='本文の後に並ぶ校正者名。'))
        revision = dict(ocr_sha256=raw['input_sha256'], changes=[
            dict(before=[17,15,16],after=[15,16,17],note='唯唯の仮名と字枠を語義の前に置く。')
        ], headings=headings)
    layout=dict(spreads={key:estimate(raw['line_regions']) if leaves is None else leaves},
                images={key:digest((folder/f'{key}.jpg').read_bytes())},
                box_order={key:revision})
    return reorder(raw,layout)


def regions(page):
    layout=page['printed_layout']
    yield json.dumps(dict(page=page['page'],image_sha256=layout['image_sha256'],
        ocr_sha256=layout['ocr_sha256'],section_boxes=len(layout['ocr_regions']),
        leaves=layout['leaves'],excluded=layout['excluded']))
    for line in layout['mapping']:
        for box in line['ocr_boxes']:
            yield region(layout,line['tier'],line['start'],box)
    for box in layout['excluded']:
        yield region(layout,'outside','-',box)


def region(layout,tier,start,box):
    a,b,*rect=layout['ocr_regions'][box]
    return ' '.join(map(str,[tier,start,box,*rect,layout['ocr'][a:b]]))


def lite_readings(page, cached):
    """Map readings by provider box, never by a provisional reading-order offset."""
    layout = page['printed_layout']
    expected = dict(page=page['page'], source_id='992954', geometry='estimated',
                    image_sha256=layout['image_sha256'], ocr_sha256=layout['ocr_sha256'])
    if any(cached.get(k) != v for k, v in expected.items()):
        raise ValueError('Stale NDLOCR-Lite comparison')
    found = {}
    for line in cached['lines']:
        for i in line['ocr_boxes']:
            if type(i) is not int or not 0 <= i < len(layout['ocr_regions']) or i in found:
                raise ValueError('NDLOCR-Lite box mismatch')
            a, b, *rect = layout['ocr_regions'][i]
            if (not isinstance(line['ndlocr'], str) or rect != line['xyxy']
                    or layout['ocr'][a:b] != line['original']):
                raise ValueError('NDLOCR-Lite box mismatch')
            found[i] = line['ndlocr']
    return {row['start']: found[row['ocr_boxes'][0]] for row in layout['mapping']
            if row['ocr_boxes'][0] in found}


def review_hint(page, *, trial=False):
    """Surface the cached comparison on stderr, keeping the sheet format intact."""
    n = page['page']
    mode = ' --preview' if trial else ''
    if (METAL_AHEAD / f'{n}.json').is_file():
        print(f'Check Metal readings against scan {n} with '
              f'.venv/bin/python scripts/genkai_review_tiers.py {n}{mode} --metal', file=sys.stderr)
        return
    path = AHEAD / f'{n}.json'
    if not path.is_file():
        return
    try:
        readings = lite_readings(page, json.loads(path.read_bytes()))
    except (OSError, ValueError, IndexError, KeyError, TypeError):
        print(f'NDLOCR-Lite comparison unavailable for {n}. Check the cache.', file=sys.stderr)
        return
    if not readings:
        return
    print(f'Genkai {n}: use the {len(readings)} cached NDLOCR-Lite readings to speed up review. '
          f'Compare against the scan at the original offsets with '
          f'.venv/bin/python scripts/genkai_review_tiers.py {n}{mode} --lite', file=sys.stderr)


def metal_comparison(raw, folder, *, estimated=None, path=None):
    """Validate the estimated layout before remapping by original box IDs."""
    if __package__:
        from .ndlocr import check_completed
        from .ndlocr_fusion import LEGACY_METAL_RULES, METAL_BIAS, METAL_RULES
    else:
        from ndlocr import check_completed
        from ndlocr_fusion import LEGACY_METAL_RULES, METAL_BIAS, METAL_RULES
    path = path or METAL_AHEAD / f"{raw['page']}.json"
    version = json.loads(path.read_bytes()).get('version', 1)
    if type(version) is not int:
        raise ValueError('Invalid Genkai Metal preview version')
    if version == 1:
        rules = LEGACY_METAL_RULES
        bias = rules.with_name('genkai-metal-bias.json')
    elif version == 2:
        rules, bias = METAL_RULES, METAL_BIAS
    else:
        raise ValueError('Unknown Genkai Metal preview version')
    settings = json.loads(rules.read_bytes())['engine']
    if (settings['recognizer'] != 'PARSeq-MLX' or settings.get('version', 1) != version
            or settings['bias_sha256'] != digest(bias.read_bytes())):
        raise ValueError('Stale Genkai Metal calibration')
    if estimated is None:
        estimated = preview(raw, folder)
    return check_completed(path, estimated, dict(**settings, source_id='992954', page=raw['page'],
                    geometry='estimated', url=raw['source_url'], ordered_sha256=estimated['input_sha256'],
                    image_sha256=estimated['printed_layout']['image_sha256'], ocr_sha256=raw['input_sha256']))


def load_review(n, *, trial=False, leaves=None, revision=None, lite=False, combined=False,
                metal=False, notify=False, show_regions=False):
    profile=load_profile('genkai')
    raw,=source_pages(profile,[n])
    if trial or metal:
        folder=Path('data/processed')/json.loads(CONFIG.read_bytes())['992954']['folder']
    if trial:
        ordered=preview(raw,folder,leaves,revision)
    else:
        _,(ordered,)=prepare(profile,[raw])
    if notify and not (lite or combined or metal):
        review_hint(ordered, trial=trial)
    if show_regions:
        return regions(ordered)
    layout=ordered['printed_layout']
    readings = {}
    independent = {}
    if lite or combined or metal:
        if metal:
            estimated = ordered if trial and leaves is None and revision is None else None
            cached = metal_comparison(raw, folder, estimated=estimated)
        else:
            cached = json.loads((AHEAD/f'{n}.json').read_bytes())
        independent = lite_readings(ordered,cached)
        readings = independent.copy()
        if combined:
            from rapidfuzz.distance import Levenshtein
            if __package__:
                from .ndlocr_fusion import combine, load_rules
            else:
                from ndlocr_fusion import combine, load_rules
            rules = load_rules(cached)
            crops = {i:line['input_xywh'] for line in cached['lines'] for i in line['ocr_boxes']}
            for row in layout['mapping']:
                start = row['start']
                if start in readings:
                    original = ordered['raw_text'][start:row['end']]
                    readings[start] = combine(original,readings[start],rules,Levenshtein.opcodes,
                                              crops[row['ocr_boxes'][0]])
    label = None
    if lite or combined or metal:
        label = 'Genkai combined' if combined else 'NDLOCR-Lite'
        if metal:
            label += ' Metal'
    entries = review_entries(profile, n)
    return Review(raw, ordered, entries, independent, readings, label, combined)


class Review:
    """One verified snapshot. Queries never mix sources from different loads."""
    def __init__(self, raw, ordered, entries, independent, readings, label, combined):
        self.raw = raw
        self.ordered = ordered
        self.entries = entries
        self.independent = independent
        self.readings = readings
        self.label = label
        self.combined = combined

    @cached_property
    def checks(self):
        if __package__:
            from .ocr_check import LineChecks
        else:
            from ocr_check import LineChecks
        return LineChecks(self.ordered, self.independent, self.readings if self.combined else None)

    @cached_property
    def headings(self):
        layout = self.ordered['printed_layout']
        positions = locate(self.raw, self.entries, layout['leaves'], layout.get('box_order'))
        offsets = {i: r['start'] for r in layout['mapping'] for i in r['ocr_boxes']}
        headings = [[] for _ in range(3 * len(layout['leaves']))]
        for entry, pos in zip(self.entries, positions, strict=True):
            if entry['key'] != pos['index_id']:
                raise ValueError('Unexpected Genkai heading order')
            offset = offsets.get(pos.get('box'), '?')
            kana = entry['reading']
            form = '/'.join(h for h in entry['headwords'] if h != kana)
            headings[pos['tier']].append(f"{offset}:{kana}:{entry['part_of_speech']}:{form}")
        return headings

    def blocks(self, tier=None):
        text = self.ordered['raw_text']
        for i, group in enumerate(self.headings):
            if tier is not None and tier != i:
                continue
            lines, changes = [], []
            for row in self.ordered['printed_layout']['mapping']:
                if row['tier'] != i:
                    continue
                start = row['start']
                original = text[start:row['end']]
                lines.append(f'[{start}]{original}')
                if start in self.readings and self.readings[start] != original:
                    changes.append(f'[{start}]{self.readings[start]}')
            block = ' '.join(group) + '\n' + ''.join(lines)
            if self.label:
                block += f'\n{self.label} (differences only) ' + ' '.join(changes)
            yield block


def tiers(n, *, show_regions=False, **options):
    review = load_review(n, show_regions=show_regions, **options)
    yield from review if show_regions else review.blocks()


def session(load):
    review = load()
    print('Snapshot commands: all, 0–5, check [tier], reload, quit', file=sys.stderr, flush=True)
    for line in sys.stdin:
        args = line.split()
        if args == ['quit']:
            return
        if args == ['reload']:
            review = load()
            print('Reloaded', file=sys.stderr, flush=True)
            continue
        check = args[:1] == ['check']
        if check:
            args = args[1:] or ['all']
        bands = range(3 * len(review.ordered['printed_layout']['leaves']))
        if len(args) != 1 or args[0] not in ('all', *map(str, bands)):
            print('Expected all, a tier number, check [tier], reload or quit', file=sys.stderr)
            continue
        tier = None if args[0] == 'all' else int(args[0])
        if check:
            print(review.checks.report(tier), flush=True)
        else:
            print(*review.blocks(tier), sep='\n', flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('page',type=int)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--tier',type=int,choices=range(6))
    mode.add_argument('--session', action='store_true', help='Query one verified spread repeatedly on stdin')
    parser.add_argument('--check', action='store_true', help='Rank line differences with Lispect')
    mode.add_argument('--regions',action='store_true',help='Show box IDs, rectangles and excluded OCR')
    parser.add_argument('--preview',action='store_true',help='Inspect an unregistered image without writing')
    readings=parser.add_mutually_exclusive_group()
    readings.add_argument('--lite',action='store_true',help='Show cached second readings at original offsets')
    readings.add_argument('--metal',action='store_true',help='Show verified Metal readings at original offsets')
    parser.add_argument('--combined',action='store_true',help='Combine provider and selected readings (Lite environment)')
    parser.add_argument('--leaves',type=json.loads,help='JSON boundaries for preview, default estimated')
    parser.add_argument('--revision',type=Path,help='OCR hash and inspected permutations for preview')
    args=parser.parse_args()
    if args.regions and (args.lite or args.combined or args.metal):
        parser.error('Reading comparisons require tier output')
    if (args.leaves is not None or args.revision) and not args.preview:
        parser.error('--leaves and --revision require --preview')
    if (args.check or args.session) and not (args.lite or args.metal or args.combined):
        parser.error('Choose --lite, --metal or --combined for OCR checking')
    if args.check and (args.regions or args.session):
        parser.error('Use --check with a tier or a whole page')

    def load():
        revision = json.loads(args.revision.read_bytes()) if args.revision else None
        return load_review(args.page, show_regions=args.regions, trial=args.preview,
                           leaves=args.leaves, revision=revision, lite=args.lite,
                           combined=args.combined, metal=args.metal, notify=True)

    if args.session:
        session(load)
    elif args.regions:
        for region_line in load():
            print(region_line)
    elif args.check:
        print(load().checks.report(args.tier))
    else:
        for block in load().blocks(args.tier):
            print(block)
