"""Account for every source page; extraction counts are not vocabulary recall."""
import json
from collections import Counter
from pathlib import Path


def audit_volume(result, identity):
    """Compare an immutable extraction with its complete NDL OCR/IIIF inventory."""
    root = Path('data/raw')
    batch = json.loads((root / 'batches' / (result['batch_id'] + '.json')).read_text())
    manifest = json.loads((root / 'objects' / batch['files']['manifest.json']['sha256']).read_text())
    rows = json.loads((root / 'objects' / result['artifact_sha256']).read_text())['list']
    expected = [int(c['label']) for c in manifest['sequences'][0]['canvases']]
    if [row['page'] for row in rows] != expected:
        raise ValueError('OCR pages differ from the IIIF page inventory')
    starts = Counter(entry['page'] for entry in result['entries'])
    cited = Counter(page for entry in result['entries'] for page in {c['page'] for c in entry['citations']})
    unresolved = Counter()
    errors = []
    for item in result['unresolved']:
        page = int((item.get('page_id') or item['id']).split('_')[1])
        unresolved[page] += 1
        if item['reason'] not in ('unresolved_heading', 'incomplete_or_ambiguous_boundary'):
            errors.append({'page': page, 'reason': item['reason']})
    pages = []
    for row in rows:
        tokens = json.loads(row['coordjson'])
        page = row['page']
        pages.append({'page': page, 'ocr_characters': len(row['contents']),
                      'empty_ocr_boxes': sum(t['contenttext'] == '' for t in tokens),
                      'entry_starts': starts[page], 'entries_citing_page': cited[page],
                      'unresolved_records': unresolved[page],
                      'source_url': f"https://dl.ndl.go.jp/pid/{result['source_id']}/1/{page}"})
    return {'source_id': result['source_id'], 'artifact_id': identity,
            'ocr_artifact_sha256': result['artifact_sha256'], 'ocr_pages': len(rows),
            'entries': len(result['entries']), 'unresolved_records': len(result['unresolved']),
            'page_errors': errors, 'pages': pages}


def write_audit(volumes):
    report = {'scope': 'All OCR pages accounted for; not proof that all dictionary headwords were extracted.',
              'volumes': volumes}
    Path('docs/evidence/dictionary-coverage.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    # Previously an empty box quarantined an entire page. A recurrence must
    # fail verification instead of silently shrinking the public dictionary.
    if any(error['reason'].startswith('OCR coordinates do not match raw text:')
           for volume in volumes for error in volume['page_errors']):
        raise ValueError('Whole-page OCR alignment errors remain; see dictionary-coverage.json')
