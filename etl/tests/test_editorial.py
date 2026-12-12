import unittest
from kokusho_etl.editorial import apply_glosses, quote_evidence, attested_form, expand_paradigm

class EditorialTests(unittest.TestCase):
    def entry(self):
        return {'id':'1_1_1_1','reading':'あやし','original_text':'あやし不思\n議。疑わしい。',
                'citations':[{'page_id':'1_1','page':1,'start':20,'end':26,'quote':'あやし不思議','bbox':[1,2,3,4]},
                             {'page_id':'1_1','page':1,'start':3,'end':9,'quote':'。疑わしい。','bbox':[5,6,7,8]}],
                'senses':[{'definition_original':'不思議。疑わしい。'}]}
    def test_cross_token_quote_keeps_exact_raw_spans(self):
        result=quote_evidence(self.entry(),'不思議。')
        self.assertEqual([(c['start'],c['end'],c['quote']) for c in result],[(23,26,'不思議'),(3,4,'。')])
    def test_missing_and_ambiguous_evidence_fail_closed(self):
        for quote in ('ない','。'):
            with self.assertRaises(ValueError):quote_evidence(self.entry(),quote)
    def test_senses_have_separate_evidence_and_keep_full_original(self):
        entry=self.entry()
        apply_glosses([entry],[['1_1_1_1','あやし','不思議。','不思議だ。'],['1_1_1_1','あやし','疑わしい。','疑わしい。']])
        self.assertEqual(len(entry['senses']),2)
        self.assertEqual(entry['senses'][1]['citations'][0]['start'],4)
        self.assertEqual(entry['original_text'],'あやし不思\n議。疑わしい。')
        self.assertEqual(entry['status'],'ai_draft')
    def test_wrong_lemma_and_stale_key_fail_closed(self):
        for key,reading in [('1_1_1_1','をかし'),('1_1_1_2','あやし')]:
            with self.assertRaises(ValueError):apply_glosses([self.entry()],[[key,reading,'不思議。','不思議だ。']])
    def test_inflected_form_requires_actual_source_attestation(self):
        with self.assertRaises(ValueError):attested_form(self.entry(),{'text':'あやしき'})
        result=attested_form(self.entry(),{'text':'疑わしい'})
        self.assertIn('疑わしい',''.join(c['quote'] for c in result['evidence']['citations']))
    def test_public_senses_do_not_borrow_each_others_evidence(self):
        from kokusho_etl.provisional import public_detail
        entry=self.entry()
        apply_glosses([entry],[['1_1_1_1','あやし','不思議。','不思議だ。'],['1_1_1_1','あやし','疑わしい。','疑わしい。']])
        entry.update(headword='あやし',part_of_speech='形容詞')
        detail=public_detail(entry,{'id':'1','title':'TEST','edition_label':'TEST','rights':{}},'test')
        self.assertEqual(''.join(c['quote'] for c in detail['senses'][1]['citations']),'疑わしい。')
    def test_printed_paradigm_is_expanded_without_inventing_endings(self):
        body='あや·し·シキ·シク'
        entry={'id':'1_1_1_1','reading':'あやし','original_text':body,'citations':[{'quote':body,'start':7,'end':7+len(body)}]}
        draft={'stem':'あや','quote':body,'endings':['シキ'],'conjugation':'シク活用'}
        self.assertEqual(expand_paradigm(entry,draft)[0]['text'],'あやしき')
        with self.assertRaises(ValueError):expand_paradigm(entry,{**draft,'endings':['シカリ']})
        with self.assertRaises(ValueError):expand_paradigm(entry,{**draft,'stem':'うるは'})
