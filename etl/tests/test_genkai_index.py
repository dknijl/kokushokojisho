import unittest
from kokusho_etl.genkai_index import parse_index, bind_entries

HEADER='整理番号\t見出し語\t見出し語（漢字表記）\t語種\t品詞\t位相注記\t和ノ通用字・和漢通用字\t漢ノ通用字\t底本所在\t底本画像\t日国ID\r\n'
def row(n,reading='あはれ',head='哀',pos='名'):
    return f'{n}\t{reading}\t{head}\t和\t{pos}\t\t\t\t0024c\thttps://dl.ndl.go.jp/pid/992954/1/82\t\r\n'
def old(key='old',head='哀',pos='名'):
    return dict(id=key,page=82,reading='あはれ',headword=head,part_of_speech=pos)

class GenkaiIndexTests(unittest.TestCase):
    def test_bom_crlf_positions_and_original_cells(self):
        text='\ufeff'+HEADER+row(868)
        e=parse_index(text)[0]
        self.assertEqual(e['key'],'GENKAI:000868')
        self.assertEqual(e['page'],82)
        self.assertEqual(text[e['row']['_provenance']['start']:e['row']['_provenance']['end']],row(868).rstrip('\r\n'))
        s=e['row']['_provenance']['cells']['見出し語']
        self.assertEqual(text[s['start']:s['end']],'あはれ')
    def test_mutually_unique_exact_match_only(self):
        entries=parse_index(HEADER+row(868))
        self.assertEqual(bind_entries(entries,[old()]),{'GENKAI:000868':'old'})
        self.assertEqual(bind_entries(entries,[old(),old('duplicate')]),{})
        self.assertEqual(bind_entries(parse_index(HEADER+row(868)+row(869)),[old()]),{})
        self.assertEqual(bind_entries(entries,[old(head='天睛')]),{})
        self.assertEqual(bind_entries(entries,[old(pos='感')]),{})
    def test_variants_and_unknowns_are_not_inferred(self):
        e=parse_index(HEADER+row(463,'あし','足;脚'))[0]
        self.assertEqual(e['headwords'],['足','脚'])
        self.assertEqual(e['row']['見出し語（漢字表記）'],'足;脚')
    def test_bad_ids_locations_or_source_fail_before_import(self):
        for text in [HEADER+row(1)+row(1),HEADER+row(1).replace('/992954/','/123/'),HEADER+row(1).replace('0024c','?')]:
            with self.assertRaises(ValueError):parse_index(text)

class IndexPublicationTests(unittest.TestCase):
    def test_bound_entry_retains_id_senses_forms_and_original(self):
        from kokusho_etl.genkai_index import index_detail
        text=HEADER+row(1994,'いさ','','副');entry=parse_index(text)[0]
        prior={'id':'123','headword':'いさ','reading':'いさ','forms':[{'text':'いさ','type':'headword'}],'senses':[{'definition_original':'知ラヌ','definition_modern':'知らない'}],'original_text':'知ラヌ','artifact_id':'prior'}
        d=index_detail(entry,None,text,'new',prior)
        for field in ('id','senses','original_text','artifact_id'):self.assertEqual(d[field],prior[field])
        self.assertEqual(d['headword_index']['definition_status'],'linked_ocr')
        self.assertTrue(all(f in d['forms'] for f in prior['forms']))
        only=index_detail(entry,None,text,'new')
        self.assertEqual(only['senses'],[])
        self.assertEqual(only['headword_index']['definition_status'],'unlinked')
        self.assertEqual(only['headword_index']['citations'][0]['rights']['label'],'CC BY 4.0')
        self.assertEqual(only['headword_index']['citations'][0]['image_rights']['label'],'PDM')
