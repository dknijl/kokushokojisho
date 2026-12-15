from copy import deepcopy
import unittest
from kokusho_etl.genkai_drafts import add_drafts, image_drafts, inflections


class ImageDrafts(unittest.TestCase):
    def test_undivided_head_with_two_kana_ending_column(self):
        drafts = image_drafts(206)['entries']
        for key, reading, expected in [
            ('GENKAI:009942', 'きる', ['きれ', 'き', 'きよ']),
            ('GENKAI:009957', 'きれる', ['きれれ', 'きれ', 'きれろ']),
        ]:
            row = drafts[key]
            self.assertEqual([f['text'] for f in inflections(row, reading, {})], expected)
            for invalid in (dict(joined_lemma_ending=True), dict(undivided_lemma=False),
                            dict(printed_lemma_ending='クル'), dict(stem='きき')):
                with self.assertRaises(ValueError):
                    inflections(dict(row, paradigm={**row['paradigm'], **invalid}), reading, {})
            with self.assertRaises(ValueError):
                inflections(dict(row, quote=row['quote'].replace('き', 'き-', 1)), reading, {})

    def test_joined_ending_matches_the_printed_division(self):
        row = image_drafts(142)['entries']['GENKAI:005425']
        forms = inflections(row, 'おどける', {})
        self.assertEqual([f['text'] for f in forms], ['おどけれ','おどけ','おどけよ'])
        with self.assertRaises(ValueError):
            inflections(dict(row, quote=row['quote'].replace('ける','け-る')), 'おどける', {})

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

    def test_corrected_senses_keep_ocr_history_and_require_matching_index(self):
        detail = self.item['detail']
        machine = detail['machine_extraction']
        old = [dict(definition_original='旧OCR', definition_modern='')]
        machine.update(previous_ocr_senses=deepcopy(old), index_binding=dict(entry_id=detail['headword_index']['entry_id']),
                       review_status='provisional')
        for conflict in (dict(index_binding=dict(entry_id='GENKAI:003153')),
                         dict(previous_ocr_senses=[dict(definition_modern='既存の説明')])):
            item = deepcopy(self.item)
            item['detail']['machine_extraction'].update(conflict)
            with self.assertRaises(ValueError):
                add_drafts([item], self.page)
        add_drafts([self.item], self.page)
        self.assertEqual(self.sense['modernization_status'], 'ai_draft')
        self.assertEqual(machine['previous_ocr_senses'], old)
