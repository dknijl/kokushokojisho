from unittest import TestCase
from unittest.mock import patch

from kokusho_etl.storage import canonical, digest
from scripts.publish_editorial_delta import collect
from scripts.publish_genkai_partitions import render, validate_target


class PublicationTests(TestCase):
    def setUp(self):
        doc = dict(lexeme_id=42, search_text='橋\nはし', forms=['橋', 'はし'])
        detail = dict(id='42', headword_index=dict(entry_id='GENKAI:1'), senses=[], forms=[])
        self.before = dict(id='42', detail=detail, document=doc, forms=[], examples=[])
        sense = dict(definition_original='川ニ架ク。', citations=[dict(source_id='992954')])
        self.after = dict(self.before, detail=dict(detail, senses=[sense]),
                          document=dict(doc, search_text='はし\n橋\n川ニ架ク。'))
        self.pin = dict(id='42', key='GENKAI:1', detail_sha256=digest(canonical(self.after['detail'])))

    def test_reordered_search_terms_preserve_content(self):
        validate_target(self.before, self.after, self.pin, True)
        self.after['document']['search_text'] = '橋\n川ニ架ク。'
        with self.assertRaises(ValueError):
            validate_target(self.before, self.after, self.pin, True)

    def test_existing_definition_cannot_be_overwritten(self):
        with self.assertRaises(ValueError):
            validate_target(self.after, self.after, self.pin, True)

    def test_unverified_partner_and_hash_are_rejected(self):
        with self.assertRaises(ValueError):
            validate_target(self.before, self.after, self.pin, False)
        with self.assertRaises(ValueError):
            validate_target(self.before, self.after, dict(self.pin, detail_sha256='changed'), True)

    def test_changed_source_rejected(self):
        with patch('scripts.publish_editorial_delta.fetch', side_effect=[({'42':self.after},[1]), ({},[2])]):
            with self.assertRaisesRegex(ValueError, 'Source'):
                collect({'42':self.pin})

    def test_digest_independent_of_dictionary_iteration_order(self):
        base = dict(entry_after=20, genkai_senses_after=4, setsuyo_after=5)
        rows = {'42':dict(before=self.before,after=self.after), '21':dict(after=dict(id='21'))}
        a = render({},rows,[],base)
        self.assertEqual(a, render({},dict(reversed(rows.items())),[],base))
        self.assertIn('<>20-0+1', a)
        self.assertIn('<>4+1', a)
        self.assertNotIn('COMMIT;',a)
