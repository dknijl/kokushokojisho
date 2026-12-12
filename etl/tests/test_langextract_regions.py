import json
import unittest

from kokusho_etl.langextract.corpus import source_spans, line_regions


def boxes():
    return [dict(contenttext='あ𠮷', xmin=55, ymin=15, xmax=70, ymax=60),
            dict(contenttext='名', xmin=30, ymin=30, xmax=40, ymax=90)]


class RegionTests(unittest.TestCase):
    def test_original_codepoints_whitespace_and_cross_page(self):
        lines = line_regions('あ𠮷 名', json.dumps(boxes()), dict(width=100,height=100))
        page = dict(id='p',source_id='1',volume='1',page=1,raw_text='あ𠮷 名',source_url='url',
                    iiif_canvas_id='canvas',image_region=None,line_regions=lines)
        pages = {'p':page,'q':dict(page,id='q',page=2)}
        window = {'segments':[dict(page_id='p',start=0,end=4),dict(page_id='q',start=5,end=9)]}
        spans = source_spans(1,6,window,pages)
        self.assertEqual([s['raw_text'] for s in spans],['𠮷 名','あ'])
        self.assertEqual([s['image_region'] for s in spans],[[30,15,40,75],[55,15,15,45]])
        self.assertIsNone(source_spans(2,3,window,pages)[0]['image_region'])

    def test_bad_layout_cannot_supply_an_approximate_position(self):
        for raw in ('あ𠮷誰名','あ𠮷名名','あ吉名'):
            self.assertFalse(line_regions(raw,json.dumps(boxes()),dict(width=100,height=100)))
        for layout in ('{}',None,'[',json.dumps(boxes())):
            self.assertFalse(line_regions('あ𠮷 名',layout,dict(width=60,height=100)))
