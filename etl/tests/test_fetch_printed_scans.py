import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
from urllib.request import Request

from scripts.fetch_printed_scans import ScanRedirect, acquire, image_url


class ScanAcquisition(unittest.TestCase):
    def setUp(self):
        base = 'https://dl.ndl.go.jp/api/iiif/992954'
        service = base+'/R0000125'
        self.url = service+'/full/full/0/default.jpg'
        canvas = base+'/canvas/125'
        image = {'@id':self.url, 'service':{'@id':service}, 'width':5097, 'height':3262,
                 'format':'image/jpeg'}
        self.page = dict(source_id='992954',page=125,iiif_canvas_id=canvas,line_regions=[[0,2,4261,447,4309,504]],
                         input_sha256='ocr',batch_id='batch')
        self.canvas = {'@id':canvas, 'label':'125', 'width':5097, 'height':3262,
                       'images':[dict(on=canvas,motivation='sc:painting',resource=image)]}

    def test_reject_numeric_image_path_and_other_canvas(self):
        self.assertEqual(image_url(self.canvas,self.page),self.url)
        for name,value in [('label','124'),('width',1)]:
            with self.assertRaises(ValueError):
                image_url(dict(self.canvas,**{name:value}),self.page)
        self.canvas['images'][0]['resource']['@id'] = self.url.replace('/R0000125/','/125/')
        with self.assertRaises(ValueError):
            image_url(self.canvas,self.page)

    def test_only_official_image_redirect_for_same_pid(self):
        url = ('https://dss-r4-prod-contents-download.s3.amazonaws.com/'
               'f49347d2-2eaa-4634-ac95-b898cd79a47e/digidepo_992954_pn_null_4bf50335-3c71-4988-9887-74e56eac3377.jpg')
        redirect = ScanRedirect()
        request = Request(self.url)
        self.assertEqual(redirect.redirect_request(request,None,307,'',{},url).full_url,url)
        for bad in (url.replace('992954','863016'),url.replace('amazonaws.com','example.com')):
            with self.assertRaises(ValueError):
                redirect.redirect_request(request,None,307,'',{},bad)

    def test_no_redownload_or_unverified_reuse(self):
        client = Mock()
        client.get.return_value = (b'\xff\xd8\xffsample\xff\xd9',{})
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            result = acquire(self.page,self.canvas,folder,None,client)
            path,checksum = result
            receipt = json.loads(path.with_suffix('.iiif.json').read_bytes())
            self.assertEqual(receipt['sha256'],checksum)
            self.assertEqual(receipt['url'],self.url)
            self.assertEqual(acquire(self.page,self.canvas,folder,None,client),result)
            for changed in (dict(self.page,input_sha256='other'),dict(self.page,batch_id='other')):
                with self.assertRaises(ValueError):
                    acquire(changed,self.canvas,folder,None,client)
            path.write_bytes(b'\xff\xd8\xffother\xff\xd9')
            with self.assertRaises(ValueError):
                acquire(self.page,self.canvas,folder,None,client)
            client.get.assert_called_once_with(self.url)
