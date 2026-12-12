"""Compare the published dictionary, API, source coordinates and actual LX files."""
import json
from pathlib import Path
from urllib.request import Request, urlopen

from extraction_reports import REPORTS, iroha_release
from kokusho_etl.genkai_drafts import image_drafts, inflections
from kokusho_etl.langextract.runtime import read_run
from kokusho_etl.langextract.image_page import verify_responses
from kokusho_etl.langextract.genkai_extension import verify_extension
from kokusho_etl.storage import canonical, digest


def rpc(name, **args):
    request=Request('http://api:3000/rpc/'+name, canonical(args), {'Content-Type':'application/json'})
    with urlopen(request,timeout=30) as response:
        return json.load(response)


def verify_report(name):
    evidence=json.loads(Path('docs/evidence',name+'.json').read_bytes())
    ids=(evidence.get('publication') or {}).get('entry_ids',[])
    if not ids:
        return {}
    run=evidence['run_id']
    plan=read_run(run)['plan']
    root=Path('data/processed/langextract')/run
    verify_responses(plan,root)
    pages={p['page']:p for p in plan['pages']}
    candidates={}
    for file in root.glob('entries*.jsonl'):
        for line in file.read_bytes().splitlines():
            record=json.loads(line)
            sha=record.pop('record_sha256')
            assert digest(canonical(record))==sha
            candidates[sha]=record
    ledger={r['entry_id']:r for r in evidence.get('rows',[]) if r.get('entry_id')}
    if ledger:
        assert set(ledger)==set(ids)
    checked={}
    for key in ids:
        detail=verify_extension(rpc('get_entry',entry_id=key))
        machine=detail['machine_extraction']
        record=candidates[machine['record_sha256']]
        if ledger:
            if ledger[key].get('supplement'):
                assert 'headword_index' not in detail and 'index_binding' not in machine
                assert ledger[key]['index_id']==machine['image_correction']['supplement']
                assert machine['previous_ocr_text'] and machine['previous_ocr_senses']
                assert [s['definition_original'] for s in detail['senses']]==[
                    d['text'] for d in record['fields']['definition']]
            else:
                assert ledger[key]['index_id']==detail['headword_index']['entry_id']
            assert ledger[key]['transcription']==machine['raw_text']
            assert ledger[key]['record_sha256']==machine['record_sha256']
        assert machine['source_entry_key']==record['source_entry_key']
        assert machine['raw_text']==record['raw_text'] and machine['review_status']=='provisional'
        fields={f['name']:f['values'] for f in machine['fields']}
        deferred=record.get('image_reference',{}).get('deferred_field')
        if deferred:
            assert machine['image_reference']['deferred_field']==deferred
            assert not fields.get(deferred) and '〓' not in machine['raw_text']
            if deferred=='reading':
                assert not detail.get('reading')
            assert key in {c['entry_id'] for c in rpc('lookup_word',q=detail['headword'])['candidates']}
        assert {k:[v['text'] for v in vs] for k,vs in fields.items()}=={
            k:[v['text'] for v in vs] for k,vs in record['fields'].items()}
        if evidence.get('joined'):
            # Later senses need not start on the page containing the headword.
            for sense, value, source in zip(detail['senses'], fields['definition'],
                                            record['fields']['definition'], strict=True):
                spans = [(s['page'], s['char_start'], s['char_end'], s['raw_text'])
                         for s in source['source_segments']]
                for obj in (sense, value):
                    assert [(c['page'], c['span_start'], c['span_end'], c['quote'])
                            for c in obj['citations']] == spans, key
                assert ''.join(s[-1] for s in spans) == sense['definition_original']
        for sense,value in zip(detail['senses'],fields.get('definition',[]),strict=True):
            if sense['definition_original']==value['text']:
                continue
            # A pre-existing Jirin gloss can have newlines between two OCR
            # boxes. Verify both renderings against those exact same boxes.
            cite,=value['citations']
            assert cite['evidence_kind']=='ndl_ocr_reordered'
            raw=pages[cite['page']]['printed_layout']['ocr']
            lines=[]
            for r in cite['ocr_ranges']:
                a,b=r['char_start'],r['char_end']
                assert any((c['page'],c['span_start'],c['span_end'],c['quote'])==
                           (cite['page'],a,b,raw[a:b]) for c in sense['citations'])
                lines.append(raw[a:b])
            assert '\n'.join(lines)==sense['definition_original'] and ''.join(lines)==value['text']
        for value in [machine]+[v for vs in fields.values() for v in vs]:
            for cite in value['citations']:
                page=pages[cite['page']]
                assert cite['source_id']==page['source_id'] and cite['source_url']==page['source_url']
                assert cite['canvas_id']==page['iiif_canvas_id'] and cite['bbox']
                assert page['raw_text'][cite['span_start']:cite['span_end']]==cite['quote']
        aid = evidence['publication'].get('image_drafts', {}).get(key)
        if aid:
            assert aid == detail['editorial_draft']
            assert aid['ocr_boxes'] == machine['image_reference']['ocr_boxes']
            assert aid['image_sha256'] == machine['image_reference']['image_sha256']
            if 'supplement' in aid:
                assert aid['supplement'] == machine['image_correction']['supplement']
                assert 'index_id' not in aid and 'headword_index' not in detail
            else:
                assert aid['index_id'] == detail['headword_index']['entry_id']
            row = image_drafts(aid['page'])['entries'][ledger[key]['index_id']]
            assert aid['draft_sha256'] == digest(canonical(row))
            for expected, sense in zip(row['senses'], detail['senses'], strict=True):
                assert sense['modernization_status'] == 'ai_draft' and sense['review_status'] == 'provisional'
                assert sense['definition_original'] == expected['original'] == sense['citations'][0]['quote']
                assert sense['definition_modern'] == expected['modern']
            for form in inflections(row, detail['reading'], aid):
                results = rpc('lookup_word', q=form['text'], max_candidates=20)['candidates']
                match, = [c for c in results if c['entry_id'] == key]
                assert match['form_type'] == 'inflected' and match['conjugation'] == form['conjugation']
                assert match['senses'][0]['definition_kind'] == 'modern'
        source=plan['profile']['source_id']
        results=rpc('search_entries',q=detail['headword'],query_mode='literal',source_ids=[source])
        assert key in {r['id'] for r in results},(key,detail['headword'])
        checked[key]=dict(headword=detail['headword'],senses=len(detail['senses']),source=source)
    assert len(checked)==len(ids)
    if evidence.get('publication',{}).get('preview_sha256'):
        publication=evidence['publication']
        preview,=filter(lambda row: row.get('status')=='publication_planned_only'
                        and row.get('preview_sha256')==publication['preview_sha256'],
                        (json.loads(p.read_bytes()) for p in (root/'publication').glob('*.json')))
        assert all(preview.get(k)==publication.get(k) for k in (
            'run_id','import_id','entries','entry_ids','errors','redirects','image_drafts'))
        for old,new in publication.get('redirects',{}).items():
            assert new in checked
            detail=rpc('get_entry',entry_id=old)
            assert detail['id']==new
            correction=detail['machine_extraction']['image_correction']
            assert correction['previous_id']==old
            for target in correction.get('targets',[]):
                assert checked[target['id']]['headword']==target['headword']
    return checked


