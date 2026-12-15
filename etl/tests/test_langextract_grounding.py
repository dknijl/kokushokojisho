import copy
import unittest

from kokusho_etl.langextract.grounding import kana_explanation, validate_extraction


class GroundingTests(unittest.TestCase):
    def test_genkai_he_examples_keep_their_voice_and_boundary_at_532(self):
        from pathlib import Path
        sheet = Path('config/extraction/transcriptions/992954-532.txt').read_text().splitlines()
        entries = [line.split(maxsplit=4) for line in sheet if not line.startswith('@previous')]
        glosses = {kana: gloss for _,kana,pos,_,gloss in entries if pos == '-'}
        self.assertEqual(set(glosses), set('へべぺ'))
        for kana, voice, example in [('べ', '濁音', 'べう（廟）'), ('ぺ', '半濁音', 'いつぺう（一俵）')]:
            gloss = glosses[kana]
            self.assertIn('へノ' + voice, gloss)
            self.assertTrue(gloss.endswith(example + 'ノ如シ。'))
            self.assertTrue(kana_explanation(kana, gloss))
            self.assertFalse(kana_explanation(kana, glosses['ぺ' if kana == 'べ' else 'べ']))
            self.assertFalse(kana_explanation(kana, gloss.split('此音ハ')[0]))
            self.assertFalse(kana_explanation(kana, gloss + 'へ(名)【舳】'))

    def test_genkai_short_voice_references_at_518_and_536(self):
        for kana, gloss in [('ぶ', 'ふノ濁音ノ假名、ばノ條ヲ見ヨ。'),
                            ('ぷ', 'ふノ半濁音ノ假名、ぱノ條ヲ見ヨ。'),
                            ('ぼ', 'ほノ濁音ノ假名、ばノ條ヲ見ヨ。'),
                            ('ぽ', 'ほノ半濁音ノ假名、ぱノ條ヲ見ヨ。')]:
            self.assertTrue(kana_explanation(kana, gloss))
            for other in set('びぴぶぷぼぽ') - {kana}:
                self.assertFalse(kana_explanation(other, gloss))
            self.assertFalse(kana_explanation(kana, 'ひ' + gloss[1:]))
            self.assertFalse(kana_explanation(kana, gloss.translate(str.maketrans('ばぱ', 'ぱば'))))
            self.assertFalse(kana_explanation(kana, gloss + '別項'))

    def test_genkai_bi_and_pi_references_at_500(self):
        for kana, other, gloss in [('び', 'ぴ', 'ひノ濁音ノ假名、ばノ條ヲ見ヨ。'),
                                   ('ぴ', 'び', 'ひノ半濁音ノ假名、ぱノ條ヲ見ヨ。')]:
            self.assertTrue(kana_explanation(kana, gloss))
            self.assertFalse(kana_explanation(other, gloss))
            self.assertFalse(kana_explanation(kana, gloss.translate(str.maketrans('ばぱ', 'ぱば'))))
            self.assertFalse(kana_explanation(kana, gloss + 'ひ(名)【日】'))

    def test_genkai_ba_and_pa_rows_at_474(self):
        from pathlib import Path
        sheet = Path('config/extraction/transcriptions/992954-474.txt').read_text().splitlines()
        glosses = {kana: gloss for _,kana,pos,_,gloss in (line.split(maxsplit=4) for line in sheet)
                   if pos == '-'}
        for kana,other in [('ば','ぱ'),('ぱ','ば')]:
            gloss = glosses[kana]
            self.assertTrue(kana_explanation(kana,gloss))
            self.assertFalse(kana_explanation(other,gloss))
            self.assertFalse(kana_explanation(kana,glosses[other][:7] + gloss[7:]))
            self.assertFalse(kana_explanation(kana,gloss + 'は(名)【葉】'))

    def test_genkai_tsu_entries_at_405(self):
        gloss = 'つノ濁音ノ假名、だノ條ヲ見ヨ。'
        self.assertTrue(kana_explanation('づ', gloss))
        self.assertFalse(kana_explanation('ぢ', gloss))
        self.assertFalse(kana_explanation('づ', gloss + 'つ'))
        sokuon = ('五十音ノ外ノ一種ノ假名。此假名ノ聲ハ、他ノ音ノ間ニテ、促ルガ如クシテ發ス、'
                  '故ニ之ヲ促聲ト名ク、もはら（專）ノもつぱらトナリ、もとも（最）ノもつともトナルガ如シ。'
                  '或ハ他ノ音ヲ轉ジテ發スルヿアリ、かへりて（却）ノかへつてトナリ、'
                  'をうと（夫）ノをつとトナリ、はふと（法度）ノはつとトナルガ如シ。')
        self.assertTrue(kana_explanation('つ', sokuon))
        self.assertFalse(kana_explanation('づ', sokuon))
        self.assertFalse(kana_explanation('つ', sokuon + 'つ(名)【津】'))

    def test_genkai_voiced_kana_with_inline_reference_at_391(self):
        gloss = 'ちノ濁音ノ假名、だノ條ヲ見ヨ。'
        self.assertTrue(kana_explanation('ぢ', gloss))
        self.assertFalse(kana_explanation('ち', gloss))
        self.assertFalse(kana_explanation('ぢ', gloss.replace('だノ', 'たノ')))
        self.assertFalse(kana_explanation('ぢ', gloss + 'ち(名)【血】'))

    def test_genkai_voiced_row_at_365(self):
        gloss = 'ぢ、づ、で、どト共ニ、五十音圖、多行ノ濁音ノ假名。'
        self.assertTrue(kana_explanation('だ', gloss))
        self.assertFalse(kana_explanation('た', gloss))
        self.assertFalse(kana_explanation('だ', gloss.replace('多行', '加行')))

    def extraction(self):
        # Exact NDL OCR at 辞林 863016, コマ50. No spelling repair.
        text = 'いで-まし[出座](名)天皇のみゆき。'
        return text, {'extraction_class':'entry', 'extraction_text':text,
                      'char_interval':{'start_pos':0,'end_pos':len(text)},
                      'attributes':{'headword':'出座','reading':['いで-まし'],
                                    'definition':['天皇のみゆき。'],'part_of_speech':['名']}}

    def test_exact_fields_have_individual_positions_and_do_not_mutate_input(self):
        text, extraction = self.extraction(); before = copy.deepcopy(extraction)
        result = validate_extraction(extraction,text)
        self.assertEqual(result['fields']['reading'][0],
                         {'text':'いで-まし','start':0,'end':5})
        self.assertEqual(result['fields']['headword'][0]['text'],'出座')
        self.assertEqual(extraction,before)

    def test_ungrounded_or_ambiguous_attributes_are_rejected(self):
        for field, value in [('reading',['いでまし']),('definition',['天皇の外出']),
                             ('headword','出座出座'),('unknown',['名'])]:
            text, e = self.extraction(); e['attributes'][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_extraction(e,text)
        text,e=self.extraction();e['extraction_text']+=text;e['char_interval']['end_pos']*=2
        with self.assertRaises(ValueError):validate_extraction(e,text+text)

    def test_no_normalization_or_partial_alignment(self):
        text,e=self.extraction();e['char_interval']['end_pos']-=1
        with self.assertRaises(ValueError):validate_extraction(e,text)
        e={'extraction_class':'entry','extraction_text':'ガ',
           'char_interval':{'start_pos':0,'end_pos':2},'attributes':{'headword':'ガ'}}
        with self.assertRaises(ValueError):validate_extraction(e,'カ\u3099')

    def test_clipped_boundary_is_not_silently_published(self):
        text,e=self.extraction()
        with self.assertRaises(ValueError):validate_extraction(e,text,clipped_right=True)
        with self.assertRaises(ValueError):validate_extraction(e,text,clipped_left=True)

    def test_attribute_shape_rejects_nested_or_empty_values(self):
        for value in ({'text':'名'},[None],[''],True):
            text,e=self.extraction();e['attributes']['part_of_speech']=value
            with self.subTest(value=value),self.assertRaises(ValueError):validate_extraction(e,text)



class NumberedEvidence(unittest.TestCase):
    def test_variants_with_repeated_character_in_gloss(self):
        text='うつ(名)【珍】〈美・全〉高ク嚴シキ意ニテ、物ヲ美ムル語。「ーノ御幣」ーノ御子」'
        attrs=dict(headword='珍',variants=['美','全'])
        item=dict(extraction_text=text,extraction_class='entry',attributes=attrs,
                  char_interval=dict(start_pos=0,end_pos=len(text)))
        spans=validate_extraction(item,text,framed=True)['fields']['variants']
        self.assertEqual([v['start'] for v in spans],[text.index('美'),text.index('全')])
        with self.assertRaisesRegex(ValueError,'attribute_ambiguous'):
            validate_extraction(item,text)
        for invalid in (['全','美'],['美'],['美','美']):
            attrs['variants']=invalid
            with self.assertRaisesRegex(ValueError,'attribute_ambiguous'):
                validate_extraction(item,text,framed=True)

    def test_identical_suffix_in_first_and_second_sense(self):
        text='いは-ほ(名)【巖】(一)〔岩秀ノ義〕大ナル岩。(二)岩。'
        attrs=dict(headword='巖',definition=['〔岩秀ノ義〕大ナル岩。','岩。'])
        item=dict(extraction_text=text,extraction_class='entry',attributes=attrs,
                  char_interval=dict(start_pos=0,end_pos=len(text)))
        spans=validate_extraction(item,text,framed=True)['fields']['definition']
        self.assertEqual([v['start'] for v in spans],[text.index('〔'),text.rindex('岩。')])
        with self.assertRaisesRegex(ValueError,'attribute_ambiguous'):
            validate_extraction(item,text)
        for incomplete in (['岩。'],['大ナル岩。','岩。'],['岩。','〔岩秀ノ義〕大ナル岩。']):
            attrs['definition']=incomplete
            with self.assertRaisesRegex(ValueError,'attribute_ambiguous'):
                validate_extraction(item,text,framed=True)


if __name__=='__main__':unittest.main()
