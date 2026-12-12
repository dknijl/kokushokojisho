"""Real OCR excerpt and index row; fixtures test binding, not model accuracy."""
import copy
import unittest
from kokusho_etl.langextract.corpus import load_profile, source_spans
from kokusho_etl.langextract.grounding import validate_extraction
from kokusho_etl.langextract.importer import evidence_record
from kokusho_etl.langextract.publication import publication_plan, extracted_senses
from kokusho_etl.storage import digest


def fixture():
    profile = load_profile('genkai'); example = profile['examples'][0]
    text = '柱'*10 + example['text'] + '次の項目'
    page = {'id':'992954_97','source_id':'992954','page':97,'volume':'1-4',
            'raw_text':text,'input_sha256':digest(text.encode()),
            'source_url':example['source_url'],'iiif_canvas_id':'https://dl.ndl.go.jp/api/iiif/992954/canvas/97',
            'image_region':None,'source':{'external_id':'992954','title':'言海','edition_label':'第1–4冊',
            'rights':'PDM','rights_url':'https://creativecommons.org/publicdomain/mark/1.0/',
            'iiif_manifest_url':'https://dl.ndl.go.jp/api/iiif/992954/manifest.json'}}
    e = copy.deepcopy(example['extractions'][0]); e['char_interval']={'start_pos':10,'end_pos':10+len(example['text'])}
    grounded=validate_extraction(e,text)
    window={'segments':[{'page_id':page['id'],'start':0,'end':len(text)}]}
    for value in [grounded]+[v for values in grounded['fields'].values() for v in values]:
        value['source_segments']=source_spans(value['start'],value['end'],window,{page['id']:page})
    record=evidence_record(grounded)
    snapshot={'id':'a'*64,'pages':[page],'parameters':{'run_id':'b'*64,'profile':profile,
        'langextract_version':'1.7.2','settings':{'provider':'openai','model':'fixture-only'},'statistics':{'model_versions':[]}}}
    row={'整理番号':'1979','見出し語':'いけん','見出し語（漢字表記）':'異見','語種':'漢','品詞':'名','位相注記':'',
         '和ノ通用字・和漢通用字':'和漢用','漢ノ通用字':'','底本所在':'0054b',
         '底本画像':example['source_url'],'日国ID':'2002003607d6XSWernPz'}
    index={'key':'GENKAI:001979','page':97,'reading':'いけん','headwords':['異見'],'part_of_speech':'名','row':row,
           'raw_tsv':'retained TSV fixture row'}
    catalog={'version':'202510','sha256':'098b364e463e747ee18cfe7e6f98ab53188741591e957fc2b4f72c76e2c21baa','entries':[index]}
    base={'id':'80000097','headword':'異見','reading':'いけん','part_of_speech':'名','extraction_id':index['key'],
          'artifact_id':'c'*64,'publication_status':'source_index','original_text':'retained TSV fixture row',
          'forms':[{'text':'GENKAI:001979','type':'source_entry_id'},{'text':'いけん','type':'historical_kana'}],
          'senses':[],'examples':[],
          'headword_index':{'entry_id':index['key'],'version':'202510','fields':row,'definition_status':'unlinked',
            'citations':[{'source_id':'992954','page':97,'source_url':example['source_url'],
                          'evidence_kind':'published_headword_index','quote':'retained TSV fixture row'}]}}
    return record,snapshot,catalog,base


