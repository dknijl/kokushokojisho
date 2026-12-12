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
        entry,_=self.sample()
        row=dict(key='test',page=51,headwords=['稻倉'],reading='いなぐら',part_of_speech='名')
        catalog=dict(sha256='sha',version='test',entries=[row])
        self.assertEqual(index_coverage([entry],catalog,[51])['matched_keys'],['test'])
        self.assertEqual(index_coverage([entry,entry],catalog,[51])['matched_keys'],[])
        self.assertEqual(index_coverage([entry],catalog,[52])['index_entries'],0)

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

    def test_genkai_140_preserves_index_and_printed_spellings(self):
        self.check_printed_spellings(140)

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
