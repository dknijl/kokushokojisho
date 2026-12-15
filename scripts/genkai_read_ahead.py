"""Prepare CPU Lite or Metal comparisons without registering new layouts."""
import argparse
from pathlib import Path

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.printed_layout import CONFIG
from kokusho_etl.storage import canonical, load_json, save_immutable
if __package__:
    from .genkai_review_tiers import AHEAD, METAL_AHEAD, metal_comparison, preview
    from .ndlocr import check_completed, lite_engine, metal_engine, recognize, scan_inputs
else:
    from genkai_review_tiers import AHEAD, METAL_AHEAD, metal_comparison, preview
    from ndlocr import check_completed, lite_engine, metal_engine, recognize, scan_inputs


def prepare_ahead(raw, folder):
    n = raw['page']
    page = preview(raw, folder)
    receipt = load_json(folder / f'{n}.iiif.json')
    expected = dict(canvas=raw['iiif_canvas_id'], batch_id=raw['batch_id'],
                    ocr_sha256=raw['input_sha256'], sha256=page['printed_layout']['image_sha256'])
    if any(receipt[k] != value for k, value in expected.items()):
        raise ValueError(f'Genkai {n} image receipt mismatch')
    return page


def run(start, end, *, engine='lite'):
    if not 1 <= start <= end:
        raise ValueError('Expected an ascending range of scans')
    if engine not in ('lite', 'metal'):
        raise ValueError('Unknown OCR engine')
    pages = source_pages(load_profile('genkai'), list(range(start, end + 1)))
    folder = Path('data/processed') / load_json(CONFIG)['992954']['folder']
    directory = METAL_AHEAD if engine == 'metal' else AHEAD
    pending = []
    for raw in pages:
        page = prepare_ahead(raw, folder)
        path = directory / f"{raw['page']}.json"
        if engine == 'metal' and path.is_file():
            metal_comparison(raw, folder, estimated=page, path=path)
            continue
        pending.append(page)
    if not pending:
        return
    predict, settings = metal_engine('genkai', domain=False) if engine == 'metal' else lite_engine()
    for page, image in scan_inputs(pending, folder, engine == 'metal'):
        n = page['page']
        path = directory / f'{n}.json'
        meta = dict(**settings, source_id='992954', page=n, geometry='estimated',
                    url=page['source_url'], image_sha256=page['printed_layout']['image_sha256'],
                    ordered_sha256=page['input_sha256'], ocr_sha256=page['printed_layout']['ocr_sha256'])
        if path.is_file():
            check_completed(path, page, meta)
            continue
        lines = recognize(predict, folder / f'{n}.jpg', page, lite=True,
                          metal=settings if engine == 'metal' else None, image=image)
        save_immutable(path, canonical(dict(**meta, lines=lines)))
        print(n, len(lines), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('start', type=int)
    parser.add_argument('end', type=int)
    parser.add_argument('--engine', choices=['lite','metal'], default='lite')
    args = parser.parse_args()
    run(args.start, args.end, engine=args.engine)
