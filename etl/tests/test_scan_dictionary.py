from unittest import TestCase
from unittest.mock import patch

from scripts import scan_unidic as scan


class DictionaryTests(TestCase):
    def test_exact_link_excludes_same_source_and_ambiguous_lemmas(self):
        item = dict(pid='992954', title='橋', reading='はし')
        variants = [['1', '橋', '名詞', 'ハシ', '', '', ['qkana']]]
        rows = [['u', '橋', variants], ['d', '1', ['992954'], '橋', 'はし'],
                ['d', '2', ['863016'], '橋', 'ハシ'], ['d', '3', ['863016'], '橋', 'きょう']]
        with patch.object(scan, 'database_rows', return_value=rows):
            scan.attach([item])
            self.assertEqual(item['lemma_link'], '1')
            self.assertEqual(item['related'], [('橋', '2', '863016', 'ハシ')])
            variants.append(['2', '橋', '名詞', 'ハシ', '', '', ['novel']])
            scan.attach([item])
            self.assertIsNone(item['lemma_link'])

    def test_small_kana_and_multiple_spellings_are_not_exact_links(self):
        item = dict(title='旅宿', reading='りよしゆく', related=[1])
        self.assertIsNone(scan.identify(item, {'旅宿': [['1', '旅宿', '名詞', 'リョシュク']]}))
        item['title'] = '旅宿;宿'
        self.assertIsNone(scan.identify(item, {item['title']: [['1', '', '', 'リヨシユク']]}))

    def test_missing_database_result_is_not_a_miss(self):
        with patch.object(scan, 'database_rows', return_value=[]), self.assertRaises(ValueError):
            scan.lookup({'橋'})
        with patch.object(scan, 'database_rows', return_value=[['u', '橋', []]]):
            self.assertEqual(scan.lookup({'橋'})[0], {})
