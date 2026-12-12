"""Retained NDL text, explicit example responses and a disposable DB only."""
import json
import os
import tempfile
import urllib.request
from pathlib import Path

from langextract.core.types import ScoredOutput
from kokusho_etl.langextract.config import Settings
from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.early import excluded_pages
from kokusho_etl.langextract.importer import import_run
from kokusho_etl.langextract.runtime import execute, plan_run, visualize
from kokusho_etl.ocr import load_ocr

assert all('/kokusho_test_' in os.environ[k] for k in ('DATABASE_URL','PUBLISH_DATABASE_URL'))
settings = Settings('openai','FIXTURE-ONLY',api_key='fixture',requests_per_minute=60000)


def rpc(name, **args):
    req = urllib.request.Request(os.environ['TEST_API_URL']+'/rpc/'+name,data=json.dumps(args).encode(),
                                 headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=15) as response:
        return json.load(response)


def fixture(extractions):
    answer = {'extractions':[{'entry':x['extraction_text'],'entry_attributes':x['attributes']}
                             for x in extractions]}
    class Provider:
        def infer(self, prompts, **kwargs):
            for _ in prompts:
                yield [ScoredOutput(score=1,output=json.dumps(answer,ensure_ascii=False))]
    return lambda settings,report: Provider()


def check_example(profile, example, root):
    pages=source_pages(profile,[example['page']])
    run=plan_run(profile,pages,settings)
    rows=example['extractions']
    result=execute(run,settings,root=root,provider_factory=fixture(rows))
    assert result['entries']==len(rows), result
    assert visualize(run['id'],root)['chunks']==1
    report=import_run(run['id'],root=root,publish=True)
    assert not report['errors'] and report['new_entries']==len(rows),report
    assert import_run(run['id'],root=root,publish=True)['replayed']
    found=set()
    for key in report['entry_ids']:
        d=rpc('get_entry',entry_id=key)
        found.add(d['headword'])
        assert d['senses']==[] and d['machine_extraction']['definition_status']=='not_extracted'
        c=d['machine_extraction']['citations'][0]
        assert c['source_url']==example['source_url'] and c['bbox'] and c['volume']==profile['volume']
        assert pages[0]['raw_text'][c['span_start']:c['span_end']]==c['quote']
        assert key in {r['id'] for r in rpc('search_entries',q=d['headword'],query_mode='literal')}
        assert key in {r['entry_id'] for r in rpc('lookup_word',q=d['reading'] or d['headword'])['candidates']}
    assert found=={r['attributes']['headword'] for r in rows}
    return len(rows)


with tempfile.TemporaryDirectory() as tmp:
    count=0
    for dictionary,volume,n,excluded in [('iroha','上',85,21),('iroha','中',97,16),
                                         ('iroha','下',108,21),('setsuyo','本文',115,0)]:
        profile=load_profile(dictionary,volume)
        eligible=source_pages(profile)
        blocked=excluded_pages(profile,None)
        assert len(eligible)==n and len(blocked)==excluded
        assert blocked.isdisjoint({p['page'] for p in eligible})
        if blocked:
            try:
                source_pages(profile,[min(blocked)])
            except ValueError as e:
                assert 'transcription' in str(e)
            else:
                raise AssertionError('An already transcribed page reached LX')
        load_ocr(eligible[0]['source'])
        for example in profile['examples']:
            count+=check_example(profile,example,Path(tmp))
    assert count==9
    print('Iroha and Setsuyo fixture responses: 9 exact entries, 58 covered pages excluded, disposable DB only.')
