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


class ReassignedPairs(unittest.TestCase):
    @unittest.skipUnless(ARCHIVE.with_name('515-before.json').is_file(), 'needs Genkai 515')
    def test_hyakumi_ruby_and_hiyamugi_reference_are_separate_from_neighbors(self):
        from kokusho_etl.langextract.importer import prepare_import

        report = json.loads(Path('docs/evidence/genkai-515-section.json').read_bytes())
        snapshot = prepare_import(report['run_id'])
        page, = snapshot['pages']
        previous = {o['id']: o for o in json.loads(ARCHIVE.with_name('515-before.json').read_bytes())}
        by_start = {s['start']: s['index_id'] for s in page['lineage']['slots']}
        records = {by_start[r['source_segments'][0]['char_start']]: r for r in snapshot['records']}
        spec = review_spec(515)
        pairs = {g['assigned']['headword']: g for g in spec['misbindings']}
        self.assertEqual(pairs['冷麥']['actual']['headword'], '香椿')
        self.assertEqual(records['GENKAI:031549']['fields']['definition'][0]['text'], 'きりむぎノ條ヲ見ヨ。')
        self.assertNotIn(76, pairs['百萬遍']['assigned']['boxes'])
        self.assertIn(76, pairs['百萬遍']['actual']['boxes'])
        for group in pairs.values():
            self.assertTrue(check_group(page, spec, group, previous, records))
            missing = records.copy()
            del missing[group['actual']['index_id']]
            self.assertFalse(check_group(page, spec, group, previous, missing))
        changed = deepcopy(pairs['百萬遍'])
        changed['additional_boxes'].pop()
        self.assertFalse(check_group(page, spec, changed, previous, records))

    def verify_pair(self, number):
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [number]))
        spec = review_spec(number)
        group, = spec['misbindings']
        old = {o['id']:o for o in json.loads(ARCHIVE.with_name(f'{number}-before.json').read_bytes())}
        slots = {s['index_id']:s for s in page['lineage']['slots']}
        records = {}
        for pin in parts(group):
            key = pin['index_id']
            s = slots[key]
            a, b = s['start'], s['end']
            span = dict(source_id='992954', page=number, char_start=a, char_end=b,
                        evidence_kind='image_transcription_unreviewed', ocr_ranges=s['ocr_ranges'])
            records[key] = dict(record_sha256=pin['record_sha256'], raw_text=page['raw_text'][a:b],
                                fields={k:[dict(text=t) for t in v] for k,v in s['expected_fields'].items()},
                                source_segments=[span])
        self.assertTrue(check_group(page, spec, group, old, records))

        if number in (396, 440):
            for i in range(len(group['margin'])):
                changed = deepcopy(group)
                changed['margin'].pop(i)
                self.assertFalse(check_group(page, spec, changed, old, records))
            for field in ('margin', 'actual', 'assigned'):
                changed = deepcopy(group)
                if field == 'margin':
                    changed[field][0]['xyxy'][0] += 1
                else:
                    changed[field]['record_sha256'] = '0' * 64
                self.assertFalse(check_group(page, spec, changed, old, records))
            changed = deepcopy(group)
            del changed['margin']
            self.assertFalse(check_group(page, spec, changed, old, records))
            return

        changed = deepcopy(group)
        changed['whole_donor']['previous_sha256'] = '0' * 64
        self.assertFalse(check_group(page, spec, changed, old, records))
        if number == 394:
            changed = deepcopy(group)
            changed['whole_donor']['additional_boxes'][1]['xyxy'][0] += 1
            self.assertFalse(check_group(page, spec, changed, old, records))
            changed['whole_donor']['additional_boxes'].pop()
            self.assertFalse(check_group(page, spec, changed, old, records))
        old[group['whole_donor']['previous_id']]['senses'][0]['citations'].pop()
        self.assertFalse(check_group(page, spec, group, old, records))

    @unittest.skipUnless(ARCHIVE.with_name('440-before.json').exists(), 'needs Genkai 440 OCR')
    def test_tonbi_requires_both_margins_and_the_full_cloak_citation(self):
        self.verify_pair(440)

    @unittest.skipUnless(ARCHIVE.with_name('396-before.json').exists(), 'needs Genkai 396 OCR')
    def test_jin_requires_both_sources_and_the_excluded_running_head(self):
        self.verify_pair(396)

    @unittest.skipUnless(ARCHIVE.with_name('394-before.json').exists(), 'needs Genkai 394 OCR')
    def test_chiso_preserves_both_reading_boxes(self):
        self.verify_pair(394)

    @unittest.skipUnless(ARCHIVE.with_name('366-before.json').exists(), 'needs Genkai 366 OCR')
    def test_both_da_entries_require_their_own_sources(self):
        self.verify_pair(366)


@unittest.skipUnless(ARCHIVE.with_name('366-before.json').exists(), 'needs Genkai 366 OCR')
class OverlappingColumns(unittest.TestCase):
    def test_adjacent_dai_columns_require_both_edges_in_order(self):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [366]))
        lineage = page['lineage']
        audit = review_spec(366)['ordered_pairs']['GENKAI:021518']
        slots = {s['index_id']:s for s in lineage['slots']}
        pair = [slots[p['index_id']] for p in audit['parts']]
        self.assertTrue(separate_columns(pair, audit, lineage))
        self.assertFalse(separate_columns(pair[::-1], audit, lineage))
        audit = deepcopy(audit)
        audit['touching_edges'][0]['xyxy'][0] += 1
        self.assertFalse(separate_columns(pair, audit, lineage))

    def test_joined_ta_retains_overlapping_ocr_fragments(self):
        from kokusho_etl.langextract.genkai_continuation import verify_legacy
        from kokusho_etl.langextract.importer import prepare_import
        evidence = json.loads(Path('docs/evidence/genkai-365-366-joined.json').read_bytes())
        run = evidence['run_id']
        if not (Path('data/processed/langextract') / run / 'plan.json').exists():
            self.skipTest('requires the two-page extraction')
        pages = prepare_import(run)['pages']
        review = evidence['audit']
        old, = [o for o in json.loads(ARCHIVE.with_name('365-before.json').read_bytes())
                if o['id'] == review['previous_id']]
        verify_legacy(old, pages, review)
        review['tail_fragments'][0]['xyxy'][0] += 1
        with self.assertRaises(ValueError):
            verify_legacy(old, pages, review)


