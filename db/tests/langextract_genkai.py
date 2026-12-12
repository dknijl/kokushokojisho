"""Pinned TSV + retained OCR + explicit response fixtures, disposable DB only."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch

from langextract.core.types import ScoredOutput
from psycopg.errors import CheckViolation
from psycopg.types.json import Jsonb
from kokusho_etl.database import connect
from kokusho_etl.genkai_index import LOCK, index_detail, LICENSE, URL, CREDIT
from kokusho_etl.langextract.config import Settings
from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.genkai_binding import load_catalog
from kokusho_etl.langextract.importer import import_run
from kokusho_etl.langextract.runtime import execute, plan_run
from kokusho_etl.ocr import load_ocr

assert '/kokusho_test_' in os.environ['DATABASE_URL']
assert '/kokusho_test_' in os.environ['PUBLISH_DATABASE_URL']
profile=load_profile('genkai','1-4');pages=source_pages(profile,[97]);catalog=load_catalog(profile)
selected=[e for e in catalog['entries'] if e['key'] in {'GENKAI:001979','GENKAI:001984','GENKAI:002015'}]
lock=json.loads(LOCK.read_bytes());text=(Path('data/raw/objects')/catalog['sha256']).read_bytes().decode('utf-8')
original={e['key']:index_detail(e,pages[0]['iiif_canvas_id'],text,'fixture-index-publication') for e in selected}
assert all(original[e['key']]['headword_index']['citations'][0]['quote']==e['raw_tsv'] for e in selected)
load_ocr(pages[0]['source'])
with connect(publisher=True) as conn:
    for d in original.values():
        forms=[f['text'] for f in d['forms']]
        conn.execute('''INSERT INTO published.entry_documents VALUES(%s,%s,%s,%s,%s,'見出し索引・語義未照合',%s,%s,1)''',
                     (int(d['id']),d['headword'],d['reading'],d['part_of_speech'],forms,' '.join(forms),d['reading']))
        conn.execute('INSERT INTO published.entry_details VALUES(%s,%s)',(int(d['id']),Jsonb(d)))
        for f in d['forms']:
            conn.execute('''INSERT INTO published.lookup_forms VALUES(%s,%s,published.word_key(%s),%s,NULL,'{}') ON CONFLICT DO NOTHING''',
                         (int(d['id']),f['text'],f['text'],f['type']))
    card=conn.execute("SELECT detail FROM published.ocr_sources WHERE id='992954'").fetchone()['detail']
    card.update(entry_count=3,modern_entry_count=0,quality=None,index_entry_count=3,index_only_count=3,index_linked_count=0,
                provider='ninjal',rights=LICENSE,dataset_url=URL,catalog_url=URL,attribution=CREDIT)
    conn.execute('INSERT INTO published.sources VALUES(992954,%s)',(Jsonb(card),))

answer={'extractions':[{'entry':x['extraction_text'],'entry_attributes':x['attributes']}
                       for e in profile['examples'] for x in e['extractions']]}
settings=Settings('openai','EXPLICIT-GENKAI-FIXTURE-NOT-A-REAL-MODEL',api_key='fixture',requests_per_minute=60000)
def provider(settings,report):
    class Model:
        def infer(self,prompts,**kwargs):
            for prompt in prompts:
                yield [ScoredOutput(score=1,output=json.dumps(answer,ensure_ascii=False))]
    return Model()

def rpc(name,body):
    req=urllib.request.Request(os.environ['TEST_API_URL']+'/rpc/'+name,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=10) as response:return json.load(response)

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);run=plan_run(profile,pages,settings)
    assert execute(run,settings,root=root,provider_factory=provider)['entries']==3
    workspace=root/'cli-workspace';(workspace/'data'/'processed').mkdir(parents=True)
    (workspace/'data'/'processed'/'langextract').symlink_to(root)
    for name in ('raw','editorial','sources.yml','genkai-index-202510.json'):
        (workspace/'data'/name).symlink_to((Path('data')/name).resolve())
    (workspace/'config').symlink_to(Path('config').resolve())
    preview=import_run(run['id'],root=root,publish=True,dry_run=True)
    assert preview['new_entries']==0 and preview['bound_entries']==2,preview
    assert [e['reason'] for e in preview['errors']]==['index_match_not_unique']
    with patch('kokusho_etl.langextract.publication.write_publication',side_effect=RuntimeError('rollback fixture')):
        try:import_run(run['id'],root=root,publish=True)
        except RuntimeError:pass
        else:raise AssertionError('Publication rollback did not propagate')
    assert rpc('get_entry',{'entry_id':original['GENKAI:001979']['id']})['senses']==[]
    cli=subprocess.run([sys.executable,'-m','kokusho_etl','lx','import','--run',run['id'],'--publish'],
                       cwd=workspace,text=True,capture_output=True,check=True)
    release=json.loads(cli.stdout)
    assert release['entries']==2 and release['new_entries']==0 and len(release['errors'])==1
    assert import_run(run['id'],root=root,publish=True)['replayed']
    for key in ('GENKAI:001979','GENKAI:002015'):
        before=original[key];d=rpc('get_entry',{'entry_id':before['id'],'q':'異存'})
        assert d['id']==before['id'] and d['headword_index']['fields']==before['headword_index']['fields']
        assert d['original_text']==before['original_text'] and d['headword_index']['license']==before['headword_index']['license']
        assert d['headword_index']['definition_status']=='linked_ocr'
        assert d['machine_extraction']['index_binding']['entry_id']==key
        assert d['machine_extraction']['index_binding']['tsv_sha256']==catalog['sha256']
        assert d['senses'] and all(s['definition_modern']=='' for s in d['senses'])
        for s in d['senses']:
            for c in s['citations']:
                assert pages[0]['raw_text'][c['span_start']:c['span_end']]==c['quote']
                assert c['source_url']=='https://dl.ndl.go.jp/pid/992954/1/97' and c['rights']['label']=='PDM'
        lookup=rpc('lookup_word',{'q':key})['candidates']
        assert len(lookup)==1 and lookup[0]['entry_id']==before['id'] and lookup[0]['senses']
    missing=rpc('get_entry',{'entry_id':original['GENKAI:001984']['id']})
    assert missing['reading']=='いこく' and missing['senses']==[] and 'machine_extraction' not in missing
    found=rpc('search_entries',{'q':'異存','query_mode':'literal'})
    assert any(d['id']==original['GENKAI:001979']['id'] and '異存' in d['summary'] for d in found)
    d=rpc('get_entry',{'entry_id':original['GENKAI:001979']['id'],'q':'異存'})
    assert len(d['senses'])==2 and d['senses'][0]['original_highlights']
    assert any(c['entry_id']==original['GENKAI:002015']['id'] for c in rpc('lookup_word',{'q':'いさな'})['candidates'])
    assert rpc('lookup_text',{'q':'いさなを読む'})['matches'][0]['candidates'][0]['senses']
    with connect(publisher=True) as conn:
        current=conn.execute('SELECT detail FROM published.sources WHERE id=992954').fetchone()['detail']
        assert current['entry_count']==3 and current['index_linked_count']==2 and current['index_only_count']==1
        assert current['langextract_bound_index_count']==2
        assert current['rights']==LICENSE and current['attribution']==CREDIT
    # Simulate the old index-only publisher transaction: its preceding search
    # update must roll back when replacing the new evidence is rejected.
    before=original['GENKAI:001979']
    try:
        with connect(publisher=True) as conn:
            conn.execute("UPDATE published.entry_documents SET summary='would erase new meaning' WHERE lexeme_id=%s",(int(before['id']),))
            conn.execute('UPDATE published.entry_details SET detail=%s WHERE lexeme_id=%s',(Jsonb(before),int(before['id'])))
    except CheckViolation:pass
    else:raise AssertionError('Old index-only replay erased bound extraction')
    assert any('異存' in x['summary'] for x in rpc('search_entries',{'q':'異存','query_mode':'literal'}))
    assert rpc('get_entry',{'entry_id':before['id']})['machine_extraction']
    # All-held runs leave a durable report but no empty publication release.
    answer['extractions']=[x for x in answer['extractions'] if x['entry_attributes']['headword']=='異國']
    held_settings=replace(settings,model='EXPLICIT-HELD-FIXTURE')
    held_run=plan_run(profile,pages,held_settings)
    execute(held_run,held_settings,root=root,provider_factory=provider)
    held=import_run(held_run['id'],root=root,publish=True)
    assert held['status']=='publication_held' and not held['database_written']
    saved=json.loads(Path(held['report_path']).read_bytes())
    assert saved['errors'][0]['reason']=='index_match_not_unique'
    with connect(publisher=True) as conn:
        assert not conn.execute('SELECT 1 FROM published.provisional_releases WHERE source_id=%s',('lx:'+held['import_id'],)).fetchone()
        assert conn.execute('SELECT detail FROM published.sources WHERE id=992954').fetchone()['detail']==current

Path('docs/evidence/langextract-genkai-binding.json').write_text(json.dumps({
    'status':'passed','scope':'real pinned NINJAL TSV + real NDL OCR; explicit fixture responses in isolated DB/API only',
    'model_called':False,'public_index_entries':3,'bound_entries':2,'added_entries':0,'held_reading_mismatch':1,
    'checks':['stable public IDs','individual original meanings','exact field positions','TSV and license preserved',
              'lookup/search/reader RPC','dry run/replay/rollback','old publisher rollback'],
    'real_model_quality':'not_evaluated'},ensure_ascii=False,indent=2)+'\n')
print('Genkai TSV/OCR fixture pipeline: 2 existing IDs enriched, 1 reading mismatch held, no duplicate entries; isolated DB only.')
