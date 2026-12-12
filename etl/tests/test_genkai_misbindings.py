"""Fail closed when the spread 113 corrections lack any supporting evidence."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.image_page import prepare_section
from kokusho_etl.langextract.genkai_reconciliation import review_spec
from kokusho_etl.langextract.genkai_misbindings import check_group, parts
from kokusho_etl.storage import digest, canonical

ARCHIVE = Path('data/processed/genkai-992954/113-before.json')


@unittest.skipUnless(ARCHIVE.exists(), 'requires the frozen Genkai 113 OCR snapshot')
class CheckMisbindings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        profile = load_profile('genkai')
        _, (cls.page,) = prepare_section(profile, source_pages(profile, [113]))
        cls.spec = review_spec(113)
        cls.previous = {o['id']: o for o in json.loads(ARCHIVE.read_bytes())}
        cls.records = {}
        for slot in cls.page['lineage']['slots']:
            if slot['hold']:
                continue
            a, b = slot['start'], slot['end']
            span = dict(source_id='992954', page=113, char_start=a, char_end=b,
                        evidence_kind='image_transcription_unreviewed', ocr_ranges=slot['ocr_ranges'])
            cls.records[slot['index_id']] = dict(
                raw_text=cls.page['raw_text'][a:b], source_segments=[span],
                fields={k: [dict(text=t) for t in v] for k, v in slot['expected_fields'].items()})

    def test_every_record_and_exact_box_required(self):
        for group in self.spec['misbindings']:
            def check(records):
                return check_group(self.page, self.spec, group, self.previous, records)
            self.assertTrue(check(self.records))
            for part in parts(group):
                key = part['index_id']
                records = deepcopy(self.records)
                record = records.pop(key)
                self.assertFalse(check(records))
                records[key] = dict(record, raw_text=record['raw_text'][:-1])
                self.assertFalse(check(records))
                records[key] = record
                record['source_segments'][0]['ocr_ranges'].pop()
                self.assertFalse(check(records))

    def test_protected_senses_and_unchecked_ruby(self):
        for group in deepcopy(self.spec['misbindings']):
            old = deepcopy(self.previous)
            source = old[group['previous_id']]
            source['senses'][0]['review_status'] = 'reviewed'
            group['previous_sha256'] = digest(canonical(source))
            self.assertFalse(check_group(self.page, self.spec, group, old, self.records))
        group = deepcopy(self.spec['misbindings'][0])
        group['neighbor']['moved']['xyxy'][0] += 1
        self.assertFalse(check_group(self.page, self.spec, group, self.previous, self.records))

    def test_all_or_none_and_stable_id(self):
        from kokusho_etl.langextract.genkai_misbindings import plan_repairs
        group = self.spec['misbindings'][0]
        pins = parts(group)
        records = [self.records[p['index_id']] for p in pins]
        ids = [group['previous_id'], 'actual', 'neighbor']
        existing = [self.previous[ids[0]], self.previous[group['neighbor']['previous_id']],
                    dict(id='actual', senses=[]), dict(id='neighbor', senses=[])]
        before = deepcopy(existing)
        def plan(rows, current, snapshot, catalog):
            selected = {d['id']: d for d in current}
            self.assertFalse(selected[ids[0]]['senses'])
            self.assertNotIn(group['neighbor']['previous_id'], selected)
            return [dict(record=r, added_senses=True, detail=dict(id=i,
                         original_text=selected[i].get('original_text'), machine_extraction={},
                         headword_index={'entry_id': p['index_id']}))
                    for r, p, i in zip(rows, pins, ids, strict=True)], []
        items, errors = plan_repairs(plan, records, existing, dict(pages=[self.page]), {})
        self.assertFalse(errors)
        self.assertEqual(items[2]['redirect']['previous_id'], group['neighbor']['previous_id'])
        edited = items[0]['detail']
        self.assertEqual(edited['id'], ids[0])
        self.assertEqual(edited['original_text'], records[0]['raw_text'])
        self.assertEqual(edited['machine_extraction']['previous_ocr_senses'], existing[0]['senses'])
        self.assertEqual(edited['machine_extraction']['previous_ocr_text'], existing[0]['original_text'])
        self.assertEqual(existing, before)
        def conflict(rows, current, snapshot, catalog):
            return items[:1], []
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            plan_repairs(conflict, records, existing, dict(pages=[self.page]), {})


@unittest.skipUnless(ARCHIVE.with_name('116-before.json').exists(), 'requires the frozen Genkai 116 snapshot')
class AdjacentHeldGloss(unittest.TestCase):
    def test_held_source_must_cover_every_old_citation(self):
        profile=load_profile('genkai')
        _,(page,)=prepare_section(profile,source_pages(profile,[116]))
        spec=review_spec(116)
        group,=spec['misbindings']
        old={o['id']:o for o in json.loads(ARCHIVE.with_name('116-before.json').read_bytes())}
        key=group['assigned']['index_id']
        source=group['actual']['index_id']
        slots={s['index_id']:s for s in page['lineage']['slots']}
        self.assertEqual(len(slots[source]['definition']),12)
        self.assertEqual(slots[source]['definition'][-1],'醬油ノ異名。ムラサキ。')
        target=slots[key]
        a,b=target['start'],target['end']
        span=dict(source_id='992954',page=116,char_start=a,char_end=b,
                  evidence_kind='image_transcription_unreviewed',ocr_ranges=target['ocr_ranges'])
        records={key:dict(raw_text=page['raw_text'][a:b],source_segments=[span],
                          fields={k:[dict(text=t) for t in v] for k,v in target['expected_fields'].items()})}
        self.assertEqual(parts(group),[group['assigned']])
        self.assertTrue(check_group(page,spec,group,old,records))
        self.assertFalse(check_group(page,spec,group,old,{**records,source:records[key]}))
        self.assertFalse(check_group(page,spec,dict(group,held_source=''),old,records))
        self.assertFalse(check_group(page,spec,dict(group,additional_boxes=[]),old,records))
        wrong=deepcopy(group)
        wrong['actual']['boxes'][0]=target['ocr_boxes'][0]
        self.assertFalse(check_group(page,spec,wrong,old,records))
        slots[source]['hold']=''
        self.assertFalse(check_group(page,spec,group,old,records))
