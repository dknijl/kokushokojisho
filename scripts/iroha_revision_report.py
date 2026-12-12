"""Reconcile the same image after retranscription, without using shifted offsets as IDs."""
import json
import sys
from pathlib import Path

from kokusho_etl.langextract.image_page import verify_responses
from kokusho_etl.langextract.runtime import ROOT, read_run
from kokusho_etl.storage import canonical,digest

EVIDENCE=Path('docs/evidence')

def same_transcription(page,previous):
    # Prompt flags may change. The image, OCR, corrected text, boundaries
    # and the assessment of every field must remain identical.
    def inputs(p):
        return {**p,'lineage':{k:v for k,v in p['lineage'].items()
                               if k not in ('status','isolate_references','isolate_variant_notes')}}
    return inputs(page)==inputs(previous)


def prior_trials(plan):
    """Compare consecutive trials on the same reference, separate from release ancestry."""
    page,=plan['pages']
    version=int(plan['profile']['version'].split('-')[-1])
    for n in range(version-1,6,-1):
        path=EVIDENCE/f'iroha-middle-3-v{n}.json'
        if not path.exists():
            break
        evidence=json.loads(path.read_bytes())
        run=evidence['run_id']
        prior=read_run(run)['plan']
        if prior['profile']['version']!=f'iroha-image-{n}':
            raise ValueError('Wrong trial version')
        if not same_transcription(page,prior['pages'][0]):
            break
        checked=collect(run,history=False)
        if any(evidence[k]!=checked[k] for k in ('metrics','usage','model_responses','source_url')):
            raise ValueError('Earlier inference does not match original evidence')
        yield dict(version=n,run_id=run,metrics=checked['metrics'],usage=checked['usage'])


def read_records(run):
    result={}
    for line in (ROOT/run/'entries.jsonl').read_bytes().splitlines():
        record=json.loads(line)
        sha=record.pop('record_sha256')
        if digest(canonical(record))!=sha:
            raise ValueError('Record changed')
        ref=record['image_reference']
        span,=record['source_segments']
        key=tuple(span['image_region'])
        if key in result:
            raise ValueError('Duplicated region')
        result[key]=dict(image=ref['image_sha256'],boxes=ref['ocr_boxes'],category=ref['category'],
            text=record['raw_text'],fields={k:[v['text'] for v in vs] for k,vs in record['fields'].items()},
            record_sha256=sha,source_entry_key=record['source_entry_key'])
    return result


def collect(run,*,history=True):
    plan=read_run(run)['plan']
    verify_responses(plan,ROOT/run)
    if (plan['profile']['source_id'],plan['profile']['page'])!=('3438234',3):
        raise ValueError('Expected Iroha middle 3')
    folder=ROOT.parent/'iroha-3438234-3'/run
    path,=folder.glob('comparison-*.json')
    review=json.loads(path.read_bytes())
    if review['run_id']!=run or review['lineage']!=plan['pages'][0]['lineage']:
        raise ValueError('Wrong comparison')
    result={k:review[k] for k in ('run_id','metrics','source_url','validation','usage')}
    result['reference']='AI image transcription, not independently reviewed'
    responses=[]
    for w in plan['windows']:
        req,=[r for p in (ROOT/run/'chunks'/w['id']/'requests').glob('*.json')
              if 'outputs' in (r:=json.loads(p.read_bytes()))]
        responses.append(dict(chunk_id=w['id'],prompt_sha256=req['prompt_sha256'],usage=req['usage'],
                              output=json.loads(req['outputs'][0]['output'])))
    result['model_responses']=responses
    if history:
        trials=list(reversed(list(prior_trials(plan))))
        if trials:
            result['same_input_trials']=trials
            result['cumulative_usage']={key:sum(r['usage'][key] for r in [*trials,result])
                for key in ('successful_requests','failed_attempts','request_seconds',
                            'input_tokens_measured','output_tokens_measured')}
    return result


