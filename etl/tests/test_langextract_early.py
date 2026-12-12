"""The transcription takes priority over OCR, including in few-shot material."""
import unittest
from unittest.mock import patch
from kokusho_etl.langextract.corpus import load_profile
from kokusho_etl.langextract.early import excluded_pages, check_layout


class EarlyDictionaryTests(unittest.TestCase):
    @patch('kokusho_etl.langextract.runtime.source_pages')
    def test_recheck_scope_before_start_or_resume(self, source):
        from kokusho_etl.langextract.config import Settings
        from kokusho_etl.langextract.runtime import plan_run, execute
        from kokusho_etl.storage import digest
        profile=load_profile('iroha','中')
        settings=Settings('openai','offline-test')
        page=dict(id='3438234_98',source_id='3438234',page=98,raw_text='今日ケフ',
                  input_sha256=digest('今日ケフ'.encode()))
        run=plan_run(profile,[page],settings)
        source.side_effect=ValueError('Existing transcription')
        for resume in (False,True):
            with self.assertRaisesRegex(ValueError,'transcription'):
                execute(run,settings,resume=resume)
        source.assert_called_with(profile,[98])

    def test_volume_to_edition_is_explicit(self):
        for name,volume,pid in [('iroha','上','3438233'),('iroha','中','3438234'),
                                ('iroha','下','3438235'),('setsuyo','本文','3439535')]:
            profile=load_profile(name,volume)
            self.assertEqual(profile['source_id'],pid)
            self.assertGreaterEqual(len(profile['examples']),2)
            self.assertTrue(all(e['source_id']==pid for e in profile['examples']))
        for bad in (None,'../jirin','1907'):
            with self.assertRaises(ValueError):load_profile('iroha',bad)

    @patch('kokusho_etl.langextract.early.prepare_public_tables')
    def test_same_edition_only_including_unresolved_rows(self, prepare):
        cells=[{'links':['https://dl.ndl.go.jp/pid/3438234/1/64']}]
        prepare.return_value=(None,None,None,[{'locations':[{'pid':'3438234','page':14},
                {'pid':'1182119','page':8}]}], {'exceptions':[{'row':{'cells':cells}}]},None)
        profile=load_profile('iroha','中')
        self.assertEqual(excluded_pages(profile,None),{14,64})
        for selected in ([14],[63,64]):
            with self.assertRaisesRegex(ValueError,'transcription'):excluded_pages(profile,selected)
        with self.assertRaisesRegex(ValueError,'transcription'):
            excluded_pages(dict(profile,examples=[{'page':14}]),[30])
        self.assertEqual(excluded_pages(load_profile('setsuyo'),[14,64]),set())

    def test_layout_never_pairs_nearby_text_across_columns_or_tiers(self):
        page={'line_regions':[[0,3,400,20,560,400],[3,7,475,405,534,540]]}
        entry={'source_segments':[dict(page_id='p',char_start=0,char_end=7)],
               'fields':{'headword':[{'source_segments':[dict(page_id='p',char_start=0,char_end=3)]}]}}
        check_layout('iroha',entry,{'p':page})
        for bad in ([],[[0,3,400,20,560,400],[3,7,104,405,185,540]],
                    [[0,3,400,20,560,400],[3,7,475,1700,534,1900]],
                    [[0,3,400,20,560,400],[3,8,475,405,534,540]]):
            with self.assertRaises(ValueError):
                check_layout('iroha',entry,{'p':{'line_regions':bad}})
        entry['source_segments']*=2
        with self.assertRaises(ValueError):check_layout('setsuyo',entry,{'p':page})

    def test_deterministic_parser_keeps_readings_only_in_the_same_column(self):
        from kokusho_etl.langextract.early import predict
        page=dict(id='3438234_87',source_id='3438234',page=87,raw_text='流鏑馬ヤフサメ',
                  source_url='url',iiif_canvas_id='canvas',
                  line_regions=[[0,3,400,20,560,400],[3,7,475,405,534,540]])
        rows,issues=predict('iroha',[page])
        self.assertEqual([(r['headword'],r['reading']) for r in rows],[('流鏑馬','ヤフサメ')])
        self.assertFalse(issues)
        self.assertEqual([c['quote'] for c in rows[0]['citations']],['流鏑馬','ヤフサメ'])
        page['line_regions'][1][2:5]=[105,405,180]
        rows,issues=predict('iroha',[page])
        self.assertFalse(rows)
        self.assertTrue(issues)

    def test_setsuyo_neighboring_titles_are_not_mutual_definitions(self):
        from kokusho_etl.langextract.early import predict
        p=dict(id='3439535_103',source_id='3439535',page=103,raw_text='少納言少将',
               source_url='url',iiif_canvas_id='canvas',
               line_regions=[[0,3,2312,508,2418,762],[3,5,2314,876,2418,1059]])
        rows,_=predict('setsuyo',[p])
        self.assertEqual([r['headword'] for r in rows],['少納言','少将'])
        self.assertTrue(all(not r['senses'] and r['reading'] is None for r in rows))
