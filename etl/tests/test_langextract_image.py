"""Grounding checks for the NDL 3438234 image experiment, without a network."""
import json
import tempfile
import unittest
from pathlib import Path

from kokusho_etl.langextract.image_page import CONFIG,check_slot,column_windows,verify_responses


class ImageTest(unittest.TestCase):
    def test_variant_window_preserves_column_offsets_and_prior_profiles(self):
        from kokusho_etl.langextract.recovery import window_profile
        text='嵩 タケ 山大曰一山高也 又作崧'
        page=dict(id='3438234_3',raw_text='穗 タルヒ\n\n'+text+'\n嶽 同\n谷 コク タニ')
        self.assertEqual(len(column_windows(page,6000)),2)
        page['lineage']=dict(isolate_variant_notes=True)
        windows=column_windows(page,6000)
        self.assertEqual(len(windows),3)
        for w in windows:
            self.assertEqual(page['raw_text'][w['group_start']:w['group_end']], w['text'])
        profile=dict(isolate_variant_notes=True,prompt='抽出')
        mixed,=[w for w in windows if w.get('variant_note')]
        self.assertEqual(mixed['text'],text)
        self.assertEqual(window_profile({'profile':profile},mixed)['required_fields'],['annotations','definition'])
        self.assertNotIn('required_fields',profile)
        ordered=window_profile({'profile':dict(profile,ordered_note_fields=True)},mixed)
        self.assertEqual(ordered['required_fields'],['reading','definition','annotations'])
        for word in text.split():
            self.assertNotIn(word,ordered['prompt'])

    def test_variant_note_is_required_separately_from_gloss(self):
        text='嵩 タケ 山大曰一山高也 又作崧'
        slot=dict(start=0,end=len(text),headword='嵩',reading=['タケ'],annotations='又作崧',
                  definition=['山大曰一山高也'],ocr_boxes=[13,18,19,22,24],hold='',
                  category='地儀付',category_box=12)
        page=dict(input_sha256='t',lineage=dict(slots=[slot],image_sha256='i',ocr_sha256='o'))
        fields={k:[dict(text=v,source_segments=[{}])] for k,v in zip(
            ['headword','reading','definition','annotations'],text.split(),strict=True)}
        entry=dict(start=0,end=len(text),raw_text=text,source_segments=[{}],fields=fields)
        check_slot(entry,page)
        variant=fields.pop('annotations')
        with self.assertRaisesRegex(ValueError,'image_field_mismatch'):
            check_slot(entry,page)
        fields['definition'].extend(variant)
        with self.assertRaisesRegex(ValueError,'image_field_mismatch'):
            check_slot(entry,page)

    def test_bulk_extraction_preserves_pages_in_order(self):
        from kokusho_etl.langextract.image_page import source_groups
        pages=[dict(source_id='3439535',page=n) for n in range(99,104)]
        self.assertEqual(list(source_groups(pages)),[pages[:2],pages[2:3],pages[3:]])

    def setUp(self):
        self.config=json.loads(CONFIG.read_text())
        self.audit=json.loads(CONFIG.with_suffix('.audit.json').read_text())

    def test_setsuyo_schema_contains_no_reference_values(self):
        from kokusho_etl.langextract.models import entry_schema
        from kokusho_etl.langextract.evaluation import independent_pages
        from kokusho_etl.langextract.image_page import PROFILES
        path,*_ = PROFILES['3439535',101]
        config=json.loads(path.read_bytes())
        self.assertEqual(len(config['columns']),13)
        self.assertEqual(sum(len(c.splitlines()) for c in config['columns']),61)
        independent_pages(config,[dict(source_id='3439535',page=101)])
        with self.assertRaisesRegex(ValueError,'few-shot'):
            independent_pages(config,[dict(source_id='3439535',page=103)])
        item=entry_schema(config['schema_fields'])['properties']['extractions']['items']
        self.assertFalse(item['additionalProperties'])
        props=item['properties']['entry_attributes']['properties']
        self.assertEqual(set(props),{'headword','reading','definition','annotations'})
        self.assertEqual(props['definition'],{'type':'array','items':{'type':'string'}})

    def test_gloss_cannot_be_replaced_by_an_annotation(self):
        slot=dict(start=0,end=11,headword='物相',reading=['モツサウ'],annotations='',
                  definition=['盛飯器'],ocr_boxes=[28,29],hold='',category='財宝',category_box=23)
        page=dict(input_sha256='t',lineage=dict(slots=[slot],image_sha256='i',ocr_sha256='o'))
        fields={k:[{'text':v,'source_segments':[{}]}] for k,v in
                [('headword','物相'),('reading','モツサウ'),('definition','盛飯器')]}
        entry=dict(start=0,end=11,raw_text='物相 モツサウ 盛飯器',source_segments=[{}],fields=fields)
        check_slot(entry,page)
        fields['annotations']=fields.pop('definition')
        with self.assertRaisesRegex(ValueError,'field_mismatch'):check_slot(entry,page)

    def test_columns_and_ocr_boxes_are_exhaustive(self):
        text='\n\n'.join(self.config['columns'])
        windows=column_windows({'id':'3438234_3','raw_text':text},6000)
        self.assertEqual(len(windows),5)
        boxes=list(self.audit['outside'])
        for w,col in zip(windows,self.audit['columns'],strict=True):
            self.assertEqual(w['text'],text[w['group_start']:w['group_end']])
            for line,slot in zip(w['text'].splitlines(),col['slots'],strict=True):
                head,readings,note,ids,hold=slot
                self.assertEqual(line,' '.join([head,*readings]+([note] if note else [])))
                if '〓' in line:self.assertTrue(hold)
                boxes.extend(ids)
        self.assertEqual(sorted(boxes),list(range(89)))
        self.assertEqual(sum(len(c['slots']) for c in self.audit['columns']),28)
        for example in self.config['examples']:
            self.assertEqual(example['page'],31)
            self.assertEqual(example['text'],'\n'.join(e['extraction_text'] for e in example['extractions']))

    def test_ditto_is_never_a_reading_or_a_definition(self):
        head,readings,note,ids,hold=self.audit['columns'][2]['slots'][2]
        self.assertEqual((head,note),('干','同'))
        slot=dict(start=0,end=3,headword=head,reading=readings,annotations=note,
                  ocr_boxes=ids,hold=hold,category='地儀付',category_box=12)
        page=dict(input_sha256='t',lineage=dict(slots=[slot],image_sha256='i',ocr_sha256='o'))
        for field in ['reading','definition','annotations']:
            entry=dict(start=0,end=3,raw_text='干 同',source_segments=[{}],fields={
                'headword':[dict(text=head,source_segments=[{}])],
                field:[dict(text=note,source_segments=[{}])]})
            if field!='annotations':
                with self.assertRaisesRegex(ValueError,'image_field_mismatch'):check_slot(entry,page)
            else:
                check_slot(entry,page)
                self.assertEqual(entry['source_segments'][0]['evidence_kind'],'image_transcription_unreviewed')
                slot['hold']='再確認'
                with self.assertRaisesRegex(ValueError,'uncertain'):check_slot(entry,page)
                entry['end']=2
                with self.assertRaisesRegex(ValueError,'boundary'):check_slot(entry,page)

    def test_no_import_without_inference_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)/'chunks'/'w'
            (target/'requests').mkdir(parents=True)
            (target/'raw.jsonl').write_text('{"extractions":[]}')
            plan={'windows':[{'id':'w'}]}
            with self.assertRaisesRegex(ValueError,'Missing model'):verify_responses(plan,Path(directory))
            call={'ordinal':0,'outputs':[{'output':json.dumps({'extractions':[{'entry':'谷 コク タニ'}]})}]}
            (target/'requests'/'one.json').write_text(json.dumps(call))
            with self.assertRaisesRegex(ValueError,'differs'):verify_responses(plan,Path(directory))


