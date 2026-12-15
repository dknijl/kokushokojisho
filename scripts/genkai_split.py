"""Reconcile two adjacent index entries held together in a completed LX run."""
import argparse
import json
from pathlib import Path

from kokusho_etl.langextract.genkai_split import select_held, split_spec
from kokusho_etl.langextract.genkai_misbindings import check_group, parts
from kokusho_etl.langextract.importer import prepare_import
from kokusho_etl.langextract.publication import publish_snapshot
from kokusho_etl.storage import canonical, digest


def reconcile(number, previous_id, publish=False):
    spec = split_spec(number, previous_id)
    group, = spec['misbindings']
    snapshot = prepare_import(spec['run_id'])
    page, = snapshot['pages']
    folder = Path('docs/evidence')
    parent = json.loads((folder / f'genkai-{number}-section.json').read_bytes())
    selected = select_held(snapshot, parent['publication'], spec)
    records = {pin['index_id']: r for pin, r in zip(parts(group), selected['records'], strict=True)}
    prior = json.loads(Path(f'data/processed/genkai-992954/{number}-before.json').read_bytes())
    old, = [r for r in prior if r['id'] == previous_id]
    if not check_group(page, spec, group, {previous_id: old}, records):
        raise ValueError('OCR citation does not match both printed entries')
    rows = [r for r in parent['rows'] if r['index_id'] in records]
    for row, record in zip(rows, selected['records'], strict=True):
        if (row['status'] != 'held' or row['record_sha256'] != record['record_sha256']
                or row['transcription'] != record['raw_text'] or records[row['index_id']] != record):
            raise ValueError('Not the held transcription')
    preview = publish_snapshot(snapshot, dry_run=True, split_review=spec)
    if not publish:
        return preview
    release = publish_snapshot(snapshot, expect_preview=preview['preview_sha256'], split_review=spec)
    release.pop('replayed', None)
    for row, identifier in zip(rows, release['entry_ids'], strict=True):
        row['prior_hold'] = row.pop('publication_hold')
        row.update(status='provisional', entry_id=identifier, reasons=[],
                   senses=len(records[row['index_id']]['fields']['definition']))
    ledger = dict(run_id=parent['run_id'], source_url=parent['source_url'], publication=release,
                  summary=dict(index_rows=2, published=2, published_senses=sum(r['senses'] for r in rows)),
                  previous_id=previous_id, rows=rows)
    path = folder / f'genkai-{number}-split-{previous_id}.json'
    path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2)+'\n')
    return release


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('page', type=int)
    parser.add_argument('previous_id')
    parser.add_argument('--publish-checked', action='store_true')
    args = parser.parse_args()
    print(json.dumps(reconcile(args.page, args.previous_id, args.publish_checked), ensure_ascii=False))
