"""Prepare CPU Lite or Metal comparisons without registering new layouts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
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


def pending_pages(start, end, folder, directory, validate_existing_metal):
    """Validate scan receipts before any recognition results are written."""
    pages = source_pages(load_profile('genkai'), list(range(start, end + 1)))
    pending = []
    for raw in pages:
        page = prepare_ahead(raw, folder)
        path = directory / f"{raw['page']}.json"
        if validate_existing_metal and path.is_file():
            metal_comparison(raw, folder, estimated=page, path=path)
        else:
            pending.append(page)
    return pending


def run(start, end, *, engine='lite', fresh_output=None):
    if not 1 <= start <= end:
        raise ValueError('Expected an ascending range of scans')
    if engine not in ('lite', 'metal'):
        raise ValueError('Unknown OCR engine')
    directory = METAL_AHEAD if engine == 'metal' else AHEAD
    if fresh_output is not None:
        directory = Path(fresh_output)
        directory.mkdir(mode=0o700)
    folder = Path('data/processed') / load_json(CONFIG)['992954']['folder']
    check_existing = fresh_output is None and engine == 'metal'
    args = start, end, folder, directory, check_existing
    if engine == 'metal' and (
        fresh_output is not None or not any((directory / f'{n}.json').exists()
                                            for n in range(start, end + 1))
    ):
        # Source checks can run while Metal verifies and loads its models.
        # Leave Metal construction on the main thread.
        with ThreadPoolExecutor(max_workers=1) as pool:
            work = pool.submit(pending_pages, *args)
            try:
                predict, settings = metal_engine('genkai', domain=False, short_prefix=True)
            except Exception:
                work.result()  # Preserve source/receipt errors if both fail.
                raise
            pending = work.result()
    else:
        pending = pending_pages(*args)
        if not pending:
            return
        if engine == 'metal':
            predict, settings = metal_engine('genkai', domain=False, short_prefix=True)
        else:
            predict, settings = lite_engine()
    for page, image in scan_inputs(pending, folder, engine == 'metal'):
        n = page['page']
        path = directory / f'{n}.json'
        meta = dict(**settings, source_id='992954', page=n, geometry='estimated',
                    url=page['source_url'], image_sha256=page['printed_layout']['image_sha256'],
                    ordered_sha256=page['input_sha256'], ocr_sha256=page['printed_layout']['ocr_sha256'])
        if fresh_output is None and path.is_file():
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
    parser.add_argument('--fresh-output', type=Path,
                        help='recognize from the scans, writing to a new directory without reading previous results')
    args = parser.parse_args()
    run(args.start, args.end, engine=args.engine, fresh_output=args.fresh_output)
