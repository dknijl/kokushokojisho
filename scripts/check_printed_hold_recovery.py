"""Check the retained v5 review delta against NDL OCR boxes and sample scans."""
import argparse
import json
import urllib.request
from collections import Counter
from pathlib import Path

from fetch_printed_scans import Downloader, ScanRedirect, acquire
from kokusho_etl import printed_hold_recovery as recovery
from kokusho_etl.langextract.corpus import line_regions
from kokusho_etl.providers import artifact, check_rights
from kokusho_etl.provisional import read_structured_artifact
from kokusho_etl.storage import digest

# Exact bytes of the nine PDM images used for the layout and OCR checks.
SCANS = {
    '863016': {
        326: '5d902eee31856d044d69ace366e83f7b5a4357772371e8c0d7480a508f0f51d1',
        422: '33c2c1f1b131ad57946e815c330727ea3db8463a98e1828b139af32e2808bf6a',
        815: '7f3565f22689b98d4ab4192d53b3c49dae910e1965bcd859f6e46a2cf30eaec1',
    },
    '1870620': {
        29: 'e5c286942a1ff3e2f38fe193ab3396b2a2b585977eb247d179b20c4b3ce05a4d',
        62: '364a42a5649c561a92ab884d13f2964c5584135455a8b1c769aa25fca389129a',
    },
    '1870644': {340: 'c02cb08bdf1d0fec06792f78e1cd8e48c7c9665cce11543892e013da61b6d05d'},
    '1870670': {483: '43dc98abaaf6f6cf850adea407cf3a45fdfe994518c63cd0b5f77927432d47db'},
    '1870700': {412: '158494034c005f803367282f12e7e8e48b81d54812dfc8ba658871b951d30668'},
    '1870727': {256: 'cb518e77dfd9e84f76797b98617db0d0f9612b8cdb29981f410f6326e629cf71'},
}


def verify(condition, message):
    if not condition:
        raise ValueError(message)


def check_volume(v, client):
    pid = v['source_id']
    folder = recovery.OUT / pid
    result = json.loads(read_structured_artifact(folder, v['artifact_id']))
    verify(result['source_id'] == pid and result['scope'] == 'additive_review_only', 'Wrong delta')
    raw = Path('data/raw/batches', v['batch_id'] + '.json').read_bytes()
    verify(digest(raw) == v['batch_id'], 'Batch mismatch')
    batch = json.loads(raw)
    check_rights(batch['source'])
    manifest = json.loads(artifact(batch, 'manifest.json'))
    verify(batch['source']['external_id'] == pid and batch['source']['rights'] == 'PDM'
           and [m['value'] for m in manifest['metadata'] if m['label'] == 'Access Restrictions'] == ['PDM'],
           'Wrong witness or rights')
    canvases = {int(c['label']): c for c in manifest['sequences'][0]['canvases']}
    ocr = artifact(batch, 'fulltext.json')
    verify(digest(ocr) == result['artifact_sha256'] == v['ocr_sha256'], 'OCR identity changed')
    rows = {r['page']: r for r in json.loads(ocr)['list']}
    verify(set(rows) == set(canvases) == set(range(1, v['pages']+1)), 'Incomplete inventory')
    for n, pin in SCANS[pid].items():
        page = dict(source_id=pid, page=n, iiif_canvas_id=canvases[n]['@id'],
                    batch_id=v['batch_id'], input_sha256=digest(rows[n]['contents'].encode()),
                    line_regions=json.loads(rows[n]['coordjson']))
        if client is None and not (folder / f'{n}.jpg').exists():
            raise FileNotFoundError(f'Use --fetch-samples to restore {pid}/{n}')
        acquire(page, canvases[n], folder, pin, client)

    entries, held = result['entries'], result['unresolved']
    verify(len(entries) == v['candidates'] and len(held) == v['remaining_holds']
           and Counter(e['recovery_reason'] for e in held) == v['hold_reasons']
           and sorted(e['old_ordinal'] for e in entries + held) == list(range(v['old_holds'])),
           'Unaccounted hold decisions')
    used, boxes, checked = set(), {}, {}
    for e in entries:
        n = e['page']
        verify((pid, n) not in recovery.EXCLUDED_PAGES and e['id'] not in recovery.EXCLUDED_HEADS,
               'Excluded image or publication')
        if n not in boxes:
            boxes[n] = {tuple(b) for b in line_regions(rows[n]['contents'], rows[n]['coordjson'], canvases[n])}
        if e['corroboration'] == 'image_key':
            verify(n in SCANS[pid], 'No pinned scan')
            checked[e['id']] = e['reading'], e['headword']
        for c in e['citations']:
            x, y, w, h = c['bbox']
            start, end = c['start'], c['end']
            verify(c['canvas_id'] == canvases[n]['@id'] and c['page_id'] == f'{pid}_{n}'
                   and rows[n]['contents'][start:end] == c['quote']
                   and (start, end, x, y, x+w, y+h) in boxes[n]
                   and (n, start, end) not in used, 'Invalid or repeated evidence')
            used.add((n, start, end))
        verify(''.join(c['quote'] for c in e['citations']) == e['original_text'].replace('\n', '')
               and e['senses'][0]['definition_original'] == e['original_text'][e['header_end']:].strip(),
               'Quote or body changed')
    verify(len(used) == v['citations'], 'Citation count')
    print(pid, len(rows), 'pages,', len(entries), 'candidates,', len(used), 'citations')
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch-samples', action='store_true', help='Fetch missing PDM images from NDL')
    args = parser.parse_args()
    client = None
    if args.fetch_samples:
        client = Downloader()
        client.opener = urllib.request.build_opener(ScanRedirect())
    report = json.loads(Path('docs/evidence/printed_hold_recovery.json').read_bytes())
    verify(digest(Path(recovery.__file__).read_bytes()) == report['parser_sha256'], 'Parser changed')
    verify([v['source_id'] for v in report['volumes']] == list(recovery.PIDS), 'Wrong volume order')
    checked = {}
    for v in report['volumes']:
        checked.update(check_volume(v, client))
    verify(checked == recovery.IMAGE_KEYS, 'Missing or changed image key')
    print(len(checked), 'image keys matched')


if __name__ == '__main__':
    main()
