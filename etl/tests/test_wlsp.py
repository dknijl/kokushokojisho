import unittest

from kokusho_etl.wlsp import LICENSE, entries, public_entry


def record(index, number, kind, word, reading, code='1.1234'):
    return (f'{index:06},{number:05},{kind},体,関係,中項目,分類項目,{code},01,01,01,'
            f'{word},{word},{reading},{reading[::-1]}\r\n')


class TestWlsp(unittest.TestCase):
    def test_grouped_forms_and_multiple_classes(self):
        text = (record(1, 1, 'B', '見出し', 'よみ・べつ')
                + record(2, 1, '1', '見出し', 'よみ')
                + record(3, 1, '2', '見出', 'べつ')
                + record(4, 2, 'A', '＊', '＊').replace(',01,01,01,', ',01,99,99,')
                + record(6, 3, 'A', '見出し', 'よみ', '1.4321'))
        first, second = entries(text)
        self.assertEqual(first['forms']['見出'], 'variant')
        self.assertEqual(first['forms']['べつ'], 'modern_kana')
        self.assertIn('WLSP:000003', first['forms'])
        self.assertEqual(second['line'], 5)
        self.assertEqual(second['key'], 'WLSP:000006')
        self.assertNotEqual(first['code'], second['code'])
        lock = dict(version='1.0.1', snapshot_date='2026-12-24', commit='a'*40)
        for e in first, second:
            doc = public_entry(e, lock, 'test')
            source = doc['source_transcription']
            cite = source['citations'][0]
            self.assertEqual(cite['quote'], text[cite['span_start']:cite['span_end']])
            self.assertEqual(doc['senses'], [])
            self.assertEqual(source['license'], LICENSE)
            self.assertEqual(source['classification_code'], e['code'])

    def test_invalid_records(self):
        base = record(1, 1, 'B', '試験', 'しけん')
        for text in ('broken', base, record(1, 1, '1', '試験', 'しけん'),
                     base + record(2, 1, '1', '試験', 'しけん', '1.1111'),
                     base + record(1, 1, '1', '試験', 'しけん')):
            with self.subTest(text=text), self.assertRaises(ValueError):
                list(entries(text))