def verify_iu(published):
    # Same kana, two identical first spellings, three printed entries.
    expected={
        '466575493107248395':('異父','名',1),
        '1015383159626702479':('言','他動・規・一',2),
        '966786873406965046':('言','自動・規・一',1)}
    word=rpc('lookup_word',q='いふ',max_candidates=20)['candidates']
    text=rpc('lookup_text',q='いふ。',max_candidates=5)['matches']
    match,=[m for m in text if m['surface']=='いふ']
    for key,(head,pos,count) in expected.items():
        assert key in published
        detail=rpc('get_entry',entry_id=key)
        assert (detail['headword'],detail['part_of_speech'],len(detail['senses']))==(head,pos,count)
        for candidates in (word,match['candidates']):
            item,=[c for c in candidates if c['entry_id']==key]
            assert [s['definition'] for s in item['senses']]==[s['definition_original'] for s in detail['senses'][:1]]
            assert item['has_more_senses']==(count>1)
        extraction=detail['machine_extraction']
        variants=[v for f in extraction['fields'] if f['name']=='variants' for v in f['values']]
        forms=['云','曰'] if pos=='他動・規・一' else []
        assert [v['text'] for v in variants]==forms
        for variant in variants:
            cite,=variant['citations']
            assert cite['quote']==variant['text'] and cite['page']==111
            assert key in {c['entry_id'] for c in rpc('lookup_word',q=variant['text'],max_candidates=20)['candidates']}
    prior=rpc('get_entry',entry_id='139594738149791039')
    assert prior['headword']=='異本' and prior['senses'][0]['definition_modern']=='同じ書物で、伝わり方などによって所々の文句が違うもの。'