class GenkaiBindingTests(unittest.TestCase):
    def test_preserve_old_gloss_only_when_three_image_boxes_prove_split(self):
        from kokusho_etl.langextract.genkai_binding import verified_headword_split
        quotes=['いそね(名)','磯根','磯トイフニ同ジ。']
        spans=[dict(char_start=a,char_end=b) for a,b in [(0,6),(6,8),(8,16)]]
        cites=[dict(page=100,source_id='992954',quote=q,span_start=s['char_start'],span_end=s['char_end'])
               for q,s in zip(quotes,spans,strict=True)]
        raw=''.join(quotes)
        sense=dict(review_status='provisional',ocr_status='uncorrected',extraction_status='machine_extracted',
                   modernization_status='not_created',definition_original=raw[6:],definition_modern='',citations=cites)
        base=dict(headword='磯根',reading='いそね',part_of_speech='名',senses=[sense],
                  publication_status='provisional',original_text=raw)
        record=dict(image_reference=dict(review_status='ai_unreviewed'),
                    fields=dict(headword=[dict(text=quotes[1])],definition=[dict(text=quotes[2])]),
                    source_segments=[dict(page=100,evidence_kind='image_transcription_unreviewed',ocr_ranges=spans)])
        self.assertTrue(verified_headword_split(base,record,{100:raw}))
        for change in [dict(review_status='reviewed'),dict(definition_modern='校訂済み'),
                       dict(citations=cites[::-1]),dict(definition_original=quotes[2])]:
            self.assertFalse(verified_headword_split(dict(base,senses=[dict(sense,**change)]),record,{100:raw}))
        self.assertFalse(verified_headword_split(base,record,{100:' '+raw}))
        self.assertFalse(verified_headword_split(base,dict(record,image_reference=None),{100:raw}))

    def test_unique_index_keeps_id_and_tsv_and_adds_individual_ocr_senses(self):
        record,snapshot,catalog,base=fixture();before=copy.deepcopy(base)
        accepted,errors=publication_plan([record],[base],snapshot,index_catalog=catalog)
        self.assertFalse(errors);self.assertEqual(len(accepted),1)
        d=accepted[0]['detail'];self.assertTrue(accepted[0]['bound'])
        self.assertEqual(d['id'],'80000097');self.assertEqual(d['original_text'],base['original_text'])
        self.assertEqual(d['headword_index']['fields'],base['headword_index']['fields'])
        self.assertEqual(d['headword_index']['definition_status'],'linked_ocr')
        self.assertEqual([s['definition_original'] for s in d['senses']],['人ニ異ナル意見。異存。','告ケ警ムルコト。'])
        self.assertTrue(all(s['definition_modern']=='' for s in d['senses']))
        self.assertEqual(d['machine_extraction']['index_binding']['entry_id'],'GENKAI:001979')
        self.assertEqual(base,before)
        again,errors=publication_plan([record],[d],snapshot,index_catalog=catalog)
        self.assertFalse(errors);self.assertEqual(again[0]['detail'],d)

    def test_wrong_reading_pos_page_and_duplicate_index_never_bind(self):
        for change in ('reading','pos','page','duplicate','tampered_public_index','public_heading','tsv_quote','no_definition'):
            record,snapshot,catalog,base=fixture()
            if change=='reading':catalog['entries'][0]['reading']='いこく'
            if change=='pos':catalog['entries'][0]['part_of_speech']='副'
            if change=='page':catalog['entries'][0]['page']=98
            if change=='duplicate':
                other=copy.deepcopy(catalog['entries'][0]);other['key']='GENKAI:999999';catalog['entries'].append(other)
            if change=='tampered_public_index':base['headword_index']['fields']={**base['headword_index']['fields'],'品詞':'副'}
            if change=='public_heading':base['headword']='別の見出し'
            if change=='tsv_quote':base['headword_index']['citations'][0]['quote']='別の原文'
            if change=='no_definition':record['fields']['definition']=[]
            with self.subTest(change=change):
                accepted,errors=publication_plan([record],[base],snapshot,index_catalog=catalog)
                self.assertFalse(accepted);self.assertTrue(errors)

    def test_reciprocal_uniqueness_and_existing_publication_conflicts(self):
        record,snapshot,catalog,base=fixture()
        other=copy.deepcopy(record);other['source_entry_key']='lx:other'
        accepted,errors=publication_plan([record,other],[base],snapshot,index_catalog=catalog)
        self.assertFalse(accepted);self.assertEqual(len(errors),2)
        legacy={**copy.deepcopy(base),'id':'other','extraction_id':'old-ocr','original_text':record['raw_text']}
        legacy.pop('headword_index')
        legacy['senses']=extracted_senses(record,snapshot['pages'][0]['source'])
        accepted,errors=publication_plan([record],[base,legacy],snapshot,index_catalog=catalog)
        self.assertFalse(accepted);self.assertTrue(errors)

    def test_same_word_on_another_page_does_not_block_a_unique_match(self):
        record,snapshot,catalog,base=fixture(); other=copy.deepcopy(base)
        other['id']='another-page';other['headword_index']['entry_id']='GENKAI:999999'
        other['headword_index']['citations'][0]['page']=98
        accepted,errors=publication_plan([record],[base,other],snapshot,index_catalog=catalog)
        self.assertFalse(errors);self.assertEqual(len(accepted),1)
        accepted,errors=publication_plan([record],[base,{**base,'id':'second-index-copy'}],snapshot,index_catalog=catalog)
        self.assertFalse(accepted);self.assertTrue(errors)

    def test_changed_answer_cannot_replace_an_already_bound_record(self):
        record,snapshot,catalog,base=fixture()
        accepted,_=publication_plan([record],[base],snapshot,index_catalog=catalog)
        d=accepted[0]['detail'];d['senses'][0]['definition_modern']='保存確認用の既存説明'
        d['forms'].append({'text':'既存活用形','type':'inflected','conjugation':'keep'})
        again,errors=publication_plan([record],[d],snapshot,index_catalog=catalog)
        self.assertFalse(errors);self.assertEqual(again[0]['detail'],d)
        changed=copy.deepcopy(record);changed['record_sha256']='d'*64
        accepted,errors=publication_plan([changed],[d],snapshot,index_catalog=catalog)
        self.assertFalse(accepted);self.assertTrue(errors)

    def test_existing_original_and_modern_meanings_are_not_replaced(self):
        record,snapshot,catalog,base=fixture()
        base['original_text']=record['raw_text'];base['publication_status']='provisional'
        base['headword_index']['definition_status']='linked_ocr'
        base['senses']=extracted_senses(record,snapshot['pages'][0]['source'])
        base['senses'][0]['definition_modern']='既存の説明案'
        base['forms'].append({'text':'保存する語形','type':'inflected','conjugation':'keep'})
        accepted,errors=publication_plan([record],[base],snapshot,index_catalog=catalog)
        self.assertFalse(errors);self.assertEqual(accepted[0]['detail']['senses'],base['senses'])
        self.assertTrue(all(f in accepted[0]['detail']['forms'] for f in base['forms']))


