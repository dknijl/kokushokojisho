"""Public identity and evidence contracts; no model-quality claim."""
import copy
import unittest
from test_langextract_import import entry
from kokusho_etl.langextract.importer import evidence_record
from kokusho_etl.langextract.publication import public_detail, publication_plan, reading_key
from kokusho_etl.langextract.corpus import load_profile


def snapshot(record):
    return {'id':'a'*64,'pages':[{'source_id':'863016','page':50,'input_sha256':'b'*64,
        'raw_text':'序'*10+record['raw_text']+'次', 'source':{
        'title':'辞林','edition_label':'1907','rights':'PDM','rights_url':'https://dl.ndl.go.jp/ja/iiif.html',
        'iiif_manifest_url':'https://dl.ndl.go.jp/api/iiif/863016/manifest.json'}}],
        'parameters':{'run_id':'c'*64,'langextract_version':'1.7.2','profile':{'version':'test','dictionary':'jirin'},
                      'settings':{'provider':'openai','model':'fixture'},'statistics':{'model_versions':[]}}}


class PublicationTests(unittest.TestCase):
    def test_genkai_cannot_publish_new_duplicates_before_index_alignment(self):
        record=evidence_record(entry()); plan=snapshot(record)
        plan['parameters']['profile']=load_profile('genkai')
        accepted,errors=publication_plan([record],[],plan)
        self.assertEqual(accepted,[])
        self.assertEqual(errors[0]['reason'],'structured_index_alignment_required')

    def test_search_forms_remove_only_attested_jirin_kana_separators(self):
        self.assertEqual(reading_key('いで-まし','jirin'),'いでまし')
        self.assertEqual(reading_key('すーぱー','jirin'),'すーぱー')
        self.assertEqual(reading_key('いで-まし','unknown'),'いで-まし')
        self.assertEqual(reading_key('漢-字','jirin'),'漢-字')
        record=evidence_record(entry());detail=public_detail(record,snapshot(record))
        alias=next(f for f in detail['forms'] if f['text']=='いでまし')
        self.assertEqual(alias['derivation']['original'],'いで-まし')
        self.assertEqual(detail['reading'],'いで-まし')
    def test_multiple_fields_keep_exact_citations_and_no_generated_meaning(self):
        record=evidence_record(entry()); detail=public_detail(record,snapshot(record))
        self.assertEqual(detail['senses'][0]['definition_original'],'天皇のみゆき。')
        self.assertEqual(detail['senses'][0]['definition_modern'],'')
        reading=next(f for f in detail['machine_extraction']['fields'] if f['name']=='reading')['values'][0]
        self.assertEqual(reading['citations'][0]['quote'],'いで-まし')
        self.assertEqual(reading['citations'][0]['span_start'],10)
        self.assertEqual(reading['citations'][0]['canvas_id'],'https://dl.ndl.go.jp/api/iiif/863016/canvas/50')

    def test_existing_gloss_id_and_forms_survive_exact_binding(self):
        record=evidence_record(entry()); plan=snapshot(record); old=public_detail(record,plan)
        old.pop('machine_extraction');old['id']='77';old['extraction_id']='older-parser-key'
        old['senses'][0]['definition_modern']='天皇のお出まし。'
        old['forms'].append({'text':'existing-form','type':'inflected','conjugation':'preserved'})
        before=copy.deepcopy(old)
        items,errors=publication_plan([record],[old],plan)
        self.assertEqual(errors,[]);self.assertTrue(items[0]['bound'])
        detail=items[0]['detail']
        self.assertEqual(detail['id'],'77');self.assertEqual(detail['senses'],old['senses'])
        self.assertEqual(detail['forms'],old['forms']);self.assertEqual(old,before)

    def test_overlapping_or_ambiguous_source_cannot_create_duplicate_entry(self):
        record=evidence_record(entry());plan=snapshot(record);old=public_detail(record,plan)
        old.pop('machine_extraction');old['id']='77'
        for existing in ([{**old,'original_text':old['original_text']+'別項目'}], [old,{**old,'id':'78'}]):
            accepted,errors=publication_plan([record],existing,plan)
            self.assertEqual(accepted,[]);self.assertEqual(errors[0]['reason'],'existing_publication_conflict')

    def test_index_and_transcription_cannot_be_silently_rebound(self):
        record=evidence_record(entry());plan=snapshot(record);old=public_detail(record,plan)
        old.pop('machine_extraction');old['headword_index']={'citations':[]}
        accepted,errors=publication_plan([record],[old],plan)
        self.assertFalse(accepted);self.assertTrue(errors)

    def test_empty_definition_is_explicit_and_replay_keeps_the_identity(self):
        raw=entry();raw['fields']['definition']=[];record=evidence_record(raw);plan=snapshot(record)
        items,errors=publication_plan([record],[],plan);detail=items[0]['detail']
        self.assertFalse(errors);self.assertEqual(detail['senses'],[])
        self.assertEqual(detail['machine_extraction']['definition_status'],'not_extracted')
        replay,errors=publication_plan([record],[detail],plan)
        self.assertFalse(errors);self.assertTrue(replay[0]['bound']);self.assertEqual(replay[0]['detail'],detail)

class ImageCorrectionTests(unittest.TestCase):
    def setUp(self):
        from kokusho_etl.storage import digest, canonical
        data=entry()
        text=data['raw_text']
        a=text.index('名')
        span={**data['source_segments'][0],'raw_text':'名','char_start':10+a,'char_end':11+a}
        data['fields']['part_of_speech']=[dict(text='名',source_segments=[span])]
        self.record=evidence_record(data)
        self.plan=snapshot(self.record)
        page=self.plan['pages'][0]
        page['lineage']={'ocr':page['raw_text']}
        old=public_detail(self.record,self.plan)
        old.pop('machine_extraction')
        old.update(id='77',reading='いでまし',forms=[],extraction_id='previous')
        self.old=old
        self.audit=dict(page=50,source_id='863016',items=[dict(previous_id='77',
            previous_sha256=digest(canonical(old)),record_sha256=self.record['record_sha256'],headword='出座')])

    def test_archive_and_replay(self):
        from kokusho_etl.langextract.image_binding import apply_audit
        changed,ids=apply_audit([self.record],[self.old],self.plan,self.audit)
        self.assertEqual(ids,{'77'})
        self.assertEqual(changed[0]['machine_extraction']['previous_ocr_senses'],self.old['senses'])
        self.assertNotIn('machine_extraction',self.old)
        self.assertEqual(apply_audit([self.record],changed,self.plan,self.audit),(changed,set()))

    def test_no_partial_or_changed_records(self):
        from kokusho_etl.langextract.image_binding import apply_audit
        for rows,prior in [([],self.old),([{**self.record,'raw_text':'変更'}],self.old),
                           ([self.record],{**self.old,'publication_status':'reviewed'})]:
            with self.assertRaises(ValueError):
                apply_audit(rows,[prior],self.plan,self.audit)