@unittest.skipUnless(Path('data/processed/iroha-3438234-3/original.jpg').exists(),'requires NDL scans')
class IrohaReadingRevision(unittest.TestCase):
    def test_changed_offset_conflict_requires_exact_existing_id(self):
        from scripts.iroha_revision_report import check_retained
        prior={'key':'314394311126826309'}
        conflict=dict(source_entry_key='key',reason='existing_publication_conflict',
                      existing_ids=[prior['key']])
        check_retained(prior,[conflict])
        for errors in ([],[conflict,conflict],[dict(conflict,existing_ids=['other'])],
                       [dict(conflict,existing_ids=[prior['key'],'other'])],
                       [dict(conflict,source_entry_key='other')]):
            with self.assertRaises(ValueError):
                check_retained(prior,errors)

    def test_side_note_is_held_without_dropping_the_separate_reference(self):
        from kokusho_etl.langextract.corpus import load_profile,source_pages
        from kokusho_etl.langextract.image_page import prepare,column_windows,defer_unreadable_field
        from kokusho_etl.langextract.recovery import window_profile
        profile=load_profile('iroha','中')
        source=source_pages(profile,[3])
        recipe,(page,)=prepare(profile,source,version='iroha-image-21')
        slot,=[s for s in page['lineage']['slots'] if s['headword']=='飛泉']
        self.assertEqual(slot['deferred']['previous'],'飛泉 同〓懸河〓下〓又作〓')
        self.assertEqual(slot['reading'],[])
        self.assertEqual(slot['annotations'],'同')
        self.assertFalse(slot['hold'])
        window,=[w for w in column_windows(page,6000) if w['text']=='飛泉 同']
        spec=window_profile(dict(profile=recipe),window)
        self.assertEqual(spec['schema_fields'],['headword','annotations'])
        self.assertEqual([e['page'] for e in spec['examples']],[31])
        self.assertNotIn('飛泉',str(spec['examples']))
        with self.assertRaises(ValueError):
            defer_unreadable_field(['飛泉',[],'同',[],'左の割注難読'],'飛泉 同','side_note')

    def test_partial_columns_are_omitted_without_filling_in_missing_text(self):
        from kokusho_etl.langextract.corpus import load_profile,source_pages
        from kokusho_etl.langextract.image_page import prepare,check_slot,defer_unreadable_field
        profile=load_profile('iroha','中')
        source=source_pages(profile,[3])
        _,(prior,)=prepare(profile,source,version='iroha-image-18')
        _,(current,)=prepare(profile,source,version='iroha-image-19')
        revised=[]
        for a,b in zip(prior['lineage']['slots'],current['lineage']['slots'],strict=True):
            old=prior['raw_text'][a['start']:a['end']]
            new=current['raw_text'][b['start']:b['end']]
            self.assertEqual(a['xyxy'],b['xyxy'])
            self.assertEqual(a['ocr_boxes'],b['ocr_boxes'])
            if 'deferred' not in b:
                self.assertEqual(old,new)
                continue
            self.assertTrue(a['hold'])
            self.assertFalse(b['hold'])
            self.assertEqual(b['deferred']['previous'],old)
            revised.append(new)
            fields={k:[dict(text=v) for v in vs] for k,vs in
                    [('headword',[b['headword']]),('reading',b['reading']),('definition',b.get('definition',[]))]}
            fields[b['deferred']['field']]=[dict(text='〓')]
            with self.assertRaisesRegex(ValueError,'image_field_mismatch'):
                check_slot(dict(start=b['start'],end=b['end'],fields=fields),current)
        self.assertEqual(revised,['澗 カン','阡 行南北曰一'])
        with self.assertRaises(ValueError):
            defer_unreadable_field(['澗',['カン'],'同又作〓〓',[],'異体注難読'],'澗 カン 同又作〓〓','reading')

    def test_revised_kana_reanchors_following_spans_without_modifying_previous_release(self):
        from kokusho_etl.langextract.corpus import load_profile,source_pages
        from kokusho_etl.langextract.image_page import prepare
        profile=load_profile('iroha','中')
        source=source_pages(profile,[3])
        _,(prior,)=prepare(profile,source,version='iroha-image-9')
        recipe,(current,)=prepare(profile,source,version='iroha-image-10')
        self.assertIn('畎 〓 タミソ 田中溝也',prior['raw_text'])
        self.assertEqual(prior['raw_text'].replace('畎 〓','畎 ケン'),current['raw_text'])
        self.assertNotIn('田中溝也',json.dumps(recipe,ensure_ascii=False))
        self.assertNotEqual(prior['id'],current['id'])
        self.assertEqual(prior['lineage']['ocr'],current['lineage']['ocr'])
        for a,b in zip(prior['lineage']['slots'],current['lineage']['slots'],strict=True):
            self.assertEqual(a['ocr_boxes'],b['ocr_boxes'])
            self.assertEqual(a['xyxy'],b['xyxy'])
            quote=current['raw_text'][b['start']:b['end']]
            if a['headword']=='畎':
                self.assertTrue(a['hold'])
                self.assertFalse(b['hold'])
                self.assertEqual(b['reading'],['ケン','タミソ'])
                self.assertEqual(b['definition'],['田中溝也'])
            else:
                self.assertEqual(prior['raw_text'][a['start']:a['end']],quote)