class ReconciledImageTests(unittest.TestCase):
    def test_only_same_boxes_can_redirect_an_unedited_provisional_entry(self):
        from unittest.mock import patch
        from kokusho_etl.langextract.genkai_reconciliation import reviewed_overlap
        from kokusho_etl.storage import canonical
        record,snapshot,catalog,_=fixture()
        index=catalog['entries'][0]
        page=snapshot['pages'][0]
        span=record['source_segments'][0]
        a,b=span['char_start'],span['char_end']
        page['lineage']=dict(image_sha256='original',ocr=page['raw_text'],
            slots=[dict(start=a,end=b,index_id=index['key'],hold='',ocr_ranges=[dict(char_start=a,char_end=b)])])
        span.update(ocr_ranges=[dict(char_start=a,char_end=b)],evidence_kind='image_transcription_unreviewed')
        legacy=dict(id='34',publication_status='provisional',senses=[dict(review_status='provisional',
            modernization_status='not_created',ocr_status='uncorrected',definition_modern='',
            citations=[dict(source_id='992954',page=97,span_start=a,span_end=b,quote=page['raw_text'][a:b])])])
        check=dict(previous_id='34',previous_sha256=digest(canonical(legacy)),headword='異見',
                   quote_sha256=digest(record['raw_text'].encode()))
        spec=dict(source_id='992954',page=97,status='ai_unreviewed',image_sha256='original',
                  checks={index['key']:check})
        with patch('pathlib.Path.is_file',return_value=True),patch('pathlib.Path.read_bytes',return_value=canonical(spec)):
            self.assertTrue(reviewed_overlap(legacy,record,index,page))
            self.assertIsNone(reviewed_overlap({**legacy,'examples':[1]},record,index,page))
            span['ocr_ranges'][0]['char_end']-=1
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
            span['ocr_ranges'][0]['char_end']+=1
            page['lineage']['slots'][0]['hold']='unclear'
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
        page['lineage']['slots'][0]['hold']=''
        ref=page['lineage']
        offset=len(ref['ocr'])
        ref.update(ocr=ref['ocr']+'(笑',excluded=[0],ocr_regions=[[offset,offset+2,576,2160,632,2270]])
        legacy['senses'][0]['citations'].append(dict(source_id='992954',page=97,span_start=offset,
                                                     span_end=offset+2,quote='(笑'))
        check.update(previous_sha256=digest(canonical(legacy)),
                     margin=[dict(box=0,quote='(笑',xyxy=[576,2160,632,2270],note='欄外')])
        with patch('kokusho_etl.langextract.genkai_reconciliation.review_spec',return_value=spec):
            self.assertTrue(reviewed_overlap(legacy,record,index,page))
            ref['excluded']=[]
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
            ref['excluded']=[0]
            ref['ocr_regions'][0][2]+=1
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
            ref['ocr_regions'][0][2]-=1
            ref['ocr_regions'].append([offset+2,offset+3,738,2152,767,2201])
            ref['ocr']+='ニ'
            for item in (span,ref['slots'][0]):
                item['ocr_ranges'].append(dict(char_start=offset+2,char_end=offset+3))
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
            check['additional_boxes']=[dict(box=1,quote='ニ',xyxy=[738,2152,767,2201],note='傍訓')]
            self.assertTrue(reviewed_overlap(legacy,record,index,page))
            ref['excluded'].append(1)
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
