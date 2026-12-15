"""Compare the actual LX responses with the pre-inference image transcription."""
import json
from pathlib import Path
from .image_page import PROFILES, SECTIONS, verify_responses
from html import escape
from .runtime import ROOT, read_run, statistics, validate_run
from ..genkai_scans import previous_spread
from ..storage import canonical, digest, save_immutable
from ..genkai_drafts import apply_margin_receipts


def values(attrs,key):
    value = attrs.get(key,[])
    return value if isinstance(value,list) else [value]


def compare(plan,directory,entries):
    verify_responses(plan,directory)
    page, = plan['pages']
    lineage = page['lineage']
    accepted = {(e['start'],e['end']) for e in entries}
    rows = []
    predictions = []
    latest={(w['group_start'],w['group_end']):w['id'] for w in plan['windows'] if w.get('scope')=='image_slot'}
    intervals=list(latest)
    superseded=[]
    for w in plan['windows']:
        path = directory/'chunks'/w['id']/'raw.jsonl'
        for n,line in enumerate(path.read_bytes().splitlines()):
            for e in json.loads(line)['extractions']:
                interval = e.get('char_interval') or {}
                start = w['group_start']+interval.get('start_pos',-1)
                end = w['group_start']+interval.get('end_pos',-1)
                text = e['extraction_text']
                attrs = e['attributes'] or {}
                absent = [v for k in attrs for v in values(attrs,k)
                          if not isinstance(v,str) or v not in text]
                target=predictions
                if w.get('scope')=='image_slot' and latest[w['group_start'],w['group_end']]!=w['id']:
                    target=superseded
                elif intervals and w.get('scope')!='image_slot' and any(
                        (a<=start<b if interval else w['group_start']<=a<w['group_end'] and text==page['raw_text'][a:b])
                        for a,b in intervals):
                    target=superseded
                target.append(dict(start=start,end=end,text=text,attributes=attrs,
                    grounded=page['raw_text'][start:end]==text and not absent,attempt=n+1))
    for slot in lineage['slots']:
        a,b = slot['start'],slot['end']
        aligned = [p for p in predictions if (p['start'],p['end'])==(a,b) and
                   p['text']==page['raw_text'][a:b]]
        # Conflicting passes are not scored as agreement.
        attrs = aligned[0]['attributes'] if aligned and all(
            p['attributes']==aligned[0]['attributes'] for p in aligned) else {}
        head = attrs.get('headword')==slot['headword']
        reading = values(attrs,'reading')==slot['reading']
        note = values(attrs,'annotations')==([slot['annotations']] if slot['annotations'] else [])
        definition = values(attrs,'definition')==slot.get('definition',[])
        exact = head and reading and note and definition and not set(attrs)-{'headword','reading','annotations','definition'}
        if 'expected_fields' in slot:
            exact = {k:values(attrs,k) for k in attrs if values(attrs,k)}==slot['expected_fields']
        reasons = []
        if slot['hold']: reasons.append(slot['hold'])
        if not aligned: reasons.append('境界不一致・未抽出')
        elif not exact: reasons.append('見出し・読み・語義・注記の不一致')
        if (a,b) not in accepted and not reasons: reasons.append('位置または原文の照合を保留')
        boxes = []
        for i in slot['ocr_boxes']:
            u,v,*coords = lineage['ocr_regions'][i]
            boxes.append(dict(id=i,text=lineage['ocr'][u:v],start=u,end=v,xyxy=coords))
        rows.append({**slot,'text':page['raw_text'][a:b],'boxes':boxes,
                     'predictions':aligned,'boundary':bool(aligned),'head_match':head,
                     'reading_match':reading,'definition_match':definition,'fields_match':exact,'accepted':(a,b) in accepted,
                     'reasons':reasons})
    clear_heads = [r for r in rows if not r['hold'] and '〓' not in r['text']]
    explicit = [r for r in clear_heads if r['reading']]
    glossed = [r for r in clear_heads if r.get('definition')]
    metrics = dict(definitions=len(glossed),definition_matches=sum(r['definition_match'] for r in glossed),
        slots=len(rows),outputs=len(predictions),aligned=sum(r['boundary'] for r in rows),
        missing=sum(not r['boundary'] for r in rows),field_matches=sum(r['fields_match'] for r in rows),
        clear=len(clear_heads),head_matches=sum(r['head_match'] for r in clear_heads),
        spurious_readings=sum(not r['reading'] and any(values(p['attributes'],'reading') for p in r['predictions']) for r in clear_heads),
        explicit_readings=len(explicit),reading_matches=sum(r['reading_match'] for r in explicit),
        pair_matches=sum(r['head_match'] and r['reading_match'] for r in explicit),
        ungrounded=sum(not p['grounded'] for p in predictions),
        eligible=sum(r['accepted'] for r in rows),held=sum(not r['accepted'] for r in rows))
    result=dict(metrics=metrics,rows=rows,predictions=predictions)
    if intervals:
        result.update(assisted_intervals=intervals,superseded_predictions=superseded)
    return result


def genkai_ledger(page):
    suffix='section'
    if 'parent_interval' in page['lineage']:
        slot,=page['lineage']['slots']
        suffix='entry-'+slot['index_id'].split(':')[1]
    return Path('docs/evidence')/f"genkai-{page['page']}-{suffix}.json"


