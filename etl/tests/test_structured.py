import json
import unittest
from copy import deepcopy
from pathlib import Path
from kokusho_etl.structured import parse_heading,split_senses,coordinate_lines,extract_dictionary
from kokusho_etl.provisional import evidence

class StructuredTests(unittest.TestCase):
    def test_archived_bytes_keep_the_same_identity_and_cannot_mask_a_changed_original(self):
        import gzip
        from tempfile import TemporaryDirectory
        from kokusho_etl.provisional import read_structured_artifact
        from kokusho_etl.storage import digest
        raw=(Path(__file__).parent/'fixtures/shifted-jirin-page.json').read_bytes()
        identity=digest(raw)
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            packed=folder/(identity+'.json.gz')
            packed.write_bytes(gzip.compress(raw))
            self.assertEqual(read_structured_artifact(folder,identity),raw)
            packed.write_bytes(gzip.compress(raw+b' '))
            with self.assertRaisesRegex(ValueError,'checksum'):
                read_structured_artifact(folder,identity)
            packed.write_bytes(gzip.compress(raw))
            (folder/(identity+'.json')).write_bytes(raw+b' ')
            with self.assertRaisesRegex(ValueError,'checksum'):
                read_structured_artifact(folder,identity)
            with self.assertRaisesRegex(ValueError,'Invalid extraction'):
                read_structured_artifact(folder,'../'+identity)

    def test_jirin_page_headers_do_not_hide_first_tier_headwords(self):
        case=json.loads((Path(__file__).parent/'fixtures/shifted-jirin-page.json').read_text())
        lines=coordinate_lines(case['row'],case['canvas'],('jirin',(.16,.395,.635,.92)))
        headings=[parse_heading(line,'jirin') for line in lines]
        for reading in ('いでまし','いでゆ','いと','いとさめ','いとど'):
            with self.subTest(reading=reading):
                self.assertTrue(any(h and h['reading']==reading for h in headings))
        for line in lines:
            for citation in line['segments']:
                self.assertEqual(case['row']['contents'][citation['start']:citation['end']],citation['quote'])
    def test_shifted_genkai_pages_keep_heads_and_separate_tiers(self):
        cases=json.loads((Path(__file__).parent/'fixtures/shifted-genkai-pages.json').read_text())
        for case,reading in zip(cases,('おもひなし','きんざん','あまやどり','てんま')):
            with self.subTest(page=case['row']['page']):
                before=deepcopy(case)
                lines=coordinate_lines(case['row'],case['canvas'],('genkai',(.13,.395,.65,.94)))
                heads=[(line,parse_heading(line,'genkai')) for line in lines]
                match=[line for line,h in heads if h and h['reading']==reading]
                self.assertEqual(len(match),1)
                for line in lines:
                    # Each column stays within one physical tier, even when
                    # the printed second tier starts above the old fixed cut.
                    ys=[s['bbox'][1] for s in line['segments']]
                    self.assertLess(max(ys)-min(ys),.29*case['canvas']['height'])
                    for s in line['segments']:
                        self.assertEqual(case['row']['contents'][s['start']:s['end']],s['quote'])
                self.assertEqual(case,before)
    def test_separate_bare_pos_heading_from_each_volume(self):
        cases=json.loads((Path(__file__).parent/'fixtures/bare-pos-headings.json').read_text())
        for case in cases:
            with self.subTest(source=case['source_url']):
                line=case['line'];before=deepcopy(line)
                h=parse_heading(line,'dainihon')
                self.assertIsNotNone(h)
                self.assertEqual((h['reading'],h['headword'],h['part_of_speech']),
                                 (case['reading'],case['reading'],case['pos']))
                self.assertEqual(line['text'][h['header_end']:],''.join(t['quote'] for t in line['segments'][2:]))
                self.assertEqual(line,before)
                self.assertIsNone(parse_heading({**line,'at_head_indent':False},'dainihon'))
                self.assertIsNone(parse_heading(line,'jirin'))
                tight=deepcopy(line);a,b=tight['segments'][:2]
                b['bbox'][1]=a['bbox'][1]+a['bbox'][3]+2
                self.assertIsNone(parse_heading(tight,'dainihon'))
    def test_bare_pos_must_be_a_complete_separate_label(self):
        for label in ('感謝','名所','副詞的'):
            line={'text':'ことば'+label+'説明。','at_head_indent':True,'segments':[
                {'quote':'ことば','bbox':[100,100,60,150]},
                {'quote':label,'bbox':[100,300,60,100]},
                {'quote':'説明。','bbox':[100,440,60,200]}]}
            h=parse_heading(line,'dainihon')
            self.assertEqual(h['written_form'],label)
            self.assertIsNone(h['part_of_speech'])
        self.assertIsNone(parse_heading({'text':'いさ副説明。','at_head_indent':True,
            'segments':[{'quote':'いさ副説明。','bbox':[100,100,60,300]}]},'dainihon'))
    def test_separated_written_headings_keep_reading_and_definition(self):
        cases=json.loads((Path(__file__).parent/'fixtures/spaced-headings.json').read_text())
        for case in cases:
            with self.subTest(source=case['source_url']):
                line=case['line'];before=deepcopy(line)
                heading=parse_heading(line,'dainihon')
                self.assertIsNotNone(heading)
                self.assertEqual(heading['reading'],case['reading'])
                self.assertEqual(heading['headword'],case['written'])
                self.assertIsNone(heading['part_of_speech'])
                self.assertEqual(line['text'][heading['header_end']:],''.join(t['quote'] for t in line['segments'][2:]))
                self.assertEqual(line,before)
                # An ordinary inline word boundary is insufficient evidence.
                tight=deepcopy(line)
                a,b=tight['segments'][:2]
                b['bbox'][1]=a['bbox'][1]+a['bbox'][3]+5
                self.assertIsNone(parse_heading(tight,'dainihon'))
                self.assertIsNone(parse_heading({**line,'at_head_indent':False},'dainihon'))
                self.assertIsNone(parse_heading(line,'jirin'))
    def test_separated_pos_label_is_not_a_written_headword(self):
        for label in ('副','他動','連語'):
            line={'text':'ことば'+label+'説明。','at_head_indent':True,
                  'segments':[{'quote':'ことば','bbox':[100,100,60,150]},
                              {'quote':label,'bbox':[100,320,60,100]},
                              {'quote':'説明。','bbox':[100,430,60,150]}]}
            heading=parse_heading(line,'dainihon')
            self.assertEqual(heading['headword'],'ことば')
            self.assertEqual(heading['part_of_speech'],label)
    def test_unparenthesized_pos_after_spelling_is_preserved(self):
        # NDL 1870620 / koma 62: three distinct OCR boxes, no parentheses.
        line={'text':'あながち强副强ひて。無理。','at_head_indent':True,'segments':[
            {'quote':'あながち','bbox':[4045,571,75,187]},
            {'quote':'强','bbox':[4048,799,68,67]},
            {'quote':'副','bbox':[4060,907,56,89]},
            {'quote':'强ひて。無理。','bbox':[4055,1030,65,286]}]}
        heading=parse_heading(line,'dainihon')
        self.assertIsNotNone(heading)
        self.assertEqual((heading['reading'],heading['headword'],heading['part_of_speech']),('あながち','强','副'))
        self.assertEqual(line['text'][heading['header_end']:],'强ひて。無理。')
        line['segments'][1]['bbox'][1]=763
        self.assertIsNone(parse_heading(line,'dainihon'))
    def test_historical_reading_keeps_inflection(self):
        line={'text':'あはれ·む(他動)憐','at_head_indent':True,'segments':[]}
        self.assertEqual(parse_heading(line,'genkai')['reading'],'あはれむ')
    def test_braced_written_forms_from_all_five_dainihon_volumes(self):
        # Actual heading lines from NDL OCR. The brace is a printed spelling
        # cue misread by OCR; the damaged POS is not guessed or corrected.
        cases=[('あいせん-か{愛錢家(4つ古錢を','あいせんか','愛錢家'),
               ('きいう{杞憂(イク)〔杞は昔、支那の','きいう','杞憂'),
               ('じいう-からどう{自由行動(イク)他','じいうからどう','自由行動'),
               ('づあん-か{圖案家(4)圖案に巧み','づあんか','圖案家'),
               ('ふう-こう{風候(今)二風の模樣。','ふうこう','風候')]
        for text,reading,written in cases:
            with self.subTest(reading=reading):
                line={'text':text,'at_head_indent':True,'segments':[]}
                heading=parse_heading(line,'dainihon')
                self.assertIsNotNone(heading)
                self.assertEqual(heading['reading'],reading)
                self.assertEqual(heading['written_form'],written)
                self.assertIsNone(heading['part_of_speech'])
                self.assertIsNone(parse_heading({**line,'at_head_indent':False},'dainihon'))
    def test_braced_heading_without_pos_requires_separate_source_tokens(self):
        # NDL 1870620, koma 19: the reading and braced spelling are separate
        # OCR boxes at the heading indent, even though the POS is missing.
        line={'text':'あい-いく{愛育かはゆがりてそだ', 'at_head_indent':True,
              'segments':[{'quote':'あい-いく'},{'quote':'{愛育'},{'quote':'かはゆがりてそだ'}]}
        heading=parse_heading(line,'dainihon')
        self.assertIsNotNone(heading)
        self.assertEqual((heading['reading'],heading['headword'],heading['part_of_speech']),('あいいく','愛育',None))
        self.assertEqual(line['text'][heading['header_end']:],'かはゆがりてそだ')
        self.assertIsNone(parse_heading({**line,'segments':[{'quote':line['text']}]},'dainihon'))
    def test_numbered_senses_only_split_ordered_markers(self):
        self.assertEqual(len(split_senses('(一)甲。(二)乙。')),2)
        self.assertEqual(len(split_senses('(二)乙。(一)甲。')),1)
    def test_unaligned_ocr_is_rejected(self):
        row={'id':'1_1','page':1,'contents':'甲','coordjson':'[{"contenttext":"乙"}]'}
        with self.assertRaises(ValueError):coordinate_lines(row,{'width':100,'height':100},('genkai',(.1,.9)))
    def test_empty_provider_token_does_not_discard_dictionary_page(self):
        # NDL 1870620 contains empty OCR boxes on 55 pages. They consume no
        # characters; the nonempty boxes must still cite their exact raw spans.
        row={'id':'1870620_1','book':'1870620','page':1,
             'contents':'あはれ哀(名)深い感動。いと(副)非常に。',
             'coordjson':json.dumps([
                 {'contenttext':'あはれ哀(名)深い感動。','xmin':700,'ymin':130,'xmax':720,'ymax':280},
                 {'contenttext':''},
                 {'contenttext':'いと(副)非常に。','xmin':600,'ymin':130,'xmax':620,'ymax':280}])}
        canvas={'label':'1','width':1000,'height':1000}
        lines=coordinate_lines(row,canvas,('dainihon',(.12,.32,.51,.70,.92)))
        self.assertEqual([line['text'] for line in lines],['あはれ哀(名)深い感動。','いと(副)非常に。'])
        for line in lines:
            for citation in line['segments']:
                self.assertEqual(row['contents'][citation['start']:citation['end']],citation['quote'])
        entries,_=extract_dictionary('1870620',[row],{'sequences':[{'canvases':[canvas]}]})
        self.assertEqual(entries[0]['reading'],'あはれ')
        self.assertEqual(entries[0]['senses'][0]['definition_original'],'深い感動。')
    def test_page_with_only_empty_boxes_has_no_lines(self):
        row={'id':'1_1','page':1,'contents':'','coordjson':'[{"contenttext":""}]'}
        self.assertEqual(coordinate_lines(row,{'width':100,'height':100},('genkai',(.1,.9))),[])
    def test_editorial_evidence_cannot_be_invented_or_ambiguous(self):
        row={'id':'1_1','page':1,'contents':'甲乙甲'}
        for quote in ('無','甲'):
            with self.assertRaises(ValueError):evidence(row,quote,{'@id':'canvas'}, {})
        self.assertEqual(evidence(row,'乙',{'@id':'canvas'}, {})['start'],1)
    def test_unsupported_edition_is_not_guessed(self):
        with self.assertRaises(ValueError):extract_dictionary('3438233',[],{})
