import json
import unittest
from pathlib import Path
from kokusho_etl.jisho_goi import parse_table,build_entries,search_forms

class JishoGoiTests(unittest.TestCase):
    def setUp(self):
        self.fixtures=json.loads(Path('etl/tests/fixtures/jisho-goi.html.json').read_text())
    def test_visible_text_and_html_positions_preserve_markup_and_supplement(self):
        html=self.fixtures['bunmei'];table=parse_table(html)
        row=table['rows'][0];cell=row['cells'][3]
        self.assertEqual(cell['text'],'伊勢')
        self.assertEqual(table['text'][cell['start']:cell['end']],'伊勢')
        self.assertIn('/bunmei/001_3_01',html[cell['html_start']:cell['html_end']])
        self.assertIn('《イ》セ',table['text'])
        self.assertIn('〈セイシウ〉',table['text'])
    def test_both_editions_and_blank_definition_are_retained(self):
        table=parse_table(self.fixtures['jiruisho']);entries,errors=build_entries('jiruisho',table)
        self.assertEqual(errors,[])
        self.assertEqual(entries[0]['key'],'JIRUISHO:1')
        self.assertEqual([c['pid'] for c in entries[0]['locations']],['1182105','3438233'])
        self.assertEqual(entries[0]['note'],'')
        self.assertEqual(entries[1]['reading'],'同（イヘ）')
        self.assertIn('いへ',[f['text'] for f in search_forms(entries[1])])
    def test_missing_source_is_quarantined_not_guessed(self):
        entries,errors=build_entries('bunmei',parse_table(self.fixtures['bunmei']))
        self.assertEqual(len(entries),2);self.assertEqual(len(errors),1)
        self.assertEqual(errors[0]['reason'],'missing_source_location')
        self.assertEqual(errors[0]['row']['cells'][3]['text'],'夫')
        self.assertEqual(entries[0]['locations'][0]['page'],3)
        self.assertIn('イセノウミ',[f['text'] for f in search_forms(entries[1])])
    def test_duplicate_keys_and_wrong_schema_fail_before_import(self):
        table=parse_table(self.fixtures['jiruisho']);table['rows'].append(table['rows'][0])
        with self.assertRaises(ValueError):build_entries('jiruisho',table)
        with self.assertRaises(ValueError):build_entries('bunmei',parse_table(self.fixtures['jiruisho']))
    def test_old_ndl_url_is_canonicalized_without_changing_original(self):
        html=self.fixtures['bunmei'].replace('https://dl.ndl.go.jp/pid/1286982/1/3','https://dl.ndl.go.jp/info:ndljp/pid/1286982/3')
        entries,_=build_entries('bunmei',parse_table(html))
        c=entries[0]['locations'][0]
        self.assertEqual(c['url'],'https://dl.ndl.go.jp/pid/1286982/1/3')
        self.assertIn('info:ndljp',c['original_url'])
    def test_unrecognized_markup_does_not_become_a_whole_word_reading(self):
        entries,_=build_entries('jiruisho',parse_table(self.fixtures['jiruisho']))
        entry={**entries[0],'reading':'ア【レ】イ'}
        self.assertFalse(any(f['type']=='historical_kana' for f in search_forms(entry)))

    def test_missing_maeda_link_does_not_invalidate_explicit_kurokawa_link(self):
        html=self.fixtures['jiruisho'].replace('https://dl.ndl.go.jp/pid/1182105/1/20','')
        entries,errors=build_entries('jiruisho',parse_table(html))
        self.assertEqual(errors,[])
        self.assertEqual([c['pid'] for c in entries[0]['locations']],['3438233'])

    def test_raw_offsets_ignore_non_newline_unicode_separators(self):
        html='before\u2028table\n'+self.fixtures['bunmei']
        table=parse_table(html)
        row=table['rows'][0];cell=row['cells'][3]
        self.assertIn('/bunmei/001_3_01',html[cell['html_start']:cell['html_end']])

    def test_empty_original_headword_is_retained_as_an_exception(self):
        html=self.fixtures['jiruisho'].replace('>家</a>','></a>')
        entries,errors=build_entries('jiruisho',parse_table(html))
        self.assertEqual(len(entries),1)
        self.assertEqual(errors[0]['reason'],'missing_source_location_or_headword')
        self.assertEqual(errors[0]['row']['cells'][10]['text'],'イヘ')

    def test_character_readings_remain_separate_from_whole_headword_forms(self):
        table=parse_table(self.fixtures['bunmei']);entries,_=build_entries('bunmei',table)
        readings=entries[0]['readings']
        self.assertEqual([(r['original'],r['character_position']) for r in readings],[('《イ》セ',None),('コレ',1),('《セイ》',2),('イキヲイ',2)])
        for r in readings:self.assertEqual(table['text'][r['start']:r['end']],r['original'])
        forms=[f['text'] for f in search_forms(entries[0])]
        self.assertIn('いせ',forms)
        self.assertNotIn('コレ',forms)
        self.assertNotIn('イキヲイ',forms)
