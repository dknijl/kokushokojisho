"""Account for every NINJAL row, including validation and publication holds."""
import argparse
import json
from pathlib import Path

from kokusho_etl.langextract.runtime import ROOT,read_run,statistics
from kokusho_etl.langextract.image_page import verify_responses
from kokusho_etl.langextract.image_report import genkai_ledger, report as image_report
from kokusho_etl.langextract.recovery import interrupted_windows
from kokusho_etl.langextract.genkai_binding import printed_pos,printed_reading,image_spellings,load_catalog,record_match_key
from kokusho_etl.storage import digest,canonical
from kokusho_etl.langextract.genkai_continuation import continuation


def repeated_reading(slot,record):
    """Keep raw evaluation strict when grounding collapsed one reading at a single span."""
    expected=slot['expected_fields']
    predictions=slot['predictions']
    fields={k:[s['text'] for s in spans] for k,spans in record['fields'].items() if spans}
    if (slot['hold'] or fields!=expected or len(fields.get('reading',[]))!=1
            or not predictions or slot['text']!=record['raw_text']):
        return False
    for result in predictions:
        attrs={k:v if isinstance(v,list) else [v] for k,v in result['attributes'].items() if v}
        readings=attrs.get('reading',[])
        if (not result['grounded'] or len(readings)<2 or readings!=fields['reading']*len(readings)
                or {**attrs,'reading':readings[:1]}!=expected):
            return False
    return True


def interrupted_trial(identity, plan, root=ROOT):
    """Meter a prior model separately. No predictions from it enter this run."""
    original=read_run(identity,root)['plan']
    directory=root/identity
    if (original.get('recovery') or (directory/'complete.json').exists()
            or original['pages']!=plan['pages'] or original['profile']!=plan['profile']
            or original['windows']!=plan['windows'][:len(original['windows'])]
            or any(s['parent']==identity for s in plan.get('recovery',[]))):
        raise ValueError('Expected an independent interrupted trial of the same image and transcription')
    missing=interrupted_windows(original,directory)
    done=[w for w in original['windows'] if w['id'] not in missing]
    verify_responses(dict(original,windows=done),directory)
    errors=[]
    for key in sorted(missing):
        for path in sorted((directory/'chunks'/key/'requests').glob('*.attempt-*.json')):
            event=json.loads(path.read_bytes())
            errors.append(dict(chunk_id=key,error_class=event['error_class'],
                               status_code=event.get('status_code'),sha256=digest(path.read_bytes())))
    usage=statistics(identity,root)
    if usage['unfinished_invocations']:
        raise ValueError('Interrupted trial has no final outcome')
    return dict(run_id=identity,provider=original['settings']['provider'],model=original['settings']['model'],
                completed=len(done),unfinished=len(missing),errors=errors,usage=usage,
                reused=0,interrupted=True)


def load_comparison(run):
    """A box-only retry can finish validation without rendering a comparison."""
    folder = Path('data/processed/genkai-992954') / run
    snapshots = list(folder.glob('comparison-*.json'))
    if not snapshots:
        image_report(run)
        snapshots = list(folder.glob('comparison-*.json'))
    if not snapshots:
        raise ValueError(f'No image comparison produced for {run}')
    snapshot = max(snapshots, key=lambda path: path.stat().st_mtime_ns)
    payload = snapshot.read_bytes()
    result = json.loads(payload)
    if snapshot.stem != 'comparison-' + digest(payload) or result.get('run_id') != run:
        raise ValueError(f'Invalid image comparison for {run}')
    return result


