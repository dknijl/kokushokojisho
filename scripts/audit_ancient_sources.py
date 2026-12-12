"""Inventory every acquired ancient-dictionary page before layout extraction.

This is an OCR-based work queue, not a claim that page ranges or headwords have
been visually verified. It never downloads images or publishes dictionary data.
"""
import hashlib
import json
from pathlib import Path


# Inclusive candidate body ranges established from the acquired OCR. Mixed
# title/body and body/colophon pages remain in the queue for region inspection.
BODY_RANGES = {
    '2586890': [],  # separate contents booklet
    '2586891': [(6, 50)], '2586892': [(4, 73)],
    '2586893': [(4, 72)], '2586894': [(4, 32)],
    '2586895': [(4, 65)], '2586896': [(4, 80)],
    '2586897': [(4, 76)], '2586898': [(4, 74)],
    '2586899': [(4, 72)], '2586900': [(4, 68)],
    '2586901': [],  # separate explanatory booklet
    '3438233': [(9, 105)], '3438234': [(3, 111)],
    '3438235': [(4, 117), (122, 124)],
    '3439535': [(3, 110)],
}
SAMPLES = {str(pid): [10] for pid in range(2586891, 2586901)}
SAMPLES.update({'3438233': [9, 30, 80], '3438234': [3, 30, 80],
                '3438235': [4, 30, 80, 122],
                '3439535': [3, 10, 20, 30, 40, 50, 70, 90, 106, 110]})


def verified_object(identity):
    raw = (Path('data/raw/objects') / identity).read_bytes()
    if hashlib.sha256(raw).hexdigest() != identity:
        raise ValueError('Acquired object checksum mismatch: ' + identity)
    return json.loads(raw)


def inspect_page(row, canvas):
    """Account for source text/boxes and retain diagnostics without guessing text."""
    coordinates = json.loads(row['coordjson'])
    cursor = 0
    empty = 0
    errors = []
    width, height = canvas['width'], canvas['height']
    if not width or not height:
        errors.append({'reason': 'missing_image_dimensions'})
    for index, token in enumerate(coordinates):
        quote = token['contenttext']
        if not quote:
            empty += 1
            continue
        start = row['contents'].find(quote, cursor)
        if start < 0:
            errors.append({'reason': 'unaligned_text', 'token_index': index})
        else:
            cursor = start + len(quote)
        x, y, x2, y2 = (token[k] for k in ('xmin', 'ymin', 'xmax', 'ymax'))
        if not 0 <= x < x2 <= width or not 0 <= y < y2 <= height:
            errors.append({'reason': 'invalid_box', 'token_index': index,
                           'bbox': [x, y, x2-x, y2-y], 'quote': quote})
    return {'page': row['page'], 'page_id': row['id'],
            'ocr_characters': len(row['contents']), 'ocr_boxes': len(coordinates),
            'empty_boxes': empty, 'dimensions': [width, height],
            'coordinate_errors': errors,
            'source_url': f"https://dl.ndl.go.jp/pid/{row['book']}/1/{row['page']}"}


def audit_source(acquisition):
    pid = acquisition['id']
    batch_path = Path('data/raw/batches') / (acquisition['batch_id'] + '.json')
    batch_raw = batch_path.read_bytes()
    if hashlib.sha256(batch_raw).hexdigest() != acquisition['batch_id']:
        raise ValueError('Acquisition batch checksum mismatch')
    batch = json.loads(batch_raw)
    manifest = verified_object(batch['files']['manifest.json']['sha256'])
    if batch['source']['external_id'] != pid:
        raise ValueError('Acquisition batch identity mismatch')
    if [m['value'] for m in manifest['metadata'] if m['label']=='Access Restrictions'] != ['PDM']:
        raise ValueError('Acquired manifest does not confirm PDM')
    rows = verified_object(acquisition['artifact_sha256'])['list']
    canvases = manifest['sequences'][0]['canvases']
    if len(rows) != len(canvases) or len(rows) != acquisition['pages']:
        raise ValueError('Page inventory mismatch')
    pages, samples = [], []
    for page, (row, canvas) in enumerate(zip(rows, canvases), 1):
        if (row['book'], row['id'], row['page'], int(canvas['label'])) != (pid, f'{pid}_{page}', page, page):
            raise ValueError('Nonconsecutive source pages')
        inspected = inspect_page(row, canvas)
        body = any(start <= page <= end for start, end in BODY_RANGES[pid])
        inspected['classification'] = 'candidate_body' if body else 'front_back_or_explanatory_matter'
        inspected['classification_basis'] = 'OCR text; image comparison pending'
        pages.append(inspected)
        if page in SAMPLES.get(pid, []):
            samples.append({'source_id': pid, 'page': page,
                            'source_url': inspected['source_url'],
                            'canvas_id': canvas['@id'],
                            'image_url': canvas['images'][0]['resource']['@id'],
                            'status': 'awaiting_image_permission_and_layout_review'})
    return {'source_id': pid, 'title': batch['source']['title'],
            'edition_label': batch['source']['edition_label'],
            'batch_id': acquisition['batch_id'],
            'ocr_artifact_sha256': acquisition['artifact_sha256'],
            'rights': batch['source']['rights'],
            'rights_url': batch['source']['rights_url'],
            'rights_evidence_url': batch['source']['iiif_manifest_url'],
            'candidate_body_ranges': BODY_RANGES[pid],
            'pages': pages, 'layout_samples': samples}


def main():
    acquired = json.loads(Path('docs/evidence/source-acquisition.json').read_text())
    by_id = {source['id']: source for source in acquired}
    volumes = [audit_source(by_id[pid]) for pid in BODY_RANGES]
    report = {'scope': 'Complete acquired page inventory; no claim of headword recall or visual correction.',
              'volumes': volumes,
              'summary': {'sources': len(volumes),
                          'pages': sum(len(v['pages']) for v in volumes),
                          'candidate_body_pages': sum(p['classification']=='candidate_body' for v in volumes for p in v['pages']),
                          'pages_with_coordinate_errors': sum(bool(p['coordinate_errors']) for v in volumes for p in v['pages']),
                          'layout_samples': sum(len(v['layout_samples']) for v in volumes)}}
    target = Path('docs/evidence/ancient-page-audit.json')
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report['summary']))


if __name__ == '__main__':
    main()
