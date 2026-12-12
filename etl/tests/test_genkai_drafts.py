from copy import deepcopy
import unittest
from kokusho_etl.genkai_drafts import add_drafts, image_drafts, inflections


class ImageDrafts(unittest.TestCase):
    def test_whole_forms_only_for_a_one_kana_reading(self):
        row = image_drafts(117)['entries']['GENKAI:003511']
        forms = inflections(row, 'う', {})
        self.assertEqual([f['text'] for f in forms], ['うる', 'うれ', 'え', 'えよ'])
        with self.assertRaises(ValueError):
            inflections(row, 'うう', {})

    def test_two_kana_column_requires_matching_head(self):
        row = image_drafts(120)['entries']['GENKAI:003730']
        forms = inflections(row, 'うしろみる', {})
        self.assertEqual([f['text'] for f in forms], ['うしろみれ','うしろみ','うしろみよ'])
        self.assertEqual(forms[0]['derivation']['printed_lemma_ending'], 'ミル')
        for reading in ('うしろむ', 'うしろみれ'):
            with self.assertRaises(ValueError):
                inflections(row, reading, {})
        with self.assertRaises(ValueError):
            inflections(dict(row,quote=row['quote'].replace('み-る','みる')), 'うしろみる', {})

    def setUp(self):
        spec = image_drafts(112)
        key = 'GENKAI:003152'
        row = spec['entries'][key]
        quote = row['quote']
        text = row['senses'][0]['original']
        citation = dict(page=112, source_id='992954', quote=text, span_start=quote.index(text),
                        span_end=len(quote), evidence_kind='image_transcription_unreviewed')
        self.page = dict(page=112, raw_text=quote)
        self.sense = dict(definition_original=text, definition_modern='', modernization_status='not_created',
                          review_status='provisional', citations=[citation])
        self.item = dict(added_senses=True, detail=dict(publication_status='provisional', forms=[],
                         reading='いまめかし', senses=[self.sense], headword_index=dict(entry_id=key),
                         machine_extraction=dict(raw_text=quote, image_reference=dict(
                             ocr_boxes=[354,355,404], image_sha256=spec['image_sha256']))))

    def test_only_separate_derived_forms_and_modern_gloss(self):
        original = deepcopy(self.item)
        add_drafts([self.item], self.page)
        self.assertEqual(self.sense['modernization_status'], 'ai_draft')
        self.assertEqual(self.sense['definition_original'], original['detail']['senses'][0]['definition_original'])
        self.assertEqual(self.item['detail']['machine_extraction'], original['detail']['machine_extraction'])
        self.assertEqual([f['text'] for f in self.item['inflections']], ['いまめかしき','いまめかしけれ','いまめかしく'])

    def test_no_wrong_source_or_replacement(self):
        self.item['added_senses'] = False
        add_drafts([self.item], self.page)
        self.assertFalse(self.sense['definition_modern'])
        self.item['added_senses'] = True
        with self.assertRaises(ValueError):
            add_drafts([self.item], dict(self.page, raw_text=self.page['raw_text'][:-1]))
        self.sense['definition_modern'] = '既存の説明'
        with self.assertRaises(ValueError):
            add_drafts([self.item], self.page)