def make_report(run, interrupted=()):
    plan=read_run(run)['plan']
    page,=plan['pages']
    profile=plan['profile']
    catalog=load_catalog(profile)
    keys=[e for e in catalog['entries'] if e['page']==page['page']]
    focus=page['lineage'].get('parent_interval')
    if focus:
        target,=page['lineage']['slots']
        keys=[e for e in keys if e['key']==target['index_id']]
    index_count=len(keys)
    from kokusho_etl.langextract.publication import reading_key
    for i,slot in enumerate(page['lineage']['slots']):
        if slot.get('supplement'):
            fields=slot['expected_fields']
            keys.insert(i,dict(key=slot['index_id'],page=page['page'],
                reading=reading_key(fields['reading'][0],'genkai'),
                headwords=[reading_key(fields['headword'][0],'genkai')],
                part_of_speech=fields['part_of_speech'][0]))
    root=ROOT/run
    verify_responses(plan,root)
    reports=[json.loads(p.read_bytes()) for p in (root/'publication').glob('*.json')]
    pub,=[r for r in reports if r['status']=='published' and not r.get('replayed')]
    held={r['source_entry_key']:r for r in pub['errors']}
    by_interval={}
    for line in (root/'entries.jsonl').read_bytes().splitlines():
        record=json.loads(line)
        assert record['record_sha256']==digest(canonical({k:v for k,v in record.items() if k!='record_sha256'}))
        span,=record['source_segments']
        by_interval[span['char_start'],span['char_end']]=record
    result=load_comparison(run)
    assert result['run_id']==run and result['lineage']==page['lineage']
    rows=[]
    ids=iter(pub['entry_ids'])
    for slot,index in zip(result['rows'],keys,strict=True):
        assert slot['index_id']==index['key']
        row=dict(index_id=index['key'],location=slot['category'],index_reading=index['reading'],
                 index_spellings=index['headwords'],transcription=slot['text'],start=slot['start'],end=slot['end'],
                 boxes=slot['ocr_boxes'],status='held',reasons=slot['reasons'])
        if slot.get('supplement'):
            row.update(supplement=True)
        record=by_interval.get((slot['start'],slot['end']))
        if record:
            assert slot['accepted']
            if not slot['fields_match']:
                if not repeated_reading(slot,record):
                    raise ValueError('Published fields differ from the image reading')
                row.update(reasons=[],normalization='同じ原文位置の読みの重複を除去。推論結果の完全一致には数えない。')
            assert not row['reasons']
            row.update(record_sha256=record['record_sha256'])
            if record['source_entry_key'] in held:
                row['publication_hold']=held[record['source_entry_key']]
                row['reasons']=[row['publication_hold']['reason']]
            else:
                heads=image_spellings(index,page['lineage']['image_sha256'])
                reading = printed_reading(index,page['lineage']['image_sha256'])
                if reading != index['reading']:
                    row['printed_reading'] = reading
                pos = printed_pos(index,page['lineage']['image_sha256'])
                if pos != index['part_of_speech']:
                    row['printed_part_of_speech'] = pos
                assert record_match_key(record) in [
                    (index['page'],reading,head,pos) for head in heads]
                if heads!=index['headwords']:
                    row.update(printed_spelling=slot['headword'])
                row.update(status='provisional',entry_id=next(ids),senses=len(record['fields']['definition']))
        assert row['status']=='provisional' or row['reasons']
        rows.append(row)
    assert next(ids,None) is None
    stats=statistics(run)
    parents=[]
    for step in plan.get('recovery',[]):
        parent=step['parent']
        original=read_run(parent)['plan']
        if not (ROOT/parent/'complete.json').is_file():
            unfinished=interrupted_windows(original,ROOT/parent)
            retry_key='retry_slots' if original.get('recovery') else 'image_retry'
            if unfinished!=set(step.get(retry_key,[])):
                raise ValueError('Incomplete parent needs a retry for every unfinished window')
            kept=[w for w in original['windows'] if w['id'] not in unfinished]
            verify_responses({**original,'windows':kept},ROOT/parent)
            failures=[]
            for key in sorted(unfinished):
                folder_path=ROOT/parent/'chunks'/key
                for path in sorted((folder_path/'failures').glob('*.json')):
                    event=json.loads(path.read_bytes())
                    if event['chunk_id']!=key or digest(canonical(event))!=path.stem:
                        raise ValueError('Invalid interrupted window evidence')
                    failures.append(dict(**event,sha256=path.stem,
                        response_hashes={f.name:digest(f.read_bytes())
                                         for f in sorted((folder_path/'requests').glob('*.json'))}))
            parents.append(dict(run_id=parent,usage=statistics(parent),metrics=None,
                                interrupted=True,unfinished=len(unfinished),failures=failures,
                                reused=len(kept)))
            continue
        verify_responses(original,ROOT/parent)
        older=load_comparison(parent)
        parents.append(dict(run_id=parent,usage=statistics(parent),metrics=older['metrics']))
    trials=[interrupted_trial(identity,plan) for identity in dict.fromkeys(interrupted)]
    cumulative={k:sum(u[k] for u in [stats]+[r['usage'] for r in parents+trials]) for k in
        ('input_tokens_measured','output_tokens_measured','successful_requests','request_seconds','failed_attempts')}
    summary=dict(assisted_intervals=len(result.get('assisted_intervals', [])),
                 index_rows=index_count,publication_holds=len(held),published=pub['entries'],
                 held=len(rows)-pub['entries'],published_senses=sum(r.get('senses',0) for r in rows))
    if len(rows)>index_count:
        summary['supplemental_rows']=len(rows)-index_count
    data=dict(run_id=run,metrics=result['metrics'],source_url=page['source_url'],summary=summary,
              validation=result['validation'],publication=pub,usage=stats,parents=parents,
              cumulative_usage=cumulative,reference='AI image reading, no independent human review',
              sheet_sha256=digest(Path(f"config/extraction/transcriptions/992954-{page['page']}.txt").read_bytes()),
              rows=rows)
    if trials:
        data['interrupted_trials']=trials
    if plan['settings']['provider']=='dialogue':
        data['dialogue']=dict(model=plan['settings']['model'],
            requests=sum(u['successful_requests'] for u in [stats]+[r['usage'] for r in parents]),
            wall_seconds=sum(u['invocation_wall_seconds_measured'] for u in [stats]+[r['usage'] for r in parents]),
            note='対話中のモデルによる抽出。トークン数と費用は未計測。依頼ごとの待ち時間は重複する。')
    if focus:
        data['parent_interval']=focus
        if 'reread' in target:
            data['reread']=target['reread']
    elif joined:=continuation(page):
        data['continuation']=joined
    genkai_ledger(page).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print(summary,cumulative)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('run')
    parser.add_argument('--interrupted-run',action='append',default=[])
    args=parser.parse_args()
    make_report(args.run,args.interrupted_run)