@unittest.skipUnless(ARCHIVE.with_name('280-before.json').exists(), 'needs Genkai 280 OCR')
class DisplacedTail(unittest.TestCase):
    def test_both_adjectives_and_wrapped_final_character_required(self):
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [280]))
        spec = review_spec(280)
        group, = spec['misbindings']
        old = {o['id']:o for o in json.loads(ARCHIVE.with_name('280-before.json').read_bytes())}
        slots = {s['index_id']:s for s in page['lineage']['slots']}
        records = {}
        for pin in parts(group):
            key = pin['index_id']
            s = slots[key]
            a, b = s['start'], s['end']
            span = dict(source_id='992954', page=280, char_start=a, char_end=b,
                        evidence_kind='image_transcription_unreviewed', ocr_ranges=s['ocr_ranges'])
            records[key] = dict(record_sha256=pin['record_sha256'], raw_text=page['raw_text'][a:b],
                                fields={k:[dict(text=t) for t in v] for k,v in s['expected_fields'].items()},
                                source_segments=[span])
        self.assertTrue(check_group(page, spec, group, old, records))
        for key in records:
            self.assertFalse(check_group(page, spec, group, old, {**records, key:None}))
        for field in ('quote','xyxy','box'):
            changed = deepcopy(group)
            changed['displaced_tail']['moved'][field] = None
            self.assertFalse(check_group(page, spec, changed, old, records))
        changed = deepcopy(group)
        changed['displaced_tail']['donor']['additional_boxes'].clear()
        self.assertFalse(check_group(page, spec, changed, old, records))
        old[group['previous_id']]['senses'][0]['citations'].pop()
        self.assertFalse(check_group(page, spec, group, old, records))


@unittest.skipUnless(ARCHIVE.with_name('232-before.json').exists(), 'needs Genkai 232 OCR')
class MisfiledPair(unittest.TestCase):
    def test_fabric_today_smoke_require_three_separate_predictions(self):
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [232]))
        spec = review_spec(232)
        group, = spec['misbindings']
        old = {o['id']:o for o in json.loads(ARCHIVE.with_name('232-before.json').read_bytes())}
        slots = {s['index_id']:s for s in page['lineage']['slots']}
        records = {}
        for pin in parts(group):
            key = pin['index_id']
            s = slots[key]
            a, b = s['start'], s['end']
            span = dict(source_id='992954', page=232, char_start=a, char_end=b,
                        evidence_kind='image_transcription_unreviewed', ocr_ranges=s['ocr_ranges'])
            records[key] = dict(record_sha256=pin['record_sha256'], raw_text=page['raw_text'][a:b],
                                fields={k:[dict(text=t) for t in v] for k,v in s['expected_fields'].items()},
                                source_segments=[span])
        self.assertTrue(check_group(page, spec, group, old, records))
        for key in records:
            self.assertFalse(check_group(page, spec, group, old, {**records, key:None}))
        for change in (dict(additional_boxes=[]), dict(following=[]), dict(indexed_split=False)):
            self.assertFalse(check_group(page, spec, dict(group, **change), old, records))
        old[group['previous_id']]['senses'][0]['citations'].pop()
        self.assertFalse(check_group(page, spec, group, old, records))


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
    @unittest.skipUnless(ARCHIVE.with_name('497-before.json').exists(), 'requires Genkai 497 evidence')
    def test_following_homophone_stays_held(self):
        spec = review_spec(497)
        group, = spec['misbindings']
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [497]))
        assigned, = parts(group)
        key = assigned['index_id']
        old = {o['id']: o for o in json.loads(ARCHIVE.with_name('497-before.json').read_bytes())}
        slot = next(s for s in page['lineage']['slots'] if s['index_id'] == key)
        a, b = slot['start'], slot['end']
        span = dict(source_id='992954', page=497, char_start=a, char_end=b,
                    evidence_kind='image_transcription_unreviewed', ocr_ranges=slot['ocr_ranges'])
        record = dict(raw_text=page['raw_text'][a:b], source_segments=[span],
                      record_sha256=assigned['record_sha256'],
                      fields={k: [dict(text=t) for t in v] for k, v in slot['expected_fields'].items()})
        self.assertEqual(record['raw_text'], 'はや(名)魚ノ名、はえニ同ジ。（東京）')
        self.assertTrue(check_group(page, spec, group, old, {key: record}))
        for change in (dict(held_after=False), dict(held_after=1), dict(additional_boxes=[]),
                       dict(held_source=''), dict(actual=dict(group['actual'], boxes=assigned['boxes']))):
            with self.subTest(change=change):
                self.assertFalse(check_group(page, spec, dict(group, **change), old, {key: record}))
        self.assertFalse(check_group(page, spec, group, old, {key: dict(record, record_sha256='')}))
        self.assertFalse(check_group(page, spec, group, old, {key: record, group['actual']['index_id']: record}))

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
