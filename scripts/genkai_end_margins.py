"""Resolve an indexed OCR citation that extends beyond the entry at a scan boundary."""
import argparse
import json
from pathlib import Path

from kokusho_etl.langextract.genkai_reconciliation import margin_spec, select_margin_record, reviewed_overlap
from kokusho_etl.langextract.importer import prepare_import
from kokusho_etl.langextract.publication import publish_snapshot


def reconcile(page, key, publish=False):
    spec=margin_spec(page,key)
    prior=spec['checks'][key]['previous_id']
    snapshot=prepare_import(spec['run_id'])
    folder=Path('docs/evidence')
    parent=json.loads((folder/f'genkai-{page}-section.json').read_bytes())
    selected=select_margin_record(snapshot,parent['publication'],key)
    record,=selected['records']
    row,=[r for r in parent['rows'] if r['index_id']==key]
    archive=Path(f'data/processed/genkai-992954/{page}-before.json')
    old,=[o for o in json.loads(archive.read_bytes()) if o['id']==prior]
    if (row['status']!='held' or row['record_sha256']!=record['record_sha256']
            or row['transcription']!=record['raw_text'] or row['publication_hold']['existing_ids']!=[prior]
            or not reviewed_overlap(old,record,dict(key=key),snapshot['pages'][0],margin_review=spec)):
        raise ValueError('Held entry or original citation changed')
    preview=publish_snapshot(snapshot,dry_run=True,margin_key=key)
    if not publish:
        return preview
    result=publish_snapshot(snapshot,expect_preview=preview['preview_sha256'],margin_key=key)
    result.pop('replayed',None)
    row['prior_hold']=row.pop('publication_hold')
    count=len(record['fields']['definition'])
    row.update(reasons=[],status='provisional',entry_id=result['entry_ids'][0],senses=count)
    ledger=dict(run_id=parent['run_id'],source_url=parent['source_url'],publication=result,
                summary=dict(index_rows=1,published=1,published_senses=count),
                previous_id=prior,rows=[row])
    kind='next_opening' if 'next_opening' in spec['checks'][key] else 'end_margins'
    ledger[kind]=spec['checks'][key][kind]
    path=folder/f'genkai-{page}-margin-{key[7:]}.json'
    path.write_text(json.dumps(ledger,ensure_ascii=False,indent=2)+'\n')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('page',type=int)
    parser.add_argument('key')
    parser.add_argument('--publish-checked',action='store_true')
    args=parser.parse_args()
    print(json.dumps(reconcile(args.page,args.key,args.publish_checked),ensure_ascii=False))
