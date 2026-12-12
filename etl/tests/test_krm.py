import json
import unittest
from copy import deepcopy
from pathlib import Path
from kokusho_etl.krm import build_entries, parse_tsv


class KrmTests(unittest.TestCase):
    def setUp(self):
        self.tables=json.loads((Path(__file__).parent/'fixtures/krm-f00001.json').read_text())['tables']

    def test_f00001_keeps_all_readings_notes_and_maps_to_ndl_six(self):
        before=deepcopy(self.tables)
        entries,exceptions=build_entries(self.tables)
        self.assertEqual(exceptions,[])
        e=entries[0]
        self.assertEqual((e['entry_id'],e['headword'],e['source_url']),
                         ('F00001','人','https://dl.ndl.go.jp/pid/2586891/1/6'))
        # KRM's curated wakun_form is まぼる; the transcription remains マホル.
        self.assertEqual([w['wakun_form'] for w in e['readings']],['ひと','われ','さね','まぼる','ゆく'])
        self.assertEqual(len(e['notes']),7)
        self.assertEqual(len(e['pronunciations']),2)
        self.assertEqual(e['main']['original_entry'],'〇')
        self.assertEqual(self.tables,before)

    def test_ambiguous_or_missing_mapping_is_not_guessed(self):
        for mapping in ([],self.tables['krm_ndl.tsv']+[
            {**self.tables['krm_ndl.tsv'][0],'NDL_url':'https://dl.ndl.go.jp/info:ndljp/pid/2586891/7'}]):
            tables=deepcopy(self.tables);tables['krm_ndl.tsv']=mapping
            entries,errors=build_entries(tables)
            self.assertEqual(entries,[])
            self.assertEqual(errors[0]['entry_id'],'F00001')

    def test_orphans_and_duplicate_ids_fail_before_publishing(self):
        t=deepcopy(self.tables);t['krm_main.tsv']*=2
        with self.assertRaises(ValueError):build_entries(t)
        t=deepcopy(self.tables);t['krm_wakun.tsv'][0]['definition_seq_id']='F99999_01'
        with self.assertRaises(ValueError):build_entries(t)

    def test_tsv_cell_offsets_recover_original_unicode(self):
        text='# credit\r\nentry_id\tvalue\r\nF00001\t𠮷カ\u3099\r\n'
        rows=parse_tsv(text)
        self.assertEqual(rows[0]['value'],'𠮷カ\u3099')
        span=rows[0]['_provenance']['cells']['value']
        self.assertEqual(text[span['start']:span['end']],'𠮷カ\u3099')
        self.assertEqual(rows[0]['_provenance']['line'],3)

    def test_quoted_tabs_and_newlines_keep_raw_cell_syntax(self):
        # KRM notes contain quoted tab characters in citations to 新撰字鏡.
        text='id\tnote\nF1\t"quoted\tcell\nwith ""quotes"""\n'
        row=parse_tsv(text)[0]
        self.assertEqual(row['note'],'quoted\tcell\nwith "quotes"')
        span=row['_provenance']['cells']['note']
        self.assertEqual(text[span['start']:span['end']],'"quoted\tcell\nwith ""quotes"""')


if __name__=='__main__':unittest.main()