def main():
    latest=iroha_release()
    release=json.loads(Path('docs/evidence',latest+'.json').read_bytes())
    chain=[]
    prior=release.get('previous')
    while prior:
        if prior in chain or prior==latest:
            raise ValueError('Cyclic Iroha publication history')
        chain.append(prior)
        prior=json.loads(Path('docs/evidence',prior+'.json').read_bytes()).get('previous')
    published={}
    for name in [*reversed(chain),*(n for _,n,_ in REPORTS)]:
        entries=verify_report(name)
        assert not published.keys() & entries.keys()
        published.update(entries)
    assert {r['entry_id'] for r in release['released']}=={k for k,v in published.items() if v['source']=='3438234'}
    for row in release['released']:
        m=rpc('get_entry',entry_id=row['entry_id'])['machine_extraction']
        assert m['record_sha256']==row['published_sha256'] and m['raw_text']==row['text']
        assert m['citations'][0]['bbox']==row['region']
    for word in ('畎','タミソ','たみそ'):
        assert any(c['entry_id']=='245441529578903043' for c in rpc('lookup_word',q=word)['candidates'])
    assert rpc('get_entry',entry_id='245441529578903043')['senses'][0]['definition_original']=='田中溝也'
    take='935051452867043279'
    assert take in published
    item=rpc('get_entry',entry_id=take,q='山高也')
    assert item['headword']=='嵩' and item['reading']=='タケ'
    assert item['senses'][0]['definition_original']=='山大曰一山高也'
    assert item['senses'][0]['original_highlights']==[[4,3]]
    assert [v['text'] for f in item['machine_extraction']['fields']
            if f['name']=='annotations' for v in f['values']]==['又作崧']
    for q in ('嵩','タケ','たけ'):
        word=rpc('lookup_word',q=q,max_candidates=3)['candidates']
        match,=[m for m in rpc('lookup_text',q=q+'。')['matches'] if m['surface']==q]
        for choices in (word,match['candidates']):
            candidate,=[c for c in choices if c['entry_id']==take]
            assert candidate['match_type']==('normalized' if q=='たけ' else 'exact_surface')
    for word,readings in [('織女',['シヨク','ニヨ','タナハタツメ']),('穗',['タルヒ'])]:
        key,=[k for k,v in published.items() if v['source']=='3438234' and v['headword']==word]
        detail=rpc('get_entry',entry_id=key)
        assert not detail['senses']
        machine=detail['machine_extraction']
        assert machine['citations'][0]['source_url']=='https://dl.ndl.go.jp/pid/3438234/1/3'
        assert [v['text'] for f in machine['fields'] if f['name']=='reading' for v in f['values']]==readings
        for q in readings:
            results=rpc('search_entries',q=q,query_mode='literal',source_ids=['3438234'])
            assert key in {r['id'] for r in results}, (word,q)
    candidates=rpc('lookup_word',q='いそね',max_candidates=5)['candidates']
    assert {'磯根','磯寐'}<={w['headword'] for w in candidates if w['entry_id'] in published}
    matches=rpc('lookup_text',q='磯寐、磯松、板敷、板倉、徒言。',max_candidates=5)['matches']
    assert {'磯寐','磯松','板敷','板倉','徒言'}<={
        m['surface'] for m in matches if any(c['entry_id'] in published for c in m['candidates'])}
    matches=rpc('lookup_text',q='一庫炭、一花草、一言。',max_candidates=5)['matches']
    for word,reading,count in [('一庫炭','いちくらずみ',1),('一花草','いちげさう',3),('一言','いちごん',1)]:
        key,={c['entry_id'] for m in matches if m['surface']==word for c in m['candidates']
              if c['entry_id'] in published and c['reading']==reading}
        detail=rpc('get_entry',entry_id=key)
        assert detail['headword']==word and len(detail['senses'])==count
        assert detail['machine_extraction']['citations'][0]['source_url']=='https://dl.ndl.go.jp/pid/992954/1/102'
    words={'一身':'己レノ身ヒトツ。','一心':'心ノヒトスヂナルコト。','一新':'舊キヲ革メテ'}
    matches=rpc('lookup_text',q='。'.join(words),max_candidates=5)['matches']
    found=set()
    for word,quote in words.items():
        key,={c['entry_id'] for m in matches if m['surface']==word for c in m['candidates']
              if c['entry_id'] in published and c['headword']==word and c['reading']=='いつしん'}
        found.add(key)
        detail=rpc('get_entry',entry_id=key)
        assert len(detail['senses'])==1 and detail['senses'][0]['definition_original'].startswith(quote)
        assert detail['machine_extraction']['citations'][0]['source_url']=='https://dl.ndl.go.jp/pid/992954/1/104'
    assert len(found)==3
    prior=rpc('get_entry',entry_id='721276413603788973')
    targets=prior['machine_extraction']['image_correction']['targets']
    assert [(t['headword'],t['part_of_speech']) for t in targets]==[('一致','名'),('いつち','副')]
    readings=rpc('lookup_word',q='いつち',max_candidates=10)['candidates']
    assert {t['id'] for t in targets}<={c['entry_id'] for c in readings if c['entry_id'] in published}
    for target,quote in zip(targets,['ヒトツニナルコト。心ヲ同ジクスルコト。','〔一ノ音便〕第一ニ。最モ。「ー好イ」'],strict=True):
        detail=rpc('get_entry',entry_id=target['id'])
        assert [s['definition_original'] for s in detail['senses']]==[quote]
    prior=rpc('get_entry',entry_id='225668557443806056')
    targets=prior['machine_extraction']['image_correction']['targets']
    assert [(t['headword'],t['part_of_speech']) for t in targets]==[('いと','名'),('最','副')]
    matches=rpc('lookup_text',q='いとあはれなり。いとど。いとふ。',max_candidates=5)['matches']
    choices={m['surface']:m['candidates'] for m in matches if m['surface'] in ('いと','いとど','いとふ')}
    assert choices['いと'][0]['senses'][0]['definition_kind']=='modern'
    assert {t['id'] for t in targets} <= {c['entry_id'] for c in choices['いと'][:3]}
    for word,head,quote in [('いと','最','至リテ。甚ク。最モ。極メテ。'),
                            ('いと','絲','繭、綿、麻等ニテ'),('いと','いと','小兒ノ稱。'),
                            ('いとど','いとど','彌甚シク。マスマス。'),('いとふ','厭','惡ミ嫌フ。')]:
        assert any(c['entry_id'] in published and c['headword']==head and
                   any(quote in s['definition'] and s['citations'][0]['source_url']=='https://dl.ndl.go.jp/pid/992954/1/106'
                       for s in c['senses']) for c in choices[word]),(word,head)
    matches=rpc('lookup_text',q='一手。一朝。',max_candidates=5)['matches']
    for word,reading in [('一手','いつて'),('一朝','いつてう')]:
        key,={c['entry_id'] for m in matches if m['surface']==word for c in m['candidates']
              if c['entry_id'] in published and c['reading']==reading}
        detail=rpc('get_entry',entry_id=key)
        assert detail['headword']==word
        assert detail['machine_extraction']['citations'][0]['source_url']=='https://dl.ndl.go.jp/pid/992954/1/105'
    for old,word,second in [('659556227719504073','一紙','同ジ紙。'),('980905604791301718','一周','全一年。')]:
        detail=rpc('get_entry',entry_id=old)
        assert detail['headword']==word and detail['id'] in published
        assert len(detail['senses'])==2 and detail['senses'][1]['definition_original'].startswith(second)
        assert detail['machine_extraction']['image_correction']['transfer']['box']==292
    expected={'いぢらし':'傷ハシ。カハイサウナリ。','市人':'市ニ物賣ル人。',
              '一文錢':'錢ノ一文ニ當ルモノ。','一文不通':'一字モ讀ミ得ズ。',
              '一覽':'ヒトワタリ見ルコト。','一理':'ヒトツノ道理。'}
    matches=rpc('lookup_text',q='。'.join(expected),max_candidates=5)['matches']
    for word,quote in expected.items():
        key,={c['entry_id'] for m in matches if m['surface']==word for c in m['candidates']
              if c['entry_id'] in published and c['headword']==word}
        detail=rpc('get_entry',entry_id=key)
        assert any(quote in s['definition_original'] for s in detail['senses'])
        assert detail['machine_extraction']['citations'][0]['source_url']=='https://dl.ndl.go.jp/pid/992954/1/103'
    for q,head in [('板ヲ壁トシテ','板倉'),('伊豆ノ海邊','磯松'),('磯邊ニ宿リテ','磯寐')]:
        results=rpc('search_entries',q=q,query_mode='literal',source_ids=['992954'])
        assert head in [r['headword'] for r in results if r['id'] in published]
    for q,head in [('いはひのぬし','齋主'),('いはひのつゑ','祝杖')]:
        result=rpc('lookup_word',q=q,max_candidates=5)
        assert any(c['headword']==head and c['entry_id'] in published for c in result['candidates'])
    assert not any(c['entry_id'] in published for c in rpc('lookup_word',q='杖杖',max_candidates=5)['candidates'])
    for key,item in published.items():
        if item['source']=='863016' and item['headword'] in {'齋鏡','齋宮','祝杖','祝絲','家人','齋殿'}:
            old=rpc('get_entry',entry_id=key)['machine_extraction']
            assert old['previous_ocr_senses'] and old['previous_ocr_text']
            assert old['image_correction']['previous_id']==key
    for reading,homographs in [
            ('いぬる',{'520212089024484040':('GENKAI:002833','寢ヌ、ヲ見ヨ。'),
                 '105011298312867177':('GENKAI:002834','往ヌ、ヲ見ヨ。')}),
            ('いびる',{'512316612112420638':('GENKAI:003018','虐グ。サイナム。苛責'),
                      '1009352505091569692':('GENKAI:003019','炙リ燒ク。炙')})]:
        word=rpc('lookup_word',q=reading,max_candidates=5)['candidates']
        text=rpc('lookup_text',q=reading+'。命。岩根草。',max_candidates=5)['matches']
        match,=[m for m in text if m['surface']==reading]
        for key,(index,quote) in homographs.items():
            assert key in published
            for candidates in (word,match['candidates']):
                item,=[c for c in candidates if c['entry_id']==key]
                assert [s['definition'] for s in item['senses']]==[quote]
            extraction=rpc('get_entry',entry_id=key)['machine_extraction']
            binding=extraction['index_binding']
            assert binding['policy']=='same_tier_image_order_pair_v1' and binding['entry_id']==index
            part,=[p for p in binding['ordered_pair']['parts'] if p['index_id']==index]
            assert part['boxes']==extraction['image_reference']['ocr_boxes']
            assert part['quote_sha256']==digest(extraction['raw_text'].encode())
    verify_iu(published)
    report=dict(entries=len(published),senses=sum(r['senses'] for r in published.values()),checked=published)
    Path('docs/evidence/lx-publication-verified.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(report['entries'],'entries,',report['senses'],'senses verified')


if __name__=='__main__':
    main()
