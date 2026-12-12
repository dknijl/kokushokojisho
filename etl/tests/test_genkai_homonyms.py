"""Adjacent homographs in Genkai 108 and 110 must remain separate."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from kokusho_etl.langextract.genkai_homonyms import ordered_pairs, complete_pairs
from kokusho_etl.langextract.genkai_reconciliation import review_spec


class OrderedPairs(unittest.TestCase):
    def setUp(self):
        spec=review_spec(108)
        self.pair=spec['ordered_pairs']['GENKAI:002833']
        self.keys=[part['index_id'] for part in self.pair['parts']]
        self.entries={k:dict(key=k,page=108,row={'底本所在':'0077a'}) for k in self.keys}
        section=json.loads(Path('config/extraction/genkai-108-section.json').read_bytes())
        rows={s['index_id']:s for group in section['groups'] for s in group}
        self.records=[]
        self.slots=[]
        text=''
        for i,part in enumerate(self.pair['parts']):
            if i:
                text+='\n\n'
            key=part['index_id']
            row=rows[key]
            a=len(text)
            text+=row['quote']
            boxes=part['boxes']
            ranges=[dict(box=b) for b in boxes]
            definitions=row['fields']['definition']
            self.slots.append(dict(index_id=key,start=a,end=len(text),category=row['location'],
                                   hold=row['hold'],xyxy=row['xyxy'],ocr_boxes=boxes,
                                   ocr_ranges=ranges,definition=definitions))
            span=dict(page=108,source_id='992954',char_start=a,char_end=len(text),
                      evidence_kind='image_transcription_unreviewed',ocr_ranges=ranges)
            self.records.append(dict(source_entry_key=i,source_segments=[span],raw_text=row['quote'],
                                     fields=dict(definition=[dict(text=t) for t in definitions])))
        self.pages={108:dict(raw_text=text,lineage=dict(image_sha256=spec['image_sha256'],slots=self.slots))}

    def bind(self):
        candidates={r['source_entry_key']:self.keys for r in self.records}
        pairs=ordered_pairs(self.records,candidates,self.pages,self.entries)
        if not pairs:
            self.assertTrue(all(v==self.keys for v in candidates.values()))
        return pairs,candidates

    def test_bind_by_image_order_not_inference_order(self):
        self.records.reverse()
        pairs,candidates=self.bind()
        self.assertEqual(set(pairs),set(self.keys))
        self.assertEqual(candidates,{i:[k] for i,k in enumerate(self.keys)})

    def test_refuse_partial_moved_or_changed(self):
        page=self.pages[108]
        original_text=page['raw_text']
        page['raw_text']=original_text.replace('\n\n','別項')
        self.assertFalse(self.bind()[0])
        page['raw_text']=original_text
        original=deepcopy(self.records)
        self.records.pop()
        self.assertFalse(self.bind()[0])
        self.records=deepcopy(original)
        self.records[0]['fields']['definition']=self.records[1]['fields']['definition']
        self.assertFalse(self.bind()[0])
        self.records=original
        self.slots[1]['hold']='要再確認'
        self.assertFalse(self.bind()[0])
        self.slots[1]['hold']=''
        self.slots[1]['xyxy']=self.slots[0]['xyxy']
        self.assertFalse(self.bind()[0])

    def test_publish_together_or_neither(self):
        pairs,_=self.bind()
        items=[dict(record=k,detail=dict(headword_index=dict(entry_id=k))) for k in self.keys]
        errors=[]
        def hold(k,reason):
            errors.append((k,reason))
        self.assertEqual(complete_pairs(items,pairs,hold),items)
        self.assertEqual(complete_pairs(items[:1],pairs,hold),[])
        self.assertEqual(errors,[(self.keys[0],'incomplete_ordered_pair')])

    def test_single_legacy_entry_must_land_on_the_reviewed_column(self):
        pairs,_=self.bind()
        for audit in pairs.values():
            audit['single_donor']=dict(index_id=self.keys[0],previous_id='old')
        items=[dict(record=k,detail=dict(headword_index=dict(entry_id=k))) for k in self.keys]
        items[0]['redirect']=dict(previous_id='old')
        self.assertEqual(complete_pairs(items,pairs,self.fail),items)
        items[1]['redirect']=items[0].pop('redirect')
        self.assertEqual(complete_pairs(items,pairs,lambda *_:None),[])
        items[1].pop('redirect')
        self.assertEqual(complete_pairs(items,pairs,lambda *_:None),[])

    def test_two_pinned_donors_or_neither(self):
        pairs,_=self.bind()
        items=[dict(record=k,detail=dict(headword_index=dict(entry_id=k)),
                    redirect=dict(previous_id=k,audit_sha256='both')) for k in self.keys]
        self.assertEqual(complete_pairs(items,pairs,self.fail),items)
        for replacement in (None,items[0]['redirect'],dict(previous_id='other',audit_sha256='other')):
            trial=deepcopy(items)
            if replacement:
                trial[1]['redirect']=replacement
            else:
                trial[1].pop('redirect')
            errors=[]
            self.assertEqual(complete_pairs(trial,pairs,lambda k,r:errors.append(k)),[])
            self.assertEqual(errors,self.keys)

    def test_two_same_spelling_ocr_donors_require_reciprocal_pins(self):
        pairs,_=self.bind()
        items=[dict(record=k,detail=dict(headword_index=dict(entry_id=k)),
                    redirect=dict(previous_id=k,audit_sha256='same',
                                  disjoint_homonyms=[self.keys[1-i]]))
               for i,k in enumerate(self.keys)]
        self.assertEqual(complete_pairs(items,pairs,self.fail),items)
        for wrong in ([], [self.keys[1]], ['unrelated'], self.keys):
            items[1]['redirect']['disjoint_homonyms']=wrong
            self.assertEqual(complete_pairs(items,pairs,lambda *_:None),[])
        items[1]['redirect'].pop('disjoint_homonyms')
        self.assertEqual(complete_pairs(items,pairs,lambda *_:None),[])

    def test_ibiru_narrow_annotations_do_not_swap_columns(self):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        spec=review_spec(110)['ordered_pairs']['GENKAI:003018']
        section=json.loads(Path('config/extraction/genkai-110-section.json').read_bytes())
        rows={s['index_id']:s for group in section['groups'] for s in group}
        pair=[dict(xyxy=rows[p['index_id']]['xyxy'],ocr_boxes=p['boxes']) for p in spec['parts']]
        self.assertLess(pair[0]['xyxy'][0],pair[1]['xyxy'][2])
        regions=[None]*436+[[0,1,*box] for box in (
            (1460,2606,1492,2679),(1420,2826,1484,2925),(1407,2092,1472,2404),
            (1427,2407,1467,2503),(1427,2497,1467,2604),(1423,2614,1471,2817),
            (1399,2624,1428,2676),(1344,2094,1409,2404),(1362,2417,1406,2615),
            (1355,2623,1415,2786),(1357,2792,1418,2851))]
        ref=dict(ocr_regions=regions)
        self.assertTrue(separate_columns(pair,spec,ref))
        self.assertFalse(separate_columns(pair,{},ref))
        self.assertFalse(separate_columns(pair,{**spec,'ruby_boxes':[442,436]},ref))
        regions[443]=regions[438]
        self.assertFalse(separate_columns(pair,spec,ref))

    def test_irafu_requires_the_same_narrow_reading_beside_the_second_entry(self):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        spec = review_spec(114)['ordered_pairs']['GENKAI:003337']
        section = json.loads(Path('config/extraction/genkai-114-section.json').read_bytes())
        rows = {s['index_id']: s for group in section['groups'] for s in group}
        pair = [dict(xyxy=rows[p['index_id']]['xyxy'], ocr_boxes=p['boxes']) for p in spec['parts']]
        regions = [None]*410
        for b, rect in [(338,[1295,2553,1325,2604]), (343,[1248,2051,1293,2341]),
                        (345,[1261,2354,1303,2543]), (346,[1253,2550,1306,2700]),
                        (330,[1374,2054,1419,2344]), (333,[1388,2354,1428,2445]),
                        (334,[1383,2444,1436,2827]), (337,[1311,2096,1357,2225])]:
            regions[b] = [0,1,*rect]
        regions[408], regions[409] = regions[333], regions[334]
        ref = dict(ocr_regions=regions, ocr='1')
        self.assertTrue(separate_columns(pair, spec, ref))
        self.assertFalse(separate_columns(pair, spec, dict(ref, ocr='〓')))
        self.assertFalse(separate_columns(pair, {}, ref))
        self.assertFalse(separate_columns(pair[::-1], spec, ref))
        regions[337] = regions[343]
        self.assertFalse(separate_columns(pair, spec, ref))
