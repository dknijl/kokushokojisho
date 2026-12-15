"""Run only in scripts/integration.py's disposable database, never production."""
import copy
import json
import os
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch
from psycopg.types.json import Jsonb
from kokusho_etl.database import connect, stage_run, validate_run, export_review, import_review
from kokusho_etl.krm import build_entries, public_entry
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
    def test_anonymous_transactions_are_read_only(self):
        self.assertEqual(rpc('test_read_only', {}), (200, ['kokusho_anon', 'on']))
        # The harmless VOLATILE fixture must be rejected before it can return 1.
        status, error = rpc('test_write_mode', {})
        self.assertEqual(status, 405, error)
        self.assertEqual(error['code'], '25006')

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


class KrmPageTests(unittest.TestCase):
    """Two rows from Zenodo 22164768, exercised through the normal TSV join."""
    url = 'https://dl.ndl.go.jp/pid/2586891/1/6'

    def setUp(self):
        tables = json.loads(Path('etl/tests/fixtures/krm-f00001.json').read_text())['tables']
        tables['krm_main.tsv'].append({
            **tables['krm_main.tsv'][0], 'entry_id':'F00002', 'hanzi_id':'S00002',
            'kazama_location':'K01001331', 'tenri_location':'Ta023331',
            'hanzi_entry':'一／人', 'original_entry':'〇／〇', 'definition':'ヒトリ（LH_）',
        })
        entries, errors = build_entries(tables)
        self.assertEqual(errors, [])
        artifact = json.loads(Path('docs/evidence/krm-full-comparison.json').read_text())['artifact']
        canvases = {('2586891',6):'https://dl.ndl.go.jp/api/iiif/2586891/canvas/6'}
        self.docs = {e['entry_id']:public_entry(e, canvases, artifact) for e in entries}
        with connect(publisher=True) as conn:
            for key, doc in self.docs.items():
                conn.execute("""INSERT INTO published.entry_documents VALUES
                    (%s,%s,NULL,NULL,%s,'KRM',%s,%s,1)""",
                    (doc['id'], doc['headword'], [key], key, key))
                conn.execute('INSERT INTO published.entry_details VALUES (%s,%s)', (doc['id'], Jsonb(doc)))
                conn.execute("""INSERT INTO published.lookup_forms(lexeme_id,surface,match_key,form_type)
                    VALUES (%s,%s,published.word_key(%s),'source_entry_id')""", (doc['id'],key,key))
        self.addCleanup(self.remove_entries)

    def remove_entries(self):
        with connect(publisher=True) as conn:
            for doc in self.docs.values():
                conn.execute('DELETE FROM published.entry_documents WHERE lexeme_id=%s', (doc['id'],))

    def check_links(self, key, expected):
        doc = self.docs[key]
        status, rows = rpc('search_entries', {'q':key, 'query_mode':'literal', 'source_ids':['2586891']})
        self.assertEqual(status, 200)
        self.assertEqual([(r['id'],r['headword'],r.get('ndl_page_url')) for r in rows],
                         [(doc['id'],doc['headword'],expected)])
        status, result = rpc('lookup_word', {'q':key})
        self.assertEqual(status, 200)
        self.assertEqual([(r['entry_id'],r['headword'],r.get('ndl_page_url')) for r in result['candidates']],
                         [(doc['id'],doc['headword'],expected)])

    def test_shared_frame_preserves_two_ids(self):
        self.assertNotEqual(self.docs['F00001']['id'], self.docs['F00002']['id'])
        for key in self.docs:
            self.check_links(key, self.url)
        status, rows = rpc('search_entries', {'q':'F00001 OR F00002'})
        self.assertEqual(status, 200)
        self.assertCountEqual([(r['headword'], r['ndl_page_url']) for r in rows],
                              [('人', self.url), ('一／人', self.url)])
        self.assertIsNone(rpc('search_entries', {'q':'筆道'})[1][0].get('ndl_page_url'))

    def test_position_text_and_batch_candidates(self):
        self.assertEqual(rpc('lookup_at', {'q':'F00001', 'position':2})[1]
                         ['candidates'][0]['ndl_page_url'], self.url)
        self.assertEqual(rpc('lookup_text', {'q':'F00002'})[1]
                         ['matches'][0]['candidates'][0]['ndl_page_url'], self.url)
        items = [{'key':key, 'q':key} for key in self.docs]
        status, batch = rpc('lookup_batch', {'items':items})
        self.assertEqual(status, 200)
        self.assertEqual([item['candidates'][0]['ndl_page_url'] for item in batch['results']],
                         [self.url, self.url])

    def test_unresolved_pages_keep_search_hits(self):
        for field, value in [
            ('transcription,version','1.2.24'),
            ('artifact_id','another-release'),
            ('transcription,entry_id',None),
            ('senses,0,citations,0,transcription_location,entry_id','F00002'),
            ('senses,0,citations,0,transcription_location,kazama_location',None),
            ('senses,0,citations,0,source_url',None),
        ]:
            with self.subTest(field=field), connect(publisher=True) as conn:
                doc = self.docs['F00001']
                conn.execute('UPDATE published.entry_details SET detail=jsonb_set(%s,%s,%s) WHERE lexeme_id=%s',
                             (Jsonb(doc),field.split(','),Jsonb(value),doc['id']))
                conn.commit()
                self.check_links('F00001', None)

    def test_conflicting_kazama_page_suppresses_both_links(self):
        doc = copy.deepcopy(self.docs['F00002'])
        citation = doc['senses'][0]['citations'][0]
        citation.update(page=7,source_url=self.url[:-1]+'7',canvas_id=citation['canvas_id'][:-1]+'7')
        with connect(publisher=True) as conn:
            conn.execute('UPDATE published.entry_details SET detail=%s WHERE lexeme_id=%s',
                         (Jsonb(doc),doc['id']))
        for key in self.docs:
            self.check_links(key, None)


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