def report(identity,root=ROOT):
    plan = read_run(identity,root)['plan']
    if plan['profile'].get('input_kind')!='image_transcription':
        raise ValueError('Image report requires an image-backed run')
    directory = root/identity
    validation = validate_run(identity,root)
    result = json.loads((directory/'validation'/(validation['report_id']+'.json')).read_bytes())
    if plan['profile'].get('continuation'):
        from .joined_report import report as joined_report
        return joined_report(identity,root,plan,result)
    data = compare(plan,directory,result['entries'])
    data.update(run_id=identity,validation=validation,usage=statistics(identity,root),
                lineage=plan['pages'][0]['lineage'],transcription=plan['pages'][0]['raw_text'],
                examples=plan['profile']['examples'],source_url=plan['pages'][0]['source_url'])
    page = plan['pages'][0]
    _,folder,original,example_page,sample,_ = (PROFILES|SECTIONS)[page['source_id'],page['page']]
    target = folder/identity
    label = f"{page['source']['title']}　{page['volume']} {page['page']}コマ"
    if page['lineage'].get('partial'): label+='（一部）'
    payload = canonical(data)
    snapshot = target/('comparison-'+digest(payload)+'.json')
    save_immutable(snapshot,payload)
    template = Path('config/extraction/image-report.html').read_text()
    for key,value in dict(title=label,source=data['source_url'],image=original,
                          example=sample,page=str(example_page),json=snapshot.name).items():
        template = template.replace('{{'+key+'}}',escape(value))
    if data['rows'] and 'index_id' in data['rows'][0]:
        ledger=genkai_ledger(page)
        publication=json.loads(ledger.read_bytes()) if ledger.exists() else {}
        if publication.get('run_id')==identity:
            apply_margin_receipts(ledger, publication)
            pointers=Path('docs/evidence/genkai-references.json')
            references={r['record_sha256']:r for r in json.loads(pointers.read_bytes())['rows']
                        if r['run_id']==identity and r.get('pending_review')} if pointers.exists() else {}
            for row,item in zip(data['rows'],publication['rows'],strict=True):
                if (row['index_id'],row['text'])!=(item['index_id'],item['transcription']):
                    raise ValueError('Publication ledger is from a different reading')
                row['entry_id']=item.get('entry_id')
                row['publication_hold']=item.get('publication_hold')
                ref=references.pop(item.get('record_sha256'),None)
                if ref:
                    review=ref['pending_review']
                    if (review['image_sha256']!=page['lineage']['image_sha256']
                            or ref['index_id']!=row['index_id'] or ref['entry_id']!=row['entry_id']
                            or review['original'] not in row.get('definition',[])):
                        raise ValueError('Reference review does not match the original sense')
                    row['reference_review']=review
                if item.get('normalization'):
                    row['normalization']=item['normalization']
            if references:
                raise ValueError('Unmatched reference review')
            data['publication']=publication['summary']
            data['cumulative_usage']=publication['cumulative_usage']
            if publication.get('continuation'):
                joint=publication['continuation']
                before,after=joint['parts']
                if (joint['index_id']!=page['lineage']['leading_fragment']['index_id']
                        or joint['following_id']!=data['rows'][0]['index_id']
                        or after['image_sha256']!=page['lineage']['image_sha256']
                        or before['page']!=previous_spread(page['page']) or after['page']!=page['page']
                        or digest((folder/f"{before['page']}.jpg").read_bytes())!=before['image_sha256']
                        or digest((before['text']+after['text']).encode())!=joint['reading_sha256']):
                    raise ValueError('Continuation evidence has changed')
                ledger=Path('docs/evidence')/f"genkai-{before['page']}-{after['page']}-joined.json"
                if ledger.is_file():
                    paired=json.loads(ledger.read_bytes())
                    if paired['joined']!={**joint,'status':'provisional'}:
                        raise ValueError('Mismatched joined publication')
                    joint={**paired['joined'],'run_id':paired['run_id']}
                data['continuation']=joint
    if plan['profile']['version'].startswith('iroha-image-'):
        version=plan['profile']['version'].split('-')[-1]
        if not version.isdecimal():
            raise ValueError('Unknown image review version')
        ledger=Path(f'docs/evidence/iroha-middle-3-v{version}.json')
        release=json.loads(ledger.read_bytes()) if ledger.exists() else {}
        if release.get('run_id')==identity and release.get('released'):
            released={tuple(r['region']):r for r in release['released']}
            for row in data['rows']:
                x,y,right,bottom=row['xyxy']
                record=released.pop((x,y,right-x,bottom-y),None)
                if record:
                    if record['text']!=row['text'] or row['hold']:
                        raise ValueError('Iroha publication differs from the image')
                    row['entry_id']=record['entry_id']
                    if not row['accepted']:
                        row['normalization']='今回の出力は不一致。前版で照合した内容を維持。'
            if released:
                raise ValueError('Iroha release contains unmatched regions')
            count=len(release['released'])
            data['publication']=dict(published=count,published_senses=sum(len(r.get('definition',[])) for r in data['rows'] if r.get('entry_id')),
                                     held=len(data['rows'])-count,publication_holds=0)
            data['cumulative_usage']=release.get('cumulative_usage',data['usage'])
            if release.get('same_input_trials'):
                data['same_input_trials']=release['same_input_trials']
    html = template.replace('/*REPORT*/',json.dumps(data,ensure_ascii=False).replace('<','\\u003c'))
    (target/'index.html').write_text(html)
    return {'report':str(target/'index.html'),**data['metrics']}
