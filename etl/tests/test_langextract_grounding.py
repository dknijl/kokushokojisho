import copy
import unittest

from kokusho_etl.langextract.grounding import validate_extraction


class GroundingTests(unittest.TestCase):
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
