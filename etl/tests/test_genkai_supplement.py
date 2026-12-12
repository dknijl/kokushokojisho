"""Safety checks for the two 煎付 columns and the 入 tier break on NDL 992954/115."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from kokusho_etl.langextract.genkai_homonyms import separate_columns
from kokusho_etl.langextract.genkai_reconciliation import review_spec
from kokusho_etl.langextract.genkai_supplement import bind_supplement


class NonIndexedColumn(TestCase):
    def setUp(self):
        section=json.loads(Path('config/extraction/genkai-115-section.json').read_bytes())
        slots=[s for g in section['groups'] for s in g]
        self.assertEqual(len(slots),section['index_rows']+1)
        extra,=[s for s in slots if s['index_id'].startswith('NDL:')]
        self.assertEqual(extra['fields']['part_of_speech'],['他動・規・二'])
        indexed=slots[slots.index(extra)-1]
        self.assertEqual(indexed['index_id'],'GENKAI:003377')
        self.assertEqual(indexed['fields']['part_of_speech'],['自動・規・一'])
        self.assertEqual(indexed['ranges'][-1][1],extra['ranges'][0][0])
        text=extra['quote']
        self.page=dict(page=115,raw_text=text,source={},lineage=dict(ocr=''))
        self.slot=dict(index_id=extra['index_id'],start=0,end=len(text),
                       hold='',expected_fields=extra['fields'])
        self.check=review_spec(115)['checks'][extra['index_id']]
        self.old=dict(id=self.check['previous_id'],reading='いりつく',headword='いりつく',
                      part_of_speech='他動',publication_status='provisional',forms=[],senses=[],
                      original_text='氣ノ盡クルマデ前ル。煎詰ムル。')
        self.fields={k:[dict(text=v,source_segments=[dict(source_id='992954',page=115)]) for v in vs]
                     for k,vs in extra['fields'].items()}
        self.catalog=dict(entries=[dict(page=115,reading='いりつく',headwords=['煎付'],
                                        part_of_speech='自動・規・一')])

    def test_supplement_proposal_requires_a_distinct_inspected_column(self):
        from scripts.genkai_overlap_review import supplemental_match
        slot=dict(self.slot,supplement=True)
        record=dict(fields=self.fields)
        match=(115,'いりつく','煎付','他動・規・二')
        self.assertEqual(supplemental_match(115,slot,record,{}),match)
        self.assertIsNone(supplemental_match(115,slot,record,{match:{'occupied'}}))
        self.assertIsNone(supplemental_match(124,slot,record,{}))
        self.assertIsNone(supplemental_match(115,dict(slot,hold='判読保留'),record,{}))
        self.assertIsNone(supplemental_match(115,dict(slot,expected_fields={}),record,{}))

    def bind(self,rows):
        with (patch('kokusho_etl.langextract.publication.ocr_intersects',return_value=True),
              patch('kokusho_etl.langextract.publication.public_detail',
                    return_value=dict(id=self.old['id'],machine_extraction={})),
              patch('kokusho_etl.langextract.publication.extracted_senses',return_value=[]),
              patch('kokusho_etl.langextract.genkai_supplement.reviewed_overlap',return_value=self.check)):
            return bind_supplement(dict(raw_text=self.page['raw_text'],fields=self.fields),
                                   self.page,self.slot,rows,{},self.catalog)

    def test_preserve_id_and_previous_text_without_a_tsv_binding(self):
        item=self.bind([self.old])
        self.assertTrue(item['bound'])
        detail=item['detail']
        self.assertEqual((detail['headword'],detail['part_of_speech']),('煎付','他動・規・二'))
        self.assertEqual(detail['machine_extraction']['previous_ocr_text'],self.old['original_text'])
        self.assertNotIn('index_binding',detail['machine_extraction'])

    def test_refuse_ambiguous_duplicate_or_indexed(self):
        self.assertIsNone(self.bind([]))
        self.assertIsNone(self.bind([self.old,self.old]))
        self.assertIsNone(self.bind([dict(self.old,headword_index={})]))
        self.catalog['entries'][0]['part_of_speech']='他動・規・二'
        self.assertIsNone(self.bind([self.old]))

    def test_wrap_requires_entire_verified_next_tier(self):
        pair=[dict(ocr_boxes=[0],xyxy=[741,381,1152,1214]),
              dict(ocr_boxes=[1,2],xyxy=[677,381,2383,2053])]
        regions=[[0,0,741,412,800,802],[0,0,688,657,749,1211],[0,0,2324,1262,2383,2053]]
        lineage=dict(ocr_regions=regions)
        self.assertTrue(separate_columns(pair,dict(next_tier=[2]),lineage))
        self.assertFalse(separate_columns(pair,dict(next_tier=[1]),lineage))
        regions[2][3]=1100
        self.assertFalse(separate_columns(pair,dict(next_tier=[2]),lineage))

    def test_three_numbered_senses_retry_quotes_the_whole_entry(self):
        from kokusho_etl.langextract import recovery
        data=json.loads(Path('config/extraction/genkai-115-section.json').read_bytes())
        slot,=[s for g in data['groups'] for s in g if s['index_id']=='GENKAI:003394']
        text=slot['quote']
        self.assertTrue(recovery.three_senses(text))
        self.assertFalse(recovery.three_senses(text.replace('(三)','(四)')))
        self.assertFalse(recovery.three_senses(text.replace('(二)','(一)')))
        page=dict(id='115',raw_text=text,lineage=dict(slots=[dict(start=0,end=len(text),hold='')]))
        first,=recovery.slot_windows(page,[[0,len(text)]],paired=True)
        last,=recovery.slot_windows(page,[[0,len(text)]],numbered=True)
        self.assertNotEqual(first['id'],last['id'])
        for window in (first,last):
            self.assertEqual(window['text'],text)
            self.assertNotIn('expected_fields',window)
            self.assertIn('○實ガー。熟ユ。熟ス。',window['text'])


class AdjacentGenkaiColumns(TestCase):
    def test_second_oshikiri_ruby_below_first_definition(self):
        pin = dict(box=2, quote='ホ', note='刻の右', xyxy=[1789,1817,1818,1869])
        audit = dict(trailing_left_ruby=pin)
        pair = [dict(xyxy=[1803,1228,1861,1776],ocr_boxes=[0]),
                dict(xyxy=[1736,1228,1818,1941],ocr_boxes=[1,2])]
        regions = [[0,1,1803,1568,1861,1776],[1,2,1741,1578,1794,1941.0],[2,3,*pin['xyxy']]]
        lineage = dict(ocr='割秣ホ',ocr_regions=regions)
        self.assertTrue(separate_columns(pair,audit,lineage))
        self.assertFalse(separate_columns(pair,{},lineage))
        self.assertFalse(separate_columns(pair,audit,dict(lineage,ocr='割秣字')))
        regions[0][-1] = 1830
        self.assertFalse(separate_columns(pair,audit,lineage))
        regions[0][-1] = 1776
        regions[1][-1] = 1850
        self.assertFalse(separate_columns(pair,audit,lineage))

    def test_only_the_two_inspected_body_edges_may_touch(self):
        path=Path('config/extraction/genkai-136-reconciliation.json')
        audit=json.loads(path.read_bytes())['ordered_pairs']['GENKAI:004947']
        right,left=audit['touching_edges']
        pair=[dict(xyxy=pin['xyxy'],ocr_boxes=[pin['box']]) for pin in (right,left)]
        def evidence():
            ocr=''
            regions=[None]*(left['box']+1)
            for pin in right,left:
                i=len(ocr)
                ocr+=pin['quote']
                regions[pin['box']]=[i,len(ocr),*pin['xyxy']]
            return dict(ocr=ocr,ocr_regions=regions)
        lineage=evidence()
        self.assertTrue(separate_columns(pair,audit,lineage))
        self.assertFalse(separate_columns(pair,{},lineage))
        self.assertFalse(separate_columns(pair[::-1],audit,lineage))
        self.assertFalse(separate_columns(pair,audit,dict(lineage,ocr='')))
        left['xyxy'][2]+=1
        self.assertFalse(separate_columns(pair,audit,evidence()))
        left['xyxy'][2]-=1
        pair[1]['ocr_boxes'].append(0)
        lineage['ocr_regions'][0]=lineage['ocr_regions'][left['box']]
        self.assertFalse(separate_columns(pair,audit,lineage))
