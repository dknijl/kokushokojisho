import copy
import unittest
from unittest.mock import patch
from kokusho_etl.ocr import prepare_pages, load_ocr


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

    def test_non_pdm_manifest_never_connects_to_database(self):
        source = dict(self.source,rights='PDM',iiif_manifest_url='https://dl.ndl.go.jp/api/iiif/123/manifest.json')
        import json
        manifest = {'@id':source['iiif_manifest_url'],'metadata':[{'label':'Access Restrictions','value':'restricted'}]}
        with patch('kokusho_etl.ocr.check_rights'), patch('kokusho_etl.ocr.batch_for',return_value=('batch',{'source':source})), patch('kokusho_etl.ocr.artifact',return_value=json.dumps(manifest)), patch('kokusho_etl.ocr.connect') as connect:
            with self.assertRaisesRegex(ValueError,'PDM'):
                load_ocr(source)
            connect.assert_not_called()
