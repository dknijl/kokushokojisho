import copy
import json
from itertools import permutations, product
from random import Random
import unittest
from unittest.mock import patch
from kokusho_etl.ocr import prepare_pages, load_ocr
from kokusho_etl.storage import canonical, digest
from kokusho_etl.langextract.corpus import line_regions, windows, source_spans


class OcrTests(unittest.TestCase):
    def setUp(self):
        self.source = {'provider':'ndl','external_id':'123'}
        self.rows = {'list':[{'id':'123_1','book':'123','page':1,'contents':'𠮷が 原文'},
                             {'id':'123_2','book':'123','page':2,'contents':''}]}
        self.manifest = {'sequences':[{'canvases':[
            {'label':str(i),'@id':f'https://dl.ndl.go.jp/api/iiif/123/canvas/{i}'} for i in (1,2)]}]}

    def test_preserves_original_and_blank_pages(self):
        rows = prepare_pages(self.source,self.rows,self.manifest)
        self.assertEqual(rows[0][3],'𠮷が 原文')
        self.assertEqual(rows[1][3],'')
        self.assertEqual(rows[0][4],'https://dl.ndl.go.jp/pid/123/1/1')
        self.assertEqual(len(rows),2)

    def test_mixed_identity_duplicate_and_missing_pages_rejected(self):
        for key,value in [('id','999_1'),('book','999'),('page',True),('contents',None)]:
            broken = copy.deepcopy(self.rows)
            broken['list'][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                prepare_pages(self.source,broken,self.manifest)
        for rows in [[],self.rows['list'][:1],[self.rows['list'][0]]*2]:
            with self.assertRaises(ValueError):
                prepare_pages(self.source,{'list':rows},self.manifest)

    def test_non_ndl_and_unapproved_rights_never_connect_to_database(self):
        with self.assertRaises(ValueError):
            prepare_pages(dict(self.source,provider='kokusho'),self.rows,self.manifest)
        with patch('kokusho_etl.ocr.connect') as connect:
            with self.assertRaisesRegex(ValueError,'rights'):
                load_ocr(dict(self.source,rights_status='pending_review'))
            connect.assert_not_called()

    @patch('kokusho_etl.ocr.connect')
    @patch('kokusho_etl.ocr.check_rights')
    def test_only_one_pdm_declaration_permits_reading_text(self, _, connect):
        source = dict(self.source, rights='PDM', iiif_manifest_url='https://dl.ndl.go.jp/api/iiif/123/manifest.json')
        batch = dict(source=source)
        for size in range(4):
            for values in product(('PDM', 'restricted', None), repeat=size):
                if values == ('PDM',):
                    continue
                manifest = {'@id': source['iiif_manifest_url'],
                            'metadata': [dict(label='Access Restrictions', value=v) for v in values]}
                with self.subTest(values=values), \
                     patch('kokusho_etl.ocr.batch_for', return_value=(digest(canonical(batch)), batch)), \
                     patch('kokusho_etl.ocr.artifact', return_value=json.dumps(manifest)) as read:
                    with self.assertRaisesRegex(ValueError, 'PDM'):
                        load_ocr(source)
                    read.assert_called_once_with(batch, 'manifest.json')
        connect.assert_not_called()

    def test_permutation_preserves_identity_text_and_blank_pages(self):
        texts = ('', '𠮷が 原文', '  \t', '同\n同')
        rows = [dict(page=i, book='123', id=f'123_{i}', contents=t) for i,t in enumerate(texts, 1)]
        canvases = [{'label': str(i), '@id': f'https://dl.ndl.go.jp/api/iiif/123/canvas/{i}'}
                    for i in range(1, 5)]
        for order in permutations(rows):
            for labels in permutations(canvases):
                result = prepare_pages(self.source, dict(list=order), dict(sequences=[dict(canvases=labels)]))
                self.assertEqual(result, [(r['id'], '123', r['page'], r['contents'],
                                          f"https://dl.ndl.go.jp/pid/123/1/{r['page']}",
                                          canvases[r['page']-1]['@id']) for r in order])

    def test_reject_non_bijective_or_foreign_canvases(self):
        for i in range(2):
            for label in (False, True, 1.5, 2.5, -1, 0, 3, str(2-i), '01', None):
                manifest = copy.deepcopy(self.manifest)
                manifest['sequences'][0]['canvases'][i]['label'] = label
                with self.subTest(i=i, label=label), self.assertRaises(ValueError):
                    prepare_pages(self.source, self.rows, manifest)
            for pid, n in [('999', i+1), ('123', 2-i)]:
                manifest = copy.deepcopy(self.manifest)
                manifest['sequences'][0]['canvases'][i]['@id'] = f'https://dl.ndl.go.jp/api/iiif/{pid}/canvas/{n}'
                with self.assertRaises(ValueError):
                    prepare_pages(self.source, self.rows, manifest)

    def test_exact_codepoint_alignment_or_no_boxes(self):
        rng = Random(91)
        canvas = dict(width=40, height=50)
        for _ in range(120):
            parts = rng.choices(['字', '𠮷', 'が', '名名', ''], k=8) + ['終']
            text = ''.join(rng.choice([' ', '\n', '']) + t for t in parts)
            tokens = [dict(contenttext=t, xmin=0, xmax=40, ymin=1, ymax=50) for t in parts]
            boxes = line_regions(text, json.dumps(tokens), canvas)
            self.assertEqual([text[a:b] for a,b,*_ in boxes], list(filter(bool, parts)))
            for bad in (text+'余', '余'+text, text[:-1]):
                self.assertFalse(line_regions(bad, json.dumps(tokens), canvas))
            tokens[-1][rng.choice(['xmin', 'xmax', 'ymin', 'ymax'])] = rng.choice([True, -1, 60])
            self.assertFalse(line_regions(text, json.dumps(tokens), canvas))

    def test_page_seams_never_create_or_lose_original_characters(self):
        for left, right in product(('', '𠮷', 'が', '同\n同'), repeat=2):
            pages = [dict(id=str(n), page=n, raw_text=t, volume='v', source_id='123',
                          source_url='url', iiif_canvas_id='id') for n,t in enumerate((left,right), 1)]
            by_id = {p['id']:p for p in pages}
            for window in windows(pages, 4, 1):
                for start in range(window['group_start'], window['group_end']):
                    for end in range(start+1, window['group_end']+1):
                        spans = source_spans(start, end, window, by_id)
                        expected = [(i, c) for i,c in enumerate(left+'\n'+right) if start<=i<end and i!=len(left)]
                        actual = [(i + (len(left)+1 if s['page']==2 else 0), c)
                                  for s in spans for i,c in enumerate(s['raw_text'], s['char_start'])]
                        self.assertEqual(actual, expected)
            pages[1]['page'] = 3
            self.assertTrue(all(len(w['segments']) == 1 for w in windows(pages, 4, 1)))
