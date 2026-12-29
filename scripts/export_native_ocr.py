"""One-time conversion of pinned weights and layout inputs for the macOS OCR executable."""

from collections import defaultdict
from pathlib import Path
import mlx.core as mx

from genkai_read_ahead import prepare_ahead
from genkai_review_tiers import Review
from kokusho_etl.langextract.genkai_binding import load_catalog
from ndlocr import CONFIG, LITE_VERSION, lite_files, load_profile, planned_rows, prepare, source_pages
from ndlocr_domain import GenkaiDecoder, WEIGHTS
from ndlocr_fusion import letters
from ndlocr_metal import MetalReader
from kokusho_etl.storage import canonical, digest, load_json

ROOT = Path('.runtime/ocr-native')


def export_weights(book):
    args, paths, hashes = lite_files()
    reader = MetalReader(paths, hashes, args.rec_classes, book, True, lispect=False)
    settings = dict(cli=LITE_VERSION, recognizer='PARSeq-MLX', weights_sha256=hashes,
                    device='mps', **reader.settings)
    spec = dict(settings=settings, charset=['', *reader.chars], models={})
    if book == 'genkai':
        adapter = GenkaiDecoder(reader.chars, settings['bias_sha256'])
        spec.update(classes=adapter.classes.astype(int).tolist(), actions=adapter.actions.tolist(),
                    keep_offset=adapter.keep_offset,
                    adapted=dict(settings, version=3, domain_sha256=adapter.identity,
                                 decoder='genkai-fp16-v3'))
        spec['domain'] = save('domain.safetensors', WEIGHTS.read_bytes())
    for length, model in reader.models.items():
        path = ROOT / f'{book}-{length}.safetensors'
        mx.save_safetensors(str(path), dict(model.w, embedding=model.embedding, queries=model.queries))
        spec['models'][length] = dict(width=model.width, name=path.name, sha=digest(path.read_bytes()))
    return spec


def save(name, data):
    (ROOT / name).write_bytes(data)
    return dict(name=name, sha=digest(data))


def export_layouts(book, spec):
    profile = load_profile(book)
    pid = profile['source_id']
    layout = load_json(CONFIG)[pid]
    folder = Path('data/processed') / layout['folder']
    spec['folder'] = str(folder)
    spec['pages'] = {}
    settings = spec['settings']

    headings = defaultdict(list)
    if book == 'genkai':
        for entry in load_catalog(profile)['entries']:
            headings[entry['page']].append(entry)

    def store(raw, page, preview):
        n = page['page']
        source = page['printed_layout']
        lines = list(planned_rows(page, lite=True, inset_ratio=settings['inset_ratio'],
                                  narrow_ratio=settings.get('narrow_ratio')))
        data = dict(page=n, source_id=pid, url=page['source_url'], image_sha256=source['image_sha256'],
                    ocr_sha256=source['ocr_sha256'], ordered_sha256=page['input_sha256'], lines=lines)
        if preview:
            data['geometry'] = 'estimated'
        key = ('preview-' if preview else '') + str(n)
        pin = save(f'{book}-{key}.json', canonical(data))
        if book == 'genkai':
            # Headings are for display only. They never enter the model inputs.
            review = Review(raw, page, headings[n], {}, {}, None, False)
            pin['headings'] = [' '.join(group) for group in review.headings]
        spec['pages'][key] = pin
        return ''.join(row['original'] for row in lines)

    # No recognition results, model features or reference quotes are exported.
    chars = set(spec['charset'])
    pages = source_pages(profile, sorted(map(int, layout['spreads'])))
    for start in range(0, len(pages), 24):
        batch = pages[start:start + 24]
        _, ordered = prepare(profile, batch)
        for raw, page in zip(batch, ordered, strict=True):
            chars.update(store(raw, page, False))
    if book == 'genkai':
        for raw in source_pages(profile, [*range(70, 98), *range(505, 633)]):
            chars.update(store(raw, prepare_ahead(raw, folder), True))
    spec['scored'] = ''.join(sorted(c for c in chars if letters(c)))


if __name__ == '__main__':
    ROOT.mkdir(mode=0o700, exist_ok=True, parents=True)
    bundle = {}
    for name in ('genkai', 'jirin'):
        spec = export_weights(name)
        export_layouts(name, spec)
        bundle[name] = spec
        print(name, len(spec['pages']), 'layouts', flush=True)
    pin = save('bundle.json', canonical(bundle))
    (ROOT / 'bundle.h').write_text(f'constexpr char bundle_sha[] = "{pin["sha"]}";\n')