def check_retained(preserved, errors):
    """Offset shifts may cause either an ingest conflict or a public-ID conflict."""
    if len(errors)!=len(preserved) or {e['source_entry_key'] for e in errors}!=preserved.keys():
        raise ValueError('Unexpected canonical overlap')
    for error in errors:
        prior=preserved[error['source_entry_key']]
        if error['reason']=='canonical_conflict' and not error.get('existing_ids'):
            continue
        if error['reason']!='existing_publication_conflict' or error.get('existing_ids')!=[prior]:
            raise ValueError('Unexpected previous publication identity')


def reconcile(result, preview=None):
    version = read_run(result['run_id'])['plan']['profile']['version']
    number=int(version.split('-')[-1])
    previous='iroha-middle-3-v9'
    for n in range(number-1, 12, -1):
        candidate=EVIDENCE/f'iroha-middle-3-v{n}.json'
        if candidate.exists() and json.loads(candidate.read_bytes()).get('released'):
            previous=candidate.stem
            break
    base=json.loads((EVIDENCE/(previous+'.json')).read_bytes())
    run=result['run_id']
    if preview is None:
        pub,=[p for f in (ROOT/run/'publication').glob('*.json')
              if (p:=json.loads(f.read_bytes()))['status']=='published' and not p.get('replayed')]
    else:
        pub=preview
        if pub['run_id']!=run or pub['status']!='publication_planned_only' or pub['database_written']:
            raise ValueError('Invalid preview')
    current=read_records(run)
    if 'released' in base:
        previous_runs={key:read_records(key) for key in {r['published_run'] for r in base['released']}}
        prior={}
        existing={}
        origins={}
        for row in base['released']:
            region=tuple(row['region'])
            record=previous_runs[row['published_run']][region]
            if region in prior or row['published_sha256']!=record['record_sha256'] or row['text']!=record['text']:
                raise ValueError('Changed publication history')
            prior[region]=record
            existing[region]=row['entry_id']
            origins[region]=row['published_run']
    else:
        prior=read_records(base['run_id'])
        existing=dict(zip(prior,base['publication']['entry_ids'],strict=True))
        origins=dict.fromkeys(prior,base['run_id'])
    page,=read_run(run)['plan']['pages']
    slots={}
    for slot in page['lineage']['slots']:
        x,y,r,b=slot['xyxy']
        slots[(x,y,r-x,b-y)]=slot
    preserved={}
    for region,record in prior.items():
        slot=slots[region]
        if (page['raw_text'][slot['start']:slot['end']]!=record['text'] or slot['hold']
                or record['boxes']!=slot['ocr_boxes'] or record['image']!=page['lineage']['image_sha256']):
            raise ValueError('Previous publication no longer matches image transcription')
        if region not in current:
            continue
        if not all(current[region][k]==record[k] for k in ('text','fields','image','boxes','category')):
            raise ValueError('Existing evidence does not match this revision')
        preserved[current[region]['source_entry_key']]=existing[region]
    check_retained(preserved,pub['errors'])
    additions=[r for r in current if r not in prior]
    if len(pub['errors'])!=len(preserved) or pub['entries']!=len(additions):
        raise ValueError('Unaccounted publication decision')
    ids={**existing,**dict(zip(additions,pub['entry_ids'],strict=True))}
    rows=[]
    for region,record in (prior|current).items():
        if str(int(digest((prior.get(region) or record)['source_entry_key'].encode())[:15],16))!=ids[region]:
            raise ValueError('Source identity mismatch')
        rows.append(dict(region=region,entry_id=ids[region],text=record['text'],
                         published_run=origins.get(region,run),
                         published_sha256=prior.get(region,record)['record_sha256']))
    result.update(publication=pub,previous=previous,retained_entries=len(prior),released=rows)


if __name__=='__main__':
    for run in sys.argv[1:]:
        result=collect(run)
        version=read_run(run)['plan']['profile']['version'].split('-')[-1]
        if (ROOT/run/'publication').exists():
            reconcile(result)
        path=EVIDENCE/f'iroha-middle-3-v{version}.json'
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        print(path,result['metrics']['eligible'],len(result.get('released',[])))
