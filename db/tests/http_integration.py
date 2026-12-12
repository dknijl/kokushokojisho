"""Run only in scripts/integration.py's disposable database, never production."""
import copy
import json
import os
import time
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch
from kokusho_etl.database import connect, stage_run, validate_run, export_review, import_review
from kokusho_etl.storage import digest,canonical
from kokusho_etl.parsers import parse_layout,extract_genkai
from kokusho_etl.publishing import publish,rollback

URL=os.environ['TEST_API_URL']
if 'kokusho_test_' not in os.environ['DATABASE_URL']:
    raise SystemExit('Disposable test database required')


def rpc(name,body):
    request=urllib.request.Request(URL+'/rpc/'+name,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(request,timeout=6) as response:return response.status,json.load(response)
    except urllib.error.HTTPError as error:
        return error.code,json.load(error)


for attempt in range(30):
    try:
        if rpc('get_release_info',{})[0]==200:break
    except OSError:pass
    time.sleep(.2)
else:raise SystemExit('PostgREST did not become ready')


class HttpTests(unittest.TestCase):
    def test_lookup_contract_and_limits(self):
        for name,body,key in [('lookup_word',{'q':'UNREGISTERED'},'candidates'),
                              ('lookup_at',{'q':'𠮷いとをかしき','position':3},'candidates'),
                              ('lookup_text',{'q':'未収録'},'matches')]:
            status,value=rpc(name,body)
            self.assertEqual(status,200);self.assertIsInstance(value,dict)
            self.assertEqual(value['api_version'],'1');self.assertIsInstance(value[key],list)
        cases=[('lookup_word',{'q':None}),('lookup_word',{'q':'x'*65}),
               ('lookup_at',{'q':'a','position':-1}),('lookup_at',{'q':'a','position':1}),
               ('lookup_text',{'q':'a','max_candidates':6}),('lookup_text',{'q':'a'*1025}),
               ('lookup_batch',{'items':[{'key':'a','q':'x'},{'key':'a','q':'y'}]}),
               ('lookup_batch',{'items':[{'key':'a','q':'x','position':None}]}),
               ('lookup_batch',{'items':[{'key':'a','q':'x','position':1.2}]}),
               ('lookup_batch',{'items':None})]
        for name,body in cases:
            with self.subTest(name=name,body=body):self.assertEqual(rpc(name,body)[0],400)

    def test_query_sets_and_bigint(self):
        for q,count in [('A B',1),('A OR B',3),('A -B',1),('笔衟',1),('"A B"',1)]:
            status,rows=rpc('search_entries',{'q':q})
            self.assertEqual(status,200,(q,rows));self.assertEqual(len(rows),count,q)
            self.assertTrue(all(isinstance(r['id'],str) for r in rows))
        self.assertEqual(rpc('search_entries',{'q':'笔衟'})[1][0]['id'],'9007199254740993')
        self.assertEqual(rpc('search_entries',{'q':'A OR B','query_mode':'literal'})[1],[])

    def test_invalid_inputs_are_400(self):
        cases=[{'q':None},{'q':''},{'q':' '*10},{'q':'x'*513},{'q':'A','page_offset':-1},
               {'q':'A','page_size':0},{'q':'A','page_size':101},{'q':'A','query_mode':None},
               {'q':'"unterminated'},{'q':'(A'},{'q':'A OR'},{'q':'A \\'},{'q':'*D+'},{'q':'A','page_offset':5001}]
        for body in cases:
            with self.subTest(body=body):self.assertEqual(rpc('search_entries',body)[0],400)

    def test_injection_and_private_schema(self):
        status,_=rpc('search_entries',{'q':"'; DROP TABLE dict.senses; --",'query_mode':'literal'})
        self.assertEqual(status,200)
        request=urllib.request.Request(URL+'/source_assets',headers={'Accept-Profile':'ingest'})
        with self.assertRaises(urllib.error.HTTPError) as context:urllib.request.urlopen(request)
        self.assertEqual(context.exception.code,406)
        self.assertEqual(rpc('pgroonga_command',{'command':'status'})[0],404)

    def test_timeout_is_effective_over_http(self):
        self.assertEqual(rpc('test_setting',{}),(200,'2s'))
        started=time.monotonic();status,error=rpc('test_timeout',{})
        self.assertEqual(error['code'],'57014');self.assertGreaterEqual(status,400)
        self.assertLess(time.monotonic()-started,2.9)

    def test_pagination_sentinel(self):
        status,rows=rpc('search_entries',{'q':'ページング','page_size':50})
        self.assertEqual(status,200);self.assertEqual(len(rows),51)
        status,tail=rpc('search_entries',{'q':'ページング','page_size':100})
        self.assertEqual(len(tail),101)
        again=rpc('search_entries',{'q':'ページング','page_size':50})[1]
        self.assertEqual([r['id'] for r in rows],[r['id'] for r in again])


class PublicationTests(unittest.TestCase):
    def test_review_replay_publish_recovery_and_rollback(self):
        source={'provider':'ndl','external_id':'992954','title':'SYNTHETIC TEST ONLY','author':'TEST',
                'edition_label':'TEST FIXTURE','rights':'PDM','rights_url':'https://lab.ndl.go.jp/service/tsugidigi/',
                'source_url':'https://dl.ndl.go.jp/pid/992954','catalog_url':'https://ndlsearch.ndl.go.jp/books/R100000039-I992954',
                'iiif_manifest_url':'https://dl.ndl.go.jp/api/iiif/992954/manifest.json','rights_status':'approved',
                'rights_review':{'reviewer':'TEST ONLY','checked_at':'2026-12-11','evidence_url':'https://lab.ndl.go.jp/service/tsugidigi/',
                                'display':True,'transform':True,'redistribute':True}}
        xml='''<OCRDATASET><PAGE WIDTH="1000" HEIGHT="1000"><LINE X="800" Y="200" WIDTH="20" HEIGHT="100" STRING="あく(名) 試験用の原文。"/><LINE X="760" Y="200" WIDTH="20" HEIGHT="100" STRING="あけ(名) 次の試験。"/></PAGE></OCRDATASET>'''.encode()
        page=parse_layout(xml,'fixture_1',1,'https://dl.ndl.go.jp/api/iiif/992954/canvas/1')
        candidates=extract_genkai([page])
        run={'id':'test-run','source':source,'asset_hash':'a'*64,'acquired_at':'2026-12-11T00:00:00Z',
             'parser_version':'fixture','parameters':{'pages':[1]},'pages':[page],'candidates':candidates}
        stage_run(run);stage_run(run)
        self.assertEqual(validate_run('test-run')['errors'],[])
        with self.assertRaises(ValueError):publish('test-run')
        record=export_review('test-run')[0]
        record.update(decision='approved',reviewer='TEST REVIEWER — NOT REAL DATA',reason='Synthetic integration test')
        record['payload'].update(requires_review=False,ocr_status='human_verified')
        record['payload']['senses'][0]['definition_modern']='試験専用の説明一'
        import_review([record]);import_review([record])
        with connect() as conn:
            self.assertEqual(conn.execute("SELECT count(*) AS n FROM dict.revisions").fetchone()['n'],1)
            stable=conn.execute('SELECT id FROM dict.lexemes').fetchone()['id']
        # No fabricated quality approval is written to disk. The isolated test
        # supplies the external human-review dependency explicitly.
        with self.assertRaises(ValueError):publish('test-run')
        quality={'asset_hash':'a'*64,'gold_pages':30,'reviewed_senses':200,'cer':.2,'reviewer':'TEST'}
        with patch('kokusho_etl.publishing.check_quality',return_value=quality),patch('kokusho_etl.publishing.source_config',return_value=source):
            preview=publish('test-run',True)
            self.assertEqual(preview['new_entries'],1)
            first=publish('test-run')['version']
            self.assertEqual(publish('test-run')['version'],first)
            detail=rpc('get_entry',{'entry_id':str(stable)})[1]
            self.assertEqual(detail['senses'][0]['definition_modern'],'試験専用の説明一')
            self.assertEqual(detail['senses'][0]['citations'][0]['quote'],'あく(名) 試験用の原文。')
            second_review=export_review('test-run')[0]
            second_review.update(decision='approved',reviewer=record['reviewer'],reason='Correct synthetic explanation')
            second_review['payload']['senses'][0]['definition_modern']='試験専用の説明二'
            import_review([second_review])
            with self.assertRaises(ValueError):import_review([record])
            second=publish('test-run')['version'];self.assertNotEqual(first,second)
            rollback(first)
            self.assertEqual(rpc('get_entry',{'entry_id':str(stable)})[1]['senses'][0]['definition_modern'],'試験専用の説明一')
            with connect() as conn:
                self.assertEqual(conn.execute('SELECT id FROM dict.lexemes').fetchone()['id'],stable)
            with patch('kokusho_etl.publishing.switch_snapshot',side_effect=RuntimeError('injected transaction failure')):
                with self.assertRaises(RuntimeError):publish('test-run')
            self.assertEqual(rpc('get_release_info',{})[1]['version'],first)


unittest.main(verbosity=2)
