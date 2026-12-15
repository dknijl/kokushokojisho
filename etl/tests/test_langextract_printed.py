import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from kokusho_etl.langextract.printed_layout import locate_unaligned, provider_ranges, reorder, reviewed_boxes
from kokusho_etl.langextract.printed_review import compare
from kokusho_etl.langextract.grounding import validate_extraction
from kokusho_etl.langextract.importer import evidence_record, separate_conflicts
from kokusho_etl.langextract.publication import ocr_intersects, public_citations, identical_ocr_entry
from kokusho_etl.langextract.recovery import (split_windows,expected_windows,verify_inherited,
                                            RETRY_PROMPT,window_profile)
from kokusho_etl.langextract.models import entry_schema
from kokusho_etl.langextract.image_page import SECTIONS
from kokusho_etl.langextract.genkai_binding import index_coverage
from kokusho_etl.storage import digest


class PrintedEvidence(unittest.TestCase):
    def test_toru_printed_numbering_and_page_turn(self):
        from kokusho_etl.langextract.recovery import variant_sense_count
        data = json.loads(Path('docs/evidence/genkai-443-444-joined.json').read_bytes())
        record = data['extraction']
        text = record['raw_text']
        senses = record['fields']['definition']
        self.assertEqual(len(senses), 26)
        self.assertEqual(variant_sense_count(text), 26)
        self.assertEqual([[s['page'] for s in f['source_segments']] for f in senses],
                         [[443]] * 2 + [[443, 444]] + [[444]] * 23)
        self.assertTrue(senses[2]['text'].startswith('集メ收ム。'))
        self.assertTrue(senses[10]['text'].startswith('奪フ。'))
        self.assertTrue(senses[-1]['text'].endswith('○塲ヲー。塞ガル。'))
        for bad in [text.replace('(廿三)', ''), text.replace('(廿六)', '(二十六)'),
                    text.replace(senses[23]['text'], ''), text + '(廿七)']:
            self.assertEqual(variant_sense_count(bad), 0)

    @unittest.skipUnless(Path('data/processed/genkai-992954/444.jpg').exists(), 'needs Genkai 444')
    def test_toru_cites_both_tiers_without_citing_the_separator(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.printed_layout import prepare
        from scripts.prepare_genkai_spread import leading_fragment
        profile = load_profile('genkai')
        _, (page,) = prepare(profile, source_pages(profile, [444]))
        carry = json.loads(SECTIONS['992954', 444][0].read_bytes())['leading_fragment']
        raw = carry['text']
        self.assertEqual(raw.count('\n'), 1)
        args = (page, 'GENKAI:026822')
        self.assertEqual(leading_fragment(*args, raw.replace('\n', r'\n'), len(raw)), carry)
        self.assertEqual(len(carry['ocr_ranges']), 85)
        with self.assertRaises(ValueError):
            leading_fragment(*args, raw.replace('\n', ''), len(raw))
        with self.assertRaisesRegex(ValueError, 'printed_tier_crossing'):
            provider_ranges(page, 0, len(raw))

    @unittest.skipUnless(Path('data/processed/genkai-992954/428.jpg').exists(), 'needs the と scan')
    def test_genkai_428_particle_tiers_and_introductory_sentence(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_binding import load_catalog, distinct_printed_heading
        profile = load_profile('genkai')
        recipe, (page,) = prepare_section(profile, source_pages(profile, [428]))
        ref = page['lineage']
        keys = ['GENKAI:025783', 'GENKAI:025785']
        entries = {e['key']: e for e in load_catalog(profile)['entries'] if e['key'] in keys}
        slots = [s for s in ref['slots'] if s['index_id'] in keys]
        self.assertEqual([len(s['definition']) for s in slots], [4, 1])
        for key, slot in zip(keys, slots, strict=True):
            a, b = slot['start'], slot['end']
            raw = page['raw_text'][a:b]
            if key == keys[0]:
                spec = window_profile(dict(profile=recipe), dict(text=raw))
                self.assertIn('annotations', spec['required_fields'])
                self.assertIn('品詞の閉じ括弧', spec['prompt'])
                self.assertEqual(slot['expected_fields']['annotations'],
                                 [raw.split('(一)')[0].removeprefix('と(辭)')])
            span = dict(page_id=page['id'], char_start=a, char_end=b, ocr_ranges=slot['ocr_ranges'])
            record = dict(raw_text=raw, fields=dict(headword=[dict(text='と')]), source_segments=[span],
                          image_reference=dict(image_sha256=ref['image_sha256'], ocr_boxes=slot['ocr_boxes']))
            self.assertEqual(distinct_printed_heading(record, keys, entries, page), key)
            span['ocr_ranges'] = []
            self.assertIsNone(distinct_printed_heading(record, keys, entries, page))
        span['ocr_ranges'] = slot['ocr_ranges']
        entries[key]['row']['底本所在'] = '0703b'
        self.assertIsNone(distinct_printed_heading(record, keys, entries, page))

    def test_leading_fragment_ends_at_tier_boundary(self):
        from scripts.prepare_genkai_spread import leading_fragment
        fragment = '取ルバカリ。甚ダ近ク。'
        end = len(fragment)
        layout = dict(ocr='て'+fragment, ocr_regions=[[0,1],[1,end+1]],
                      mapping=[dict(start=0,end=end,ocr_boxes=[1])])
        for separator in ('', '\n'):
            page = dict(raw_text=fragment+separator+'て', printed_layout=layout)
            offset = end+len(separator)
            carry = leading_fragment(page, 'GENKAI:025016', fragment, offset)
            self.assertEqual(carry['end'], end)
            self.assertEqual(carry['ocr_ranges'], [dict(box=1,char_start=1,char_end=end+1)])
            for wrong in (fragment[:-1], fragment+'て', fragment.replace('甚', '其')):
                with self.assertRaisesRegex(ValueError, 'Leading OCR fragment'):
                    leading_fragment(page, 'GENKAI:025016', wrong, offset)

    @unittest.skipUnless(all(Path(f'data/processed/genkai-992954/{n}.jpg').exists()
                             for n in (418, 419)), 'needs both scans of 手')
    def test_genkai_hand_crosses_full_tier_only_in_fifth_sense(self):
        from kokusho_etl.genkai_joined_drafts import published_batch
        row, = published_batch(Path('docs/evidence/genkai-joined-418-419.json'))
        self.assertEqual((row['key'], row['reading']), ('GENKAI:025016', 'て'))
        senses = row['senses']
        self.assertEqual([s['page'] for s in senses], [418] * 5 + [419] * 12)
        self.assertEqual([i for i, s in enumerate(senses, 1) if 'continuation' in s], [5])
        tail = senses[4]['continuation']
        self.assertEqual((tail['page'], tail['quote']), (419, '瓜ノー」'))
        self.assertTrue(senses[4]['original'].endswith('「朝顏ノー」瓜ノー」'))
        self.assertTrue(senses[-1]['original'].endswith('○手ニ取ルバカリ。甚ダ近ク。'))

    @unittest.skipUnless(Path('data/processed/genkai-992954/112.jpg').exists(),'needs the verb example scan')
    def test_unnumbered_kana_gloss_retry_uses_another_image(self):
        from kokusho_etl.langextract.recovery import slot_windows,final_retry
        text='うつ-な-し(形・一)〔空無シ、ノ義カ、疑無シ、ノ轉カ〕疑ヒ無シ。確ナリ。決'
        profile=dict(page=124,introductory_notes=True)
        self.assertTrue(final_retry(profile,text))
        self.assertFalse(final_retry(dict(profile,page=112),text))
        self.assertFalse(final_retry(profile,text.replace('〕','')))
        self.assertFalse(final_retry(profile,text.replace('〕','〕(一)')))
        page=dict(page=124,id='124',raw_text=text,lineage={'slots':[dict(start=0,end=len(text),hold='')]})
        w,=slot_windows(page,[[0,len(text)]],numbered=True)
        recipe=window_profile(dict(profile=profile),w)
        sample,=recipe['examples']
        self.assertEqual(sample['page'],112)
        self.assertNotIn('うつ-な-し',str(recipe))
        self.assertEqual(sample['extractions'][0]['attributes']['definition'],
                         ['〔往座スノ略カ〕往ク、ノ敬語。「立別レ、君ガイマサバ」'])

    def test_reviewed_heading_keeps_the_identical_kana_entry(self):
        leaves = [[0,100,0,100,200,300,0,0]]
        page = dict(line_regions=[[0,1,80,110,90,160],[1,2,55,110,65,160]],
                    raw_text='うう', input_sha256=digest('うう'.encode()))
        heading = dict(box=0, tier=1, xyxy=[80,110,90,160], quote='う', note='部の見出し')
        review = dict(ocr_sha256=page['input_sha256'], changes=[], headings=[heading])
        bands, outside = reviewed_boxes(page, leaves, review)
        self.assertEqual((bands[1], outside), ([1], [0]))
        for change in [dict(quote='い'), dict(box=1), dict(tier=0), dict(note='')]:
            with self.assertRaises(ValueError):
                reviewed_boxes(page, leaves, dict(review, headings=[{**heading, **change}]))
        with self.assertRaises(ValueError):
            reviewed_boxes(page, leaves, dict(review, headings=[heading, heading]))

    def test_genkai_186_suffix_keeps_etymology_and_preamble_outside_senses(self):
        data=json.loads(SECTIONS['992954',186][0].read_bytes())
        row,=[r for group in data['groups'] for r in group if r['index_id']=='GENKAI:008440']
        note,=row['fields']['annotations']
        self.assertEqual(note,'〔幹ノ義カ〕他語ニ屬キテ名詞トナル接尾語。')
        senses=row['fields']['definition']
        self.assertEqual([v.split('。')[0] for v in senses],['人倫ノツヅキ','科','相連レタル狀ニイフ語'])
        self.assertEqual(row['quote'],'から(接尾)【柄】'+note+''.join(
            f'({n}){v}' for n,v in zip('一二三',senses,strict=True)))
        profile=window_profile(dict(profile=data['profile']),dict(text=row['quote']))
        self.assertIn('annotations',profile['required_fields'])
        self.assertNotIn(note,profile['prompt']+str(profile['examples']))

    def test_entry_notes_precede_numbered_definitions_without_leaking_the_note(self):
        from kokusho_etl.langextract.recovery import slot_windows
        data=json.loads(SECTIONS['992954',112][0].read_bytes())
        rows=[row for group in data['groups'] for row in group if 'annotations' in row['fields']]
        self.assertEqual([row['index_id'] for row in rows],['GENKAI:003130','GENKAI:003167'])
        for row in rows:
            text=row['quote']
            note,=row['fields']['annotations']
            self.assertIn(note+'(一)'+row['fields']['definition'][0],text)
            self.assertNotIn(note,''.join(row['fields']['definition']))
            page=dict(id='992954_112',raw_text=text,lineage=dict(slots=[dict(start=0,end=len(text),hold='')]))
            for options in [{},dict(framed=True),dict(framed=True,notes=True)]:
                window,=slot_windows(page,[[0,len(text)]],**options)
                profile=window_profile(dict(profile=data['profile']),window)
                self.assertIn('annotations',profile['required_fields'])
                self.assertEqual('variants' in profile['schema_fields'],'variants' in row['fields'])
                self.assertNotIn(note,profile['prompt']+str(profile['examples']))
                self.assertTrue(all(e['page']==97 for e in profile['examples']))

    def test_inspected_column_order_keeps_the_same_boxes_within_one_tier(self):
        from kokusho_etl.langextract.printed_layout import apply_box_order, CONFIG
        changes=json.loads(CONFIG.read_bytes())['992954']['box_order']['111']['changes']
        for change in changes:
            before=change['before']
            bands=[before.copy()]
            apply_box_order(bands,[change])
            self.assertEqual(bands,[change['after']])
            with self.assertRaises(ValueError):
                apply_box_order(bands,[change])
            with self.assertRaises(ValueError):
                apply_box_order([before[:1],before[1:]],[change])
            with self.assertRaises(ValueError):
                apply_box_order([before.copy()],[{**change,'after':before[:-1]}])

    def test_numbered_variant_retry_preserves_each_sense_and_uses_separate_examples(self):
        from kokusho_etl.langextract.recovery import slot_windows,variant_sense_count
        data=json.loads(SECTIONS['992954',118][0].read_bytes())
        row=next(s for group in data['groups'] for s in group if s['index_id']=='GENKAI:003586')
        text=row['quote']
        self.assertEqual(variant_sense_count(text),7)
        for invalid in [text.replace('(四)',''),text.replace('(六)','(五)'),
                        text.replace('〈承〉',''),text.replace('(六)','(七)').replace('(七)前','(六)前')]:
            self.assertEqual(variant_sense_count(invalid),0)
        page=dict(id='992954_118',raw_text=text,lineage=dict(slots=[dict(start=0,end=len(text),hold='')]))
        window,=slot_windows(page,[[0,len(text)]],numbered=True)
        profile=window_profile(dict(profile=data['profile']),window)
        self.assertIn('7要素',profile['prompt'])
        self.assertIn('variants',profile['required_fields'])
        self.assertTrue(all(e['page']==97 for e in profile['examples']))
        self.assertNotIn('他ヨリ來ル',str(profile['examples'])+profile['prompt'])
        self.assertEqual(window['text'],text)

    def test_preserve_printed_twentieth_to_twenty_second_senses_on_held_page(self):
        from kokusho_etl.langextract.recovery import slot_windows,variant_sense_count
        data=json.loads(SECTIONS['992954',123][0].read_bytes())
        row=next(s for group in data['groups'] for s in group if s['index_id']=='GENKAI:003986')
        text=row['quote']
        self.assertEqual(variant_sense_count(text),22)
        self.assertEqual(len(row['fields']['definition']),22)
        for mark in ['(十三)','(二十)','(廿一)','(廿二)']:
            self.assertIn(mark,text)
        for bad in [text.replace('(十三)',''),text.replace('(廿一)','(二十一)'),text+'(廿三)']:
            self.assertEqual(variant_sense_count(bad),0)
        page=dict(id='992954_123',raw_text=text,lineage=dict(slots=[dict(start=0,end=len(text),hold=row['hold'])]))
        with self.assertRaises(ValueError):
            slot_windows(page,[[0,len(text)]],numbered=True)

    def test_two_sense_retry_keeps_the_introductory_note_separate(self):
        from kokusho_etl.langextract.recovery import slot_windows,two_sense_notes
        data=json.loads(SECTIONS['992954',119][0].read_bytes())
        row=next(s for group in data['groups'] for s in group if s['index_id']=='GENKAI:003676')
        text=row['quote']
        self.assertTrue(two_sense_notes(text))
        self.assertFalse(two_sense_notes(text.replace('〕','')))
        self.assertFalse(two_sense_notes(text.replace('(二)','(三)')))
        page=dict(id='992954_119',raw_text=text,lineage=dict(slots=[dict(start=0,end=len(text),hold='')]))
        window,=slot_windows(page,[[0,len(text)]],paired=True)
        profile=window_profile(dict(profile=data['profile']),window)
        self.assertTrue(window['two_sense_retry'])
        self.assertIn('annotations',profile['required_fields'])
        self.assertNotIn('汗牛充棟',str(profile['examples'])+profile['prompt'])
        from kokusho_etl.langextract.recovery import final_retry
        self.assertTrue(final_retry(data['profile'],text))
        self.assertFalse(final_retry(data['profile'],text.rstrip(')')))
        last,=slot_windows(page,[[0,len(text)]],numbered=True)
        self.assertNotEqual(last['id'],window['id'])
        retry=window_profile(dict(profile=data['profile']),last)
        self.assertIn('閉じ括弧',retry['prompt'])
        self.assertNotIn('汗牛充棟',retry['prompt'])

    def test_variant_retry_requires_the_original_frame_and_distinct_sample(self):
        from kokusho_etl.langextract.recovery import slot_windows
        data=json.loads(SECTIONS['992954',111][0].read_bytes())
        row=next(s for group in data['groups'] for s in group if s['index_id']=='GENKAI:003027')
        text=row['quote']
        page=dict(id='992954_111',raw_text=text,lineage=dict(slots=[dict(start=0,end=len(text),hold='')]))
        window,=slot_windows(page,[[0,len(text)]],paired=True)
        plan=dict(profile=data['profile'])
        profile=window_profile(plan,window)
        self.assertEqual(profile['examples'][0]['page'],97)
        self.assertNotIn('言ニ出ス',str(profile['examples']))
        self.assertEqual(row['fields']['variants'],['云','曰'])
        schema=entry_schema(profile['schema_fields'],required_fields=profile['required_fields'])
        attrs=schema['properties']['extractions']['items']['properties']['entry_attributes']
        self.assertEqual(attrs['required'],['headword','variants'])
        self.assertNotIn('云',str(schema))
        numbered,=slot_windows(page,[[0,len(text)]],numbered=True)
        self.assertNotEqual(numbered['id'],window['id'])
        both=window_profile(plan,numbered)
        self.assertTrue(any('(二)' in e['text'] for e in both['examples']))
        self.assertTrue(all(e['page']==97 for e in both['examples']))
        self.assertNotIn('言ニ出ス',str(both['examples']))
        with self.assertRaises(ValueError):
            slot_windows({**page,'raw_text':text.replace('(二)','(三)')},[[0,len(text)]],numbered=True)
        with self.assertRaises(ValueError):
            entry_schema(['headword'],required_fields=['variants'])
        with self.assertRaises(ValueError):
            window_profile(plan,{**window,'text':text.replace('〈云・曰〉','')})
        with self.assertRaises(ValueError):
            window_profile(dict(profile={**plan['profile'],'page':97}),window)

    def setUp(self):
        # Synthetic coordinates exercise both leaves, a duplicated OCR box,
        # a running title and a line split into two fragments.
        self.quote = 'いなぐら「稻倉](名)いねを入れておく藏。'
        self.attrs = dict(headword='稻倉', reading=['いなぐら'],
                          part_of_speech=['名'], definition=['いねを入れておく藏。'])
        self.layout = {'spreads':{'51':[[100,200,10,110,210,310,0,0],
                                         [0,100,10,110,210,310,0,0]]},'images':{'51':'image'}}
        page = dict(page=51,source_id='863016',id='p',raw_text='',line_regions=[],input_sha256='ocr')
        for x,y,t in [(15,12,'丁'),(115,130,'乙'),(15,220,'己'),(115,220,'丙'),
                      (15,120,'戊'),(180,50,self.quote[10:]),(160,13,'甲'),
                      (180,11,self.quote[:10]),(180,11,self.quote[:10]),(45,0,'柱')]:
            a = len(page['raw_text'])
            page['raw_text'] += t
            page['line_regions'].append([a,a+len(t),x,y,x+10,y+8])
        self.page = reorder(page,self.layout)

    def test_reorder_and_source_offsets(self):
        p=self.page
        self.assertEqual(p['raw_text'],self.quote+'甲\n乙\n丙\n丁\n戊\n己')
        self.assertEqual(p['printed_layout']['excluded'],[9])
        spans=provider_ranges(p,6,13)
        self.assertEqual([s['box'] for s in spans],[7,8,5])
        self.assertEqual(''.join(p['printed_layout']['ocr'][s['char_start']:s['char_end']]
                                 for s in spans if s['box']!=8),self.quote[6:13])
        with self.assertRaisesRegex(ValueError,'tier_crossing'):
            provider_ranges(p,0,len(self.quote)+3)
        p['printed_layout']['ocr']='壊'*100
        with self.assertRaisesRegex(ValueError,'ocr_mismatch'):
            provider_ranges(p,0,5)

    def test_locate_only_missing_unique_verbatim_quotes(self):
        e={'extraction_text':'いな','char_interval':None}
        self.assertIs(locate_unaligned(e,'いなといな'),e)
        self.assertIs(locate_unaligned(e,'イナ'),e)
        self.assertEqual(locate_unaligned(e,'あいな')['char_interval'],dict(start_pos=1,end_pos=3))
        self.assertIsNone(e['char_interval'])
        e['char_interval']={'start_pos':0,'end_pos':2}
        self.assertIs(locate_unaligned(e,'あいな'),e)

    def test_split_covers_source_and_retains_passed_chunks(self):
        plan = {'pages':[self.page], 'settings':dict(max_char_buffer=20,overlap=4)}
        left,right=expected_windows(plan)
        plan['recovery']=[{'split':[left['id']]}]
        a,b,c=expected_windows(plan)
        self.assertEqual(c,right)
        self.assertEqual(a['text']+b['text'][4:],left['text'])
        self.assertEqual(a['group_end']-b['group_start'],4)
        self.assertEqual(a['clipped_left'],left['clipped_left'])
        self.assertEqual(b['clipped_right'],left['clipped_right'])
        self.assertTrue(a['clipped_right'] and b['clipped_left'])
        with self.assertRaisesRegex(ValueError,'Unknown'):
            split_windows([left],['other'],4)
        x,y=split_windows([left],[left['id']],12)
        self.assertEqual(x['text']+y['text'][12:],left['text'])
        self.assertTrue(len(x['text'])<20 and len(y['text'])<20)
        with self.assertRaisesRegex(ValueError,'overlap'):
            split_windows([left],[left['id']],19)

    def sample(self):
        e = dict(extraction_text=self.quote,extraction_class='entry',attributes=self.attrs)
        entry = validate_extraction(locate_unaligned(e,self.quote),self.quote)
        for value in [entry,*[v for vs in entry['fields'].values() for v in vs]]:
            a,b = value['start'],value['end']
            value['source_segments']=[dict(page_id=self.page['id'],source_id='863016',
                page=51,volume='1907',char_start=a,char_end=b,raw_text=self.quote[a:b],
                image_region=[180,11,10,48],source_url='source',iiif_canvas_id='canvas')]
        row = dict(quote=self.quote,start=0,fields={**self.attrs,'headword':['稻倉']})
        return entry,row

    def test_only_complete_image_matches_and_provenance(self):
        entry,row=self.sample()
        with patch('kokusho_etl.langextract.printed_review.observations',return_value=[row]):
            accepted,held,_=compare([self.page],[entry])
        self.assertFalse(held)
        record=evidence_record(accepted[0])
        self.assertEqual(record['print_reference']['image_sha256'],'image')
        self.assertNotIn('print_reference',entry)
        spans=record['source_segments']
        cites=public_citations(spans,dict(title='辞林',edition_label='1907',
            iiif_manifest_url='url',rights='PDM',rights_url='url'))
        self.assertEqual(cites[0]['evidence_kind'],'ndl_ocr_reordered')
        self.assertEqual(cites[0]['ocr_ranges'],spans[0]['ocr_ranges'])
        # Detect a prior citation at a different offset in the provider OCR.
        raw=self.page['printed_layout']['ocr']
        a=raw.index(self.quote[:10])
        prior=dict(source_id='863016',page=51,span_start=a,span_end=a+3,quote=raw[a:a+3])
        detail=dict(senses=[dict(citations=[prior])])
        self.assertTrue(ocr_intersects(detail,record,{51:raw},'863016'))
        prior_record=dict(source_entry_key='old',source_segments=[
            dict(source_id='863016',page=51,char_start=a,char_end=a+3)])
        self.assertEqual(len(separate_conflicts([record],[prior_record])[2]),1)
        self.assertEqual(separate_conflicts([record],[record])[1],[record['source_entry_key']])

    def test_review_never_supplies_model_fields(self):
        entry,row=self.sample()
        wrong=copy.deepcopy(row)
        wrong['fields']['reading']=['いねぐら']
        for checks,reason in [([], 'printed_not_checked'),([wrong],'printed_field_mismatch'),
            ([dict(row,hold='判読不能')],'printed_image_uncertain'),
            ([dict(row,quote=self.quote+'甲')],'printed_boundary_mismatch')]:
            with patch('kokusho_etl.langextract.printed_review.observations',return_value=checks):
                accepted,held,_=compare([self.page],[entry])
            self.assertFalse(accepted)
            self.assertEqual(held[0]['reason'],reason)
        self.assertEqual(entry['fields']['reading'][0]['text'],'いなぐら')

    def test_legacy_newline_must_be_at_a_matching_ocr_boundary(self):
        lines=['いなむしろ[寢蓆](名)','ねどこに敷くむしろ。','ふとん。']
        page=''.join(lines)
        citations=[]; boxes=[]; start=0
        for line in lines:
            end=start+len(line)
            citations.append(dict(source_id='863016',page=51,span_start=start,span_end=end,quote=line))
            boxes.append(dict(char_start=start,char_end=end))
            start=end
        old=dict(senses=[dict(citations=citations)],original_text=lines[0]+lines[1]+'\n'+lines[2])
        record=dict(raw_text=page,print_reference={},source_segments=[
            dict(source_id='863016',page=51,ocr_ranges=boxes)])
        self.assertTrue(identical_ocr_entry(old,record,{51:page}))
        self.assertFalse(identical_ocr_entry(dict(old,original_text=page[:2]+'\n'+page[2:]),record,{51:page}))
        citations[1]['span_start']+=1
        self.assertFalse(identical_ocr_entry(old,record,{51:page}))

    def test_modified_model_checkpoint_cannot_be_reused(self):
        with tempfile.TemporaryDirectory() as path:
            name='chunks/first/raw.jsonl'
            raw=Path(path)/name
            raw.parent.mkdir(parents=True)
            raw.write_bytes(b'original')
            plan={'recovery':[dict(reused=['first'],hashes={name:digest(raw.read_bytes())})]}
            verify_inherited(plan,Path(path))
            raw.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'checkpoint'):
                verify_inherited(plan,Path(path))

    def test_retry_only_changes_outstanding_windows(self):
        plan = {'pages':[self.page], 'settings':dict(max_char_buffer=20,overlap=4),
                'profile':{'version':'first','prompt':'original'}}
        left,right = expected_windows(plan)
        plan['recovery']=[dict(retry_prompt=RETRY_PROMPT,split=[],reused=[left['id']],
                               revised_windows=[right['id']])]
        self.assertEqual(expected_windows(plan),[left,right])
        self.assertEqual(window_profile(plan,left)['prompt'],'original')
        self.assertEqual(window_profile(plan,right)['prompt'],RETRY_PROMPT)
        plan['recovery'][0]['revised_windows'].append(left['id'])
        with self.assertRaisesRegex(ValueError,'prompt scope'):
            expected_windows(plan)

    def test_annotation_schema_follows_print_examples(self):
        for is_list,expected in [(True,'array'),(False,'string')]:
            schema=entry_schema(['headword','annotations'],annotation_list=is_list)
            attributes=schema['properties']['extractions']['items']['properties']['entry_attributes']
            self.assertEqual(attributes['properties']['annotations']['type'],expected)

    def test_index_coverage_rejects_duplicate_bindings(self):
        entry=json.loads(Path('docs/evidence/genkai-192-193-joined.json').read_bytes())['extraction']
        row=dict(key='GENKAI:008917',page=192,headwords=['菊綴'],reading='きくとぢ',part_of_speech='名')
        catalog=dict(sha256='sha',version='test',entries=[row])
        self.assertEqual(index_coverage([entry],catalog,[192])['matched_keys'],[row['key']])
        self.assertEqual(index_coverage([entry,entry],catalog,[192])['matched_keys'],[])
        self.assertEqual(index_coverage([entry],catalog,[193])['index_entries'],0)
        other,_=self.sample()
        other_row=dict(key='test',page=51,headwords=['稻倉'],reading='いなぐら',part_of_speech='名')
        self.assertEqual(index_coverage([other],dict(catalog,entries=[other_row]),[51])['matched_keys'],[])

    def test_section_profiles_contain_only_other_page_examples(self):
        for (pid,n),(path,_,_,example_page,_,_) in SECTIONS.items():
            config=json.loads(path.read_bytes())
            profile=config['profile']
            self.assertEqual((profile['source_id'],profile['page']),(pid,n))
            self.assertNotEqual(n,example_page)
            self.assertEqual({e['page'] for e in profile['examples']},{example_page})
            self.assertNotIn('groups',profile)
            for group in config['groups']:
                for row in group:
                    for values in row['fields'].values():
                        for value in values:self.assertIn(value,row['quote'])

    def test_continuous_passages_hold_no_entry_breaks(self):
        data=json.loads(SECTIONS['992954',100][0].read_bytes())
        for passage,group in zip(data['passages'],data['groups'],strict=True):
            self.assertNotIn('\n',passage)
            self.assertEqual(passage,''.join(row['quote'] for row in group))
        self.assertIn('同ジ。いそ-ね', data['passages'][0])
        self.assertNotIn('passages',data['profile'])
        self.assertNotIn('磯寐',json.dumps(data['profile'],ensure_ascii=False))

    def test_numbered_examples_selected_from_input_without_slot_labels(self):
        data=json.loads(SECTIONS['992954',100][0].read_bytes())
        profile=data['profile']
        plan={'profile':profile}
        for i,passage in enumerate(data['passages']):
            current=window_profile(plan,{'text':passage,'id':'test'})
            selected=profile['numbered_senses'] if i==2 else profile
            self.assertEqual(current['examples'],selected['examples'])
            self.assertEqual(current['prompt'],selected['prompt'])
            for example in current['examples']:
                self.assertNotEqual(example['page'],profile['page'])
                self.assertEqual(example['text'],''.join(e['extraction_text'] for e in example['extractions']))

    def test_framed_pos_must_be_unique_in_the_actual_quote(self):
        data=json.loads(SECTIONS['992954',100][0].read_bytes())
        raw=data['passages'][2]
        prediction=dict(extraction_class='entry',extraction_text=raw,
                        char_interval=dict(start_pos=0,end_pos=len(raw)),
                        attributes=dict(headword='磯松',part_of_speech=['名']))
        with self.assertRaisesRegex(ValueError,'attribute_ambiguous'):
            validate_extraction(prediction,raw)
        fields=validate_extraction(prediction,raw,framed=True)['fields']
        self.assertEqual(fields['part_of_speech'][0]['start'],raw.index('(名)')+1)
        both=data['passages'][0]
        prediction.update(extraction_text=both,char_interval=dict(start_pos=0,end_pos=len(both)),
                          attributes=dict(headword='磯根',part_of_speech=['名']))
        with self.assertRaisesRegex(ValueError,'attribute_ambiguous'):
            validate_extraction(prediction,both,framed=True)

    def test_three_sense_alignment_requires_complete_printed_order(self):
        from kokusho_etl.langextract.grounding import numbered_offsets
        source=json.loads(Path('data/editorial/genkai-image-126.json').read_bytes())['entries']['GENKAI:004165']
        raw=source['quote']
        values=[s['original'] for s in source['senses']]
        prediction=dict(extraction_class='entry',extraction_text=raw,
                        char_interval=dict(start_pos=0,end_pos=len(raw)),
                        attributes=dict(headword='髫髮子',definition=values))
        with self.assertRaisesRegex(ValueError,'attribute_ambiguous'):
            validate_extraction(prediction,raw,framed=True)
        entry=validate_extraction(prediction,raw,framed=True,numbered_alignment=True)
        self.assertEqual([x['start'] for x in entry['fields']['definition']],[16,31,36])
        for wrong in (values[:2],values[::-1],[values[0],values[1],values[1]]):
            self.assertIsNone(numbered_offsets(raw,wrong))
        for text in (raw.replace('(二)',''),raw.replace('(二)','(三)'),raw+'童。'):
            self.assertIsNone(numbered_offsets(text,values))

    def test_annotated_senses_require_exact_intro_and_complete_numbering(self):
        data = json.loads(Path('config/extraction/genkai-253-section.json').read_bytes())
        row, = [r for group in data['groups'] for r in group if r['index_id']=='GENKAI:013547']
        raw, fields = row['quote'], row['fields']
        pred = dict(extraction_class='entry', extraction_text=raw,
                    char_interval=dict(start_pos=0, end_pos=len(raw)), attributes=fields)
        with self.assertRaisesRegex(ValueError, 'attribute_ambiguous'):
            validate_extraction(pred, raw, framed=True)
        entry = validate_extraction(pred, raw, framed=True, numbered_alignment=True)
        second = entry['fields']['definition'][1]
        self.assertEqual(second['start'], raw.index('(二)') + 3)
        self.assertEqual(raw[second['start']:second['end']], '馬。馬')
        for change in [dict(annotations=[]), dict(annotations=['小馬']),
                       dict(definition=fields['definition'][:-1]),
                       dict(definition=fields['definition'][::-1])]:
            with self.assertRaisesRegex(ValueError, 'attribute_ambiguous'):
                validate_extraction(dict(pred,attributes={**fields, **change}), raw, framed=True,
                                    numbered_alignment=True)

    def test_printed_spelling_only_on_pinned_image_and_row(self):
        from kokusho_etl.langextract.genkai_binding import image_spellings
        pin=json.loads(Path('config/extraction/transcriptions/992954-127-spellings.json').read_bytes())
        row=dict(page=127,key='GENKAI:004269',headwords=['初産'])
        self.assertEqual(image_spellings(row,pin['image_sha256']),['初産','初產'])
        self.assertEqual(image_spellings(dict(row,key='GENKAI:004268'),pin['image_sha256']),['初産'])
        with self.assertRaises(ValueError):
            image_spellings(row,'0'*64)
        with self.assertRaises(ValueError):
            image_spellings(dict(row,headwords=['産']),pin['image_sha256'])

    def test_genkai_139_preserves_index_and_printed_spellings(self):
        self.check_printed_spellings(139)

    def test_genkai_195_preserves_index_and_printed_spellings(self):
        self.check_printed_spellings(195)

    @unittest.skipUnless(Path('data/processed/genkai-992954/209.jpg').is_file(), 'needs Genkai 209')
    def test_genkai_209_sneeze_boundary_and_two_verb_classes(self):
        from kokusho_etl.genkai_drafts import image_drafts, inflections
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_continuation import continuation
        self.check_printed_spellings(209)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [209]))
        slots = page['lineage']['slots']
        self.assertEqual(len(slots), 70)
        joined = continuation(page)
        self.assertEqual(joined['index_id'], 'GENKAI:010127')
        self.assertEqual(joined['parts'][1]['text'], '發ス。クシヤミ。')
        self.assertEqual([r['box'] for r in joined['parts'][1]['ocr_ranges']], [129])
        self.assertEqual(slots[0]['headword'], '草餅')
        self.assertIn(130, slots[0]['ocr_boxes'])
        self.assertEqual([s['headword'] for s in slots if s['reading']==['くし']],
                         ['首', '髮', '櫛', '串', '奇'])
        drafts = image_drafts(209)['entries']
        for key, expected in [('GENKAI:010162', 'くじき'), ('GENKAI:010163', 'くじくる')]:
            forms = {f['text'] for f in inflections(drafts[key], 'くじく', {})}
            self.assertEqual(forms & {'くじき', 'くじくる'}, {expected})

    @unittest.skipUnless(Path('data/processed/genkai-992954/208.jpg').is_file(), 'needs Genkai 208')
    def test_genkai_208_keeps_both_printed_spellings_in_index_order(self):
        from kokusho_etl.langextract.genkai_binding import printed_headwords, index_spelling
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [208]))
        ref = page['lineage']
        self.assertEqual(len(ref['slots']), 70)
        image = ref['image_sha256']
        entry = dict(page=208, key='GENKAI:010108', headwords=['草緑', '苔緑'])
        self.assertEqual(printed_headwords(entry, image), ['草綠', '苔綠'])
        self.assertEqual(index_spelling(entry, image, '苔綠'), '苔緑')
        self.assertEqual(entry['headwords'], ['草緑', '苔緑'])
        for heads in [['苔緑', '草緑'], ['草緑'], ['草緑', '草緑']]:
            with self.assertRaises(ValueError):
                printed_headwords(dict(entry, headwords=heads), image)
        with self.assertRaises(ValueError):
            printed_headwords(entry, '0' * 64)

    @unittest.skipUnless(Path('data/processed/genkai-992954/207.jpg').is_file(), 'needs Genkai 207')
    def test_genkai_207_split_edge_and_different_conjugations(self):
        from kokusho_etl.genkai_drafts import image_drafts, inflections
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        from kokusho_etl.langextract.genkai_reconciliation import review_spec
        self.check_printed_spellings(207)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [207]))
        ref = page['lineage']
        slots = {s['index_id']: s for s in ref['slots']}
        self.assertEqual(len(slots), 76)
        self.assertEqual(ref['leading_fragment']['text'], '蔬菜ナド。')
        self.assertEqual([s['headword'] for s in ref['slots'] if s['reading']==['くくむ']],
                         ['包','銜','哺'])
        pair = [slots[k] for k in ('GENKAI:010026','GENKAI:010027')]
        audit = review_spec(207)['ordered_pairs']['GENKAI:010026']
        self.assertTrue(separate_columns(pair, audit, ref))
        for key, value in [('box', 205), ('xyxy', []), ('quote', '')]:
            bad = copy.deepcopy(audit)
            bad['split_edge'][1][key] = value
            self.assertFalse(separate_columns(pair, bad, ref))
        drafts = image_drafts(207)['entries']
        for n in [10050,10051,10052]:
            forms = inflections(drafts[f'GENKAI:{n:06}'], 'くくむ', {})
            self.assertEqual('くくむる' in [f['text'] for f in forms], n==10052)

    @unittest.skipUnless(Path('data/processed/genkai-992954/206.jpg').is_file(), 'needs Genkai 206')
    def test_genkai_206_homonyms_ruby_and_foreign_spelling(self):
        from kokusho_etl.genkai_drafts import image_drafts, inflections
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from scripts.prepare_genkai_spread import transcription_fields
        self.check_printed_spellings(206)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [206]))
        slots = {s['index_id']: s for s in page['lineage']['slots']}
        self.assertEqual(len(slots), 56)
        self.assertEqual([k for k, s in slots.items() if s['hold']],
                         [f'GENKAI:{n:06}' for n in (9938, 9965, 9971, 9973, 9981)])
        for n, box in [(9928, 16), (9935, 50), (9941, 119), (9946, 185),
                       (9946, 63), (9958, 179), (9958, 186), (9978, 301)]:
            self.assertEqual([k for k, s in slots.items() if box in s['ocr_boxes']],
                             [f'GENKAI:{n:06}'])
        drafts = image_drafts(206)['entries']
        line = Path('config/extraction/transcriptions/992954-206.txt').read_text().splitlines()[34]
        gloss = drafts['GENKAI:009960']['senses'][0]['original']
        self.assertIn('Kilo gramme.', gloss)
        self.assertEqual(transcription_fields(line)[4:], [gloss])
        self.assertEqual(transcription_fields(line+' ?確認 保留')[4:], [gloss, '?確認 保留'])
        self.assertEqual([f['text'] for f in inflections(drafts['GENKAI:009978'], 'く', {})],
                         ['くる', 'くれ', 'こ', 'き', 'こよ'])
        self.assertTrue(drafts['GENKAI:009972']['quote'].startswith('く五十音圖'))

    @unittest.skipUnless(Path('data/processed/genkai-992954/205.jpg').is_file(), 'needs Genkai 205')
    def test_genkai_205_gutter_ruby_and_homonyms(self):
        from kokusho_etl.genkai_drafts import image_drafts, inflections
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        self.check_printed_spellings(205)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [205]))
        self.assertEqual(page['lineage']['leading_fragment']['index_id'], 'GENKAI:009856')
        slots = {s['index_id']: s for s in page['lineage']['slots']}
        self.assertEqual(len(slots), 69)
        self.assertEqual([k for k, s in slots.items() if s['hold']],
                         [f'GENKAI:{n:06}' for n in (9912, 9915, 9920, 9923)])
        for n, box in [(9862, 51), (9867, 104), (9877, 106), (9888, 172),
                       (9902, 229), (9915, 293), (9920, 313), (9925, 344)]:
            self.assertEqual([k for k, s in slots.items() if box in s['ocr_boxes']],
                             [f'GENKAI:{n:06}'])
        drafts = image_drafts(205)['entries']
        self.assertEqual([drafts[f'GENKAI:{n:06}']['senses'][0]['original'][-2:]
                          for n in (9870, 9871)], ['蟋蟀', '螽斯'])
        self.assertEqual([[f['text'] for f in inflections(drafts[f'GENKAI:{n:06}'], 'きりぬく', {})]
                          for n in (9905, 9906)],
                         [['きりぬけ', 'きりぬか', 'きりぬき'],
                          ['きりぬくる', 'きりぬくれ', 'きりぬけ', 'きりぬけよ']])

    @unittest.skipUnless(Path('data/processed/genkai-992954/204.jpg').is_file(), 'needs Genkai 204')
    def test_genkai_204_leading_example_ruby_and_senses(self):
        from kokusho_etl.genkai_drafts import image_drafts, inflections
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        self.check_printed_spellings(204)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [204]))
        carry = page['lineage']['leading_fragment']
        self.assertEqual((carry['index_id'], carry['text']), ('GENKAI:009781', 'ン「寢ニー」'))
        slots = {s['index_id']: s for s in page['lineage']['slots']}
        self.assertEqual(len(slots), 75)
        self.assertEqual([k for k, s in slots.items() if s['hold']],
                         [f'GENKAI:{n:06}' for n in (9785, 9835, 9840, 9845, 9851, 9856)])
        for n, box in [(9787, 22), (9788, 26), (9812, 130), (9825, 193),
                       (9829, 211), (9833, 234), (9846, 329), (9848, 342)]:
            self.assertEqual([k for k, s in slots.items() if box in s['ocr_boxes']],
                             [f'GENKAI:{n:06}'])
        drafts = image_drafts(204)['entries']
        self.assertEqual([len(drafts[f'GENKAI:{n:06}']['senses']) for n in (9846, 9847, 9848)],
                         [4, 1, 3])
        self.assertEqual([f['text'] for f in inflections(drafts['GENKAI:009803'], 'きよむ', {})],
                         ['きよむる', 'きよむれ', 'きよめ', 'きよめよ'])

    @unittest.skipUnless(Path('data/processed/genkai-992954/203.jpg').is_file(), 'needs Genkai 203')
    def test_genkai_203_right_edge_ruby_and_homographs(self):
        from kokusho_etl.genkai_drafts import image_drafts, inflections
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        self.check_printed_spellings(203)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [203]))
        slots = {s['index_id']: s for s in page['lineage']['slots']}
        self.assertEqual(len(slots), 86)
        self.assertEqual([k for k, s in slots.items() if s['hold']], ['GENKAI:009708'])
        for n, box in [(9696, 1), (9702, 31), (9702, 32), (9704, 45), (9708, 67),
                       (9722, 136), (9769, 384), (9775, 411), (9776, 416)]:
            self.assertEqual([k for k, s in slots.items() if box in s['ocr_boxes']],
                             [f'GENKAI:{n:06}'])
        drafts = image_drafts(203)['entries']
        self.assertEqual(len(drafts['GENKAI:009749']['senses']), 6)
        self.assertEqual([len(drafts[key]['senses']) for key in ('GENKAI:009780', 'GENKAI:009781')], [3, 1])
        self.assertNotIn('paradigm', drafts['GENKAI:009748'])
        self.assertEqual([f['text'] for f in inflections(drafts['GENKAI:009771'], 'きよし', {})],
                         ['きよき', 'きよけれ', 'きよく'])

    @unittest.skipUnless(Path('data/processed/genkai-992954/202.jpg').is_file(), 'needs Genkai 202')
    def test_genkai_202_left_edge_and_two_verbs_for_kesu(self):
        from kokusho_etl.genkai_drafts import image_drafts, inflections
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        self.check_printed_spellings(202)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [202]))
        slots = {s['index_id']: s for s in page['lineage']['slots']}
        self.assertEqual(len(slots), 81)
        self.assertEqual([k for k, s in slots.items() if s['hold']], ['GENKAI:009624'])
        for n, box in [(9668, 279), (9684, 351)]:
            self.assertIn(box, slots[f'GENKAI:{n:06}']['ocr_boxes'])
        drafts = image_drafts(202)['entries']
        for key, reading, expected in [
                ('GENKAI:009672', 'きやす', ['きやせ', 'きやさ', 'きやし']),
                ('GENKAI:009689', 'きゆ', ['きゆる', 'きゆれ', 'きえ', 'きえよ'])]:
            self.assertEqual(slots[key]['headword'], '消')
            self.assertEqual([f['text'] for f in inflections(drafts[key], reading, {})], expected)
        self.assertEqual(len(drafts['GENKAI:009689']['senses']), 4)

    @unittest.skipUnless(Path('data/processed/genkai-992954/201.jpg').is_file(), 'needs Genkai 201')
    def test_genkai_201_homonyms_ruby_and_adjective(self):
        from kokusho_etl.genkai_drafts import image_drafts, inflections
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        self.check_printed_spellings(201)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [201]))
        slots = {s['index_id']: s for s in page['lineage']['slots']}
        self.assertEqual(len(slots), 86)
        for n, box in [(9536, 27), (9557, 199), (9586, 282), (9603, 370)]:
            self.assertIn(box, slots[f'GENKAI:{n:06}']['ocr_boxes'])
            self.assertNotIn(box, slots[f'GENKAI:{n-1:06}']['ocr_boxes'])
        self.assertEqual(len(slots['GENKAI:009540']['definition']), 3)
        self.assertEqual(len(slots['GENKAI:009589']['definition']), 4)
        drafts = image_drafts(201)['entries']
        self.assertNotIn('paradigm', drafts['GENKAI:009602'])
        forms = inflections(drafts['GENKAI:009603'], 'ぎやうぎやうし', {})
        self.assertEqual([f['text'] for f in forms],
                         ['ぎやうぎやう'+s for s in ('しき', 'しけれ', 'しく')])

    @unittest.skipUnless(Path('data/processed/genkai-992954/200.jpg').is_file(), 'needs Genkai 200')
    def test_genkai_200_parallel_readings_and_verb_tables(self):
        from kokusho_etl.genkai_drafts import image_drafts, inflections
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [200]))
        slots = {s['index_id']: s for s in page['lineage']['slots']}
        self.assertEqual(len(slots), 81)
        for n, first, second in [(9458, '禁色', '近日'), (9465, '今上', '謹上'),
                                 (9490, '金錢花', '金盞花')]:
            left, right = [slots[f'GENKAI:{i:06}'] for i in (n, n+1)]
            self.assertEqual((left['headword'], right['headword']), (first, second))
            self.assertFalse(set(left['ocr_boxes']).intersection(right['ocr_boxes']))
        self.assertEqual(len(slots['GENKAI:009490']['definition']), 3)
        drafts = image_drafts(200)['entries']
        for key, stem in [('GENKAI:009476', 'きん'), ('GENKAI:009477', 'ぎん')]:
            forms = inflections(drafts[key], stem+'ず', {})
            self.assertEqual([f['text'] for f in forms],
                             [stem+s for s in ('ずる', 'ずれ', 'ぜ', 'じ', 'ぜよ')])

    @unittest.skipUnless(Path('data/processed/genkai-992954/199.jpg').is_file(), 'needs Genkai 199')
    def test_genkai_199_gutter_tier_breaks_and_repeated_ocr(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        self.check_printed_spellings(199)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [199]))
        ref = page['lineage']
        slots = {s['index_id']: s for s in ref['slots']}
        self.assertEqual(len(slots), 76)
        self.assertTrue(slots['GENKAI:009397']['definition'][0].endswith('務メザルヲ得ザル事。'))
        self.assertEqual(slots['GENKAI:009421']['definition'][1], '轉ジテ、快カラズ思フヿ。「ーニサハル」')
        self.assertTrue(slots['GENKAI:009431']['definition'][0].endswith('「恐惶ー」'))
        self.assertEqual(slots['GENKAI:009410']['definition'], ['チカメ。近視眼'])
        for a, b in [(5, 192), (6, 193), (191, 194), (375, 389)]:
            start, end, *coords = ref['ocr_regions'][a]
            left, right, *other = ref['ocr_regions'][b]
            self.assertEqual(coords, other)
            self.assertNotEqual(start, left)
            self.assertEqual(ref['ocr'][start:end], ref['ocr'][left:right])
            owners = [s for s in slots.values() if {a, b}.intersection(s['ocr_boxes'])]
            self.assertEqual(len(owners), 1)
            self.assertTrue({a, b}.issubset(owners[0]['ocr_boxes']))
        for n, box in [(9415, 215), (9415, 216), (9420, 245), (9439, 346), (9443, 366)]:
            owners = [key for key, s in slots.items() if box in s['ocr_boxes']]
            self.assertEqual(owners, [f'GENKAI:{n:06}'])

    @unittest.skipUnless(Path('data/processed/genkai-992954/198.jpg').is_file(), 'needs Genkai 198')
    def test_genkai_198_kyubun_and_side_readings(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        self.check_printed_spellings(198)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [198]))
        slots = {s['index_id']: s for s in page['lineage']['slots']}
        self.assertEqual(len(slots), 88)
        self.assertEqual(slots['GENKAI:009352']['definition'], ['給料ノ高。'])
        self.assertEqual(slots['GENKAI:009352']['ocr_boxes'], [183, 184, 185, 182])
        for n, box in [(9294, 51), (9294, 52), (9297, 76), (9363, 231), (9364, 235)]:
            owners = [key for key, s in slots.items() if box in s['ocr_boxes']]
            self.assertEqual(owners, [f'GENKAI:{n:06}'])

    @unittest.skipUnless(Path('data/processed/genkai-992954/197.jpg').is_file(), 'needs Genkai 197')
    def test_genkai_197_keeps_kihai_columns_separate(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        from kokusho_etl.langextract.genkai_reconciliation import review_spec
        self.check_printed_spellings(197)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [197]))
        ref = page['lineage']
        pair = [s for s in ref['slots'] if s['headword'] == '氣配']
        audit = review_spec(197)['ordered_pairs']['GENKAI:009280']
        self.assertEqual(pair[0]['definition'], ['きくばりニ同ジ。'])
        self.assertIn('相場', pair[1]['definition'][0])
        self.assertTrue(separate_columns(pair, audit, ref))
        self.assertFalse(separate_columns(pair[::-1], audit, ref))
        self.assertFalse(separate_columns(pair, {}, ref))
        changed = copy.deepcopy(audit)
        changed['parallel_glosses'][8]['xyxy'][0] += 1
        self.assertFalse(separate_columns(pair, changed, ref))
        self.assertFalse(separate_columns(pair, audit, dict(ref, ocr='')))

    @unittest.skipUnless(Path('data/processed/genkai-992954/196.jpg').is_file(), 'needs Genkai 196')
    def test_genkai_196_paired_kyudo_keeps_its_own_column(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_binding import load_catalog, distinct_printed_heading
        self.check_printed_spellings(196)
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [196]))
        ref = page['lineage']
        slots = {s['index_id']: s for s in ref['slots']}
        entries = {e['key']: e for e in load_catalog(profile)['entries'] if e['page'] == 196}
        keys = ['GENKAI:009192', 'GENKAI:009193']
        single, paired = (slots[k] for k in keys)
        self.assertTrue(single['hold'])
        a, b = paired['start'], paired['end']
        record = dict(raw_text=page['raw_text'][a:b],
                      source_segments=[dict(page_id=page['id'], char_start=a, char_end=b)],
                      fields=dict(headword=[dict(text='急度')], variants=[dict(text='屹度')]),
                      image_reference=dict(image_sha256=ref['image_sha256'], ocr_boxes=paired['ocr_boxes']))
        self.assertEqual(distinct_printed_heading(record, keys, entries, page), keys[1])
        record['fields'].pop('variants')
        self.assertIsNone(distinct_printed_heading(record, keys, entries, page))
        self.assertNotIn(265, slots['GENKAI:009195']['ocr_boxes'])
        self.assertIn(265, slots['GENKAI:009196']['ocr_boxes'])
        self.assertEqual(slots['GENKAI:009215']['ocr_boxes'][-2:], [384, 385])

    @unittest.skipUnless(Path('data/processed/genkai-992954/302.jpg').exists(), 'needs the 品・科 scan')
    def test_genkai_302_separates_variant_from_independent_tree_heading(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_binding import load_catalog, distinct_variant_siblings
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [302]))
        ref = page['lineage']
        entries = {e['key']: e for e in load_catalog(profile)['entries'] if e['page'] == 302}
        keys = ['GENKAI:016790', 'GENKAI:016791']
        first, second = [s for s in ref['slots'] if s['index_id'] in keys]
        a, b = first['start'], first['end']
        record = dict(raw_text=page['raw_text'][a:b],
                      source_segments=[dict(page_id=page['id'], char_start=a, char_end=b)],
                      fields=dict(headword=[dict(text='品')], variants=[dict(text='科')]),
                      image_reference=dict(image_sha256=ref['image_sha256'], ocr_boxes=first['ocr_boxes']))
        match = {(302, 'しな', '科', entries[keys[0]]['part_of_speech']): keys}
        def siblings():
            return distinct_variant_siblings(record, entries[keys[0]], match, entries, page)
        self.assertEqual(siblings(), {keys[1]})
        second['ocr_boxes'].append(first['ocr_boxes'][0])
        self.assertFalse(siblings())
        second['ocr_boxes'].pop()
        record['fields']['variants'] = []
        self.assertFalse(siblings())

    @unittest.skipUnless(Path('data/processed/genkai-992954/195.jpg').is_file(), 'needs Genkai 195')
    def test_genkai_195_separates_single_headings_from_paired_variants(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_binding import load_catalog, distinct_printed_heading
        profile = load_profile("genkai")
        _, (page,) = prepare_section(profile, source_pages(profile, [195]))
        ref = page['lineage']
        entries = {e['key']: e for e in load_catalog(profile)['entries'] if e['page'] == 195}
        slots = {s['index_id']: s for s in ref['slots']}
        paired = 'GENKAI:009136'
        for key in ('GENKAI:009134', 'GENKAI:009135'):
            keys = [key, paired]
            slot = slots[key]
            a, b = slot['start'], slot['end']
            record = dict(raw_text=page['raw_text'][a:b],
                          source_segments=[dict(page_id=page['id'], char_start=a, char_end=b)],
                          fields=dict(headword=[dict(text=slot['headword'])]),
                          image_reference=dict(image_sha256=ref['image_sha256'], ocr_boxes=slot['ocr_boxes']))
            self.assertEqual(distinct_printed_heading(record, keys, entries, page), key)
            self.assertIsNone(distinct_printed_heading(record, keys[::-1], entries, page))
            wrong = copy.deepcopy(record)
            wrong['image_reference']['image_sha256'] = '0' * 64
            self.assertIsNone(distinct_printed_heading(wrong, keys, entries, page))
            wrong = copy.deepcopy(record)
            wrong['fields']['variants'] = [dict(text='吉祥')]
            self.assertIsNone(distinct_printed_heading(wrong, keys, entries, page))
            for other in ([], [dict(slots[paired], ocr_boxes=slot['ocr_boxes'])]):
                altered = dict(page, lineage=dict(ref, slots=[slot, *other]))
                self.assertIsNone(distinct_printed_heading(record, keys, entries, altered))

    def test_genkai_180_preserves_index_and_printed_spellings(self):
        self.check_printed_spellings(180)

    def test_genkai_179_preserves_index_and_printed_spellings(self):
        self.check_printed_spellings(179)

    def test_genkai_140_preserves_index_and_printed_spellings(self):
        self.check_printed_spellings(140)

    def test_genkai_141_preserves_index_and_printed_spellings(self):
        self.check_printed_spellings(141)

    def test_genkai_145_preserves_index_and_printed_spellings(self):
        self.check_printed_spellings(145)

    def test_genkai_146_preserves_index_and_printed_spellings(self):
        self.check_printed_spellings(146)

    def test_genkai_148_preserves_index_and_printed_spellings(self):
        self.check_printed_spellings(148)

    def test_genkai_150_preserves_index_and_printed_spellings(self):
        from kokusho_etl.langextract.genkai_binding import printed_headwords, index_spelling
        self.check_printed_spellings(150)
        pin=json.loads(Path('config/extraction/transcriptions/992954-150-spellings.json').read_bytes())
        row=dict(page=150,key='GENKAI:006040',headwords=['趣','卦'])
        self.assertEqual(printed_headwords(row,pin['image_sha256']),['趣','赴'])
        self.assertEqual(index_spelling(row,pin['image_sha256'],'赴'),'卦')
        self.assertEqual(printed_headwords(dict(row,key='GENKAI:006041'),pin['image_sha256']),['趣','卦'])
        self.assertEqual(row['headwords'],['趣','卦'])

    def test_genkai_155_and_156_keep_the_original_index(self):
        from kokusho_etl.langextract.genkai_binding import printed_headwords
        self.check_printed_spellings(155)
        self.check_printed_spellings(156)
        pin=json.loads(Path('config/extraction/transcriptions/992954-156-spellings.json').read_bytes())
        other=dict(page=156,key='GENKAI:006313',headwords=['慷概'])
        self.assertEqual(printed_headwords(other,pin['image_sha256']),['慷概'])

    def test_genkai_159_kana_only_index_has_printed_frame(self):
        from kokusho_etl.langextract.genkai_binding import image_spellings, index_spelling
        self.check_printed_spellings(159)
        pin=json.loads(Path('config/extraction/transcriptions/992954-159-spellings.json').read_bytes())
        row=dict(page=159,key='GENKAI:006558',headwords=['かがりまつ'])
        self.assertEqual(image_spellings(row,pin['image_sha256']),['かがりまつ','篝松'])
        self.assertEqual(index_spelling(row,pin['image_sha256'],'篝松'),'かがりまつ')
        with self.assertRaises(ValueError):
            image_spellings(dict(row,headwords=['かがりまつ','松']),pin['image_sha256'])

    def test_genkai_177_only_second_kahiwoke_has_missing_frame(self):
        from kokusho_etl.langextract.genkai_binding import image_spellings
        self.check_printed_spellings(177)
        pin=json.loads(Path('config/extraction/transcriptions/992954-177-spellings.json').read_bytes())
        first=dict(page=177,key='GENKAI:007830',headwords=['貝桶'])
        self.assertEqual(image_spellings(first,pin['image_sha256']),['貝桶'])

    def test_genkai_178_reply_frame_preserves_kana_index(self):
        self.check_printed_spellings(178)

    def test_chigyo_keeps_the_printed_kana_and_index_reading_distinct(self):
        from kokusho_etl.langextract.genkai_binding import printed_reading
        image = 'b0ab600e7a0d80263252f8b9d35065ec5444674b3a13c2de16b5727cebe08e91'
        row = dict(key='GENKAI:023324', page=392, headwords=['知行'],
                   part_of_speech='名', reading='ちぎよう')
        self.assertEqual(printed_reading(row, image), 'ちぎやう')
        self.assertEqual(row['reading'], 'ちぎよう')
        self.assertEqual(printed_reading(row, None), 'ちぎよう')
        self.assertEqual(printed_reading(dict(row, key='GENKAI:023325'), image), 'ちぎよう')
        with self.assertRaises(ValueError):
            printed_reading(row, '0'*64)
        for change in (dict(page=391), dict(headwords=['持經']), dict(part_of_speech='副'),
                       dict(reading='ちぎやう')):
            with self.assertRaises(ValueError):
                printed_reading(dict(row, **change), image)

    def test_genkai_406_side_reading_does_not_rewrite_other_tsusho(self):
        from kokusho_etl.langextract.genkai_binding import printed_reading
        image = '289b29e7cd63cb1084cde876053c551a88aebe8893dca12b0b3767165608ba77'
        row = dict(key='GENKAI:024234', page=406, headwords=['通商'],
                   part_of_speech='名', reading='つうしよう')
        self.assertEqual(printed_reading(row, image), 'つうしやう')
        self.assertEqual(printed_reading(row, None), 'つうしよう')
        other = dict(row, key='GENKAI:024236', headwords=['通稱'])
        self.assertEqual(printed_reading(other, image), 'つうしよう')
        with self.assertRaises(ValueError):
            printed_reading(dict(row, headwords=['通稱']), image)
        with self.assertRaises(ValueError):
            printed_reading(row, '0' * 64)

    def test_genkai_447_nakayama_reading_is_specific_to_the_scan(self):
        from kokusho_etl.langextract.genkai_binding import printed_reading
        image = '798fd627bdd6dadfb5d409a3a5886b476aaaec65477cee92f91fb97b6e71c1f0'
        row = dict(key='GENKAI:027057', page=447, headwords=['中山菎蒻'],
                   part_of_speech='名', reading='なかやまごんにやく')
        self.assertEqual(printed_reading(row, image), 'なかやまどんにやく')
        self.assertEqual(printed_reading(row, None), 'なかやまごんにやく')
        with self.assertRaises(ValueError):
            printed_reading(dict(row, reading='なかやまどんにやく'), image)
        with self.assertRaises(ValueError):
            printed_reading(row, '0' * 64)

    def test_genkai_later_printed_and_index_spellings(self):
        for page in (179, 180, 182, 183, 184, 185):
            with self.subTest(page=page):
                self.check_printed_spellings(page)

    def check_printed_spellings(self,page):
        from kokusho_etl.langextract.genkai_binding import image_spellings, index_spelling
        pin=json.loads(Path(f'config/extraction/transcriptions/992954-{page}-spellings.json').read_bytes())
        for key,(indexed,printed) in pin['entries'].items():
            row=dict(page=page,key=key,headwords=[indexed])
            self.assertEqual(image_spellings(row,pin['image_sha256']),[indexed,printed])
            self.assertEqual(index_spelling(row,pin['image_sha256'],printed),indexed)
            with self.assertRaises(ValueError):
                index_spelling(row,pin['image_sha256'],'別項目')
            self.assertEqual(row['headwords'],[indexed])
            with self.assertRaises(ValueError):
                image_spellings(row,'0'*64)

    def test_printed_variant_stays_in_second_position_without_altering_index(self):
        from kokusho_etl.langextract.genkai_binding import image_spellings,printed_headwords
        pin=json.loads(Path('config/extraction/transcriptions/992954-129-spellings.json').read_bytes())
        row=dict(page=129,key='GENKAI:004445',headwords=['生','産'])
        self.assertEqual(printed_headwords(row,pin['image_sha256']),['生','產'])
        self.assertEqual(image_spellings(row,pin['image_sha256']),['生','産','產'])
        self.assertEqual(row['headwords'],['生','産'])

    def test_image_offsets_never_stand_in_for_ocr_offsets(self):
        span=dict(page=100,char_start=0,char_end=5,evidence_kind='image_transcription_unreviewed',
                  ocr_ranges=[dict(box=2,char_start=6,char_end=8)])
        record=dict(source_segments=[span])
        raw='いそね(名)磯根'
        cite=dict(source_id='992954',page=100,span_start=0,span_end=3,quote='いそね')
        detail=dict(senses=[dict(citations=[cite])])
        self.assertFalse(ocr_intersects(detail,record,{100:raw},'992954'))
        cite.update(span_start=6,span_end=8,quote='磯根')
        self.assertTrue(ocr_intersects(detail,record,{100:raw},'992954'))
        cite.update(evidence_kind='image_transcription_unreviewed',span_start=55,span_end=58,
                    ocr_ranges=[dict(char_start=7,char_end=9)])
        self.assertTrue(ocr_intersects(detail,record,{100:raw},'992954'))
        del cite['ocr_ranges']
        self.assertFalse(ocr_intersects(detail,record,{100:raw},'992954'))


class GenkaiSpreadTests(unittest.TestCase):
    def test_complete_index_order_and_separate_input(self):
        data=json.loads(SECTIONS['992954',101][0].read_bytes())
        rows=[s for g in data['groups'] for s in g]
        self.assertEqual(len(rows),74)
        self.assertEqual([s['index_id'] for s in rows],[f'GENKAI:{i:06d}' for i in range(2256,2330)])
        self.assertTrue(rows[-1]['hold'])
        self.assertTrue(any(len(s['ranges'])>1 for s in rows))
        self.assertEqual(len({s['location'] for s in rows}),6)
        self.assertNotIn('GENKAI:',json.dumps(data['profile']))
        self.assertNotIn('GENKAI:',''.join(data['passages']))

    def test_repeated_heading_and_kana_only_pos(self):
        data=json.loads(SECTIONS['992954',101][0].read_bytes())
        for row in (s for group in data['groups'] for s in group if s['index_id'] in ('GENKAI:002263','GENKAI:002267')):
            quote=row['quote']
            prediction=dict(extraction_class='entry',extraction_text=quote,attributes=row['fields'],
                            char_interval=dict(start_pos=0,end_pos=len(quote)))
            record=validate_extraction(prediction,quote,framed=True)
            self.assertEqual(record['fields']['part_of_speech'][0]['start'],quote.index('(名)')+1)
            if '【' in quote:
                self.assertEqual(record['fields']['headword'][0]['start'],quote.index('【')+1)
