"""Adjacent homographs in Genkai 108 and 110 must remain separate."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from kokusho_etl.langextract.genkai_homonyms import ordered_pairs, complete_pairs
from kokusho_etl.langextract.genkai_reconciliation import review_spec


class SeparatedParticles(unittest.TestCase):
    @unittest.skipUnless(Path('data/processed/genkai-992954/523.jpg').exists(), 'needs Genkai 523')
    def test_fushi_keeps_uncertain_neighbour_separate(self):
        from kokusho_etl.langextract.corpus import load_profile
        from kokusho_etl.langextract.genkai_binding import distinct_printed_heading, load_catalog
        from kokusho_etl.langextract.importer import prepare_import

        ledger = json.loads(Path('docs/evidence/genkai-523-section.json').read_bytes())
        snap = prepare_import(ledger['run_id'])
        page, = snap['pages']
        keys = ['GENKAI:032063', 'GENKAI:032064']
        entries = {e['key']: e for e in load_catalog(load_profile('genkai'))['entries'] if e['key'] in keys}
        record, = [r for r in snap['records'] if r['raw_text'].startswith('ふし(名)【節】')]
        self.assertEqual(distinct_printed_heading(record, keys, entries, page), keys[0])
        self.assertEqual(len(record['fields']['definition']), 5)
        for key in keys:
            changed = deepcopy(entries)
            changed[key]['row']['漢ノ通用字'] = changed[key]['row']['漢ノ通用字'].replace('(3)', '(2)')
            self.assertIsNone(distinct_printed_heading(record, keys, changed, page))
        for field, value in [('hold', ''), ('ocr_boxes', [43]), ('definition', ['曲節'])]:
            changed = deepcopy(page)
            adjacent, = [s for s in changed['lineage']['slots'] if s['index_id'] == keys[1]]
            adjacent[field] = value
            self.assertIsNone(distinct_printed_heading(record, keys, entries, changed))
        swapped = deepcopy(record)
        swapped['fields']['definition'].reverse()
        self.assertIsNone(distinct_printed_heading(swapped, keys, entries, page))

    @unittest.skipUnless(Path('data/processed/genkai-992954/498.jpg').exists(), 'needs Genkai 498')
    def test_harafu_requires_both_original_columns(self):
        from kokusho_etl.langextract.corpus import load_profile
        from kokusho_etl.langextract.genkai_binding import load_catalog
        from kokusho_etl.langextract.importer import prepare_import

        ledger = json.loads(Path('docs/evidence/genkai-498-section.json').read_bytes())
        snap = prepare_import(ledger['run_id'])
        page, = snap['pages']
        entries = {e['key']: e for e in load_catalog(load_profile('genkai'))['entries'] if e['page'] == 498}
        keys = ['GENKAI:030464', 'GENKAI:030465']
        records = sorted((r for r in snap['records'] if r['raw_text'].startswith('はら-ふ(他動・規・二)【祓】')),
                         key=lambda r: r['source_segments'][0]['char_start'])
        first, second = records
        self.assertIn('拂ヒ去ル', first['raw_text'])
        self.assertIn('ハラフル事ヲ', second['raw_text'])
        candidates = {r['source_entry_key']: keys[:] for r in records}
        matches = deepcopy(candidates)
        pairs = ordered_pairs(records[::-1], matches, {498: page}, entries)
        self.assertEqual(list(pairs), keys)
        self.assertEqual([matches[r['source_entry_key']] for r in records], [[keys[0]], [keys[1]]])
        self.assertFalse(ordered_pairs([first], deepcopy(candidates), {498: page}, entries))
        changed = deepcopy(records)
        changed[1]['source_segments'][0]['ocr_ranges'] = first['source_segments'][0]['ocr_ranges']
        self.assertFalse(ordered_pairs(changed, deepcopy(candidates), {498: page}, entries))
        evidence = json.loads(Path('docs/evidence/genkai-498-readings.json').read_bytes())
        hits = {c['query']: c['matched'] for c in evidence['checks']}
        self.assertTrue(set(keys) <= hits['はらふ'].keys())
        self.assertEqual(hits['はらふる'], {keys[1]: hits['はらふ'][keys[1]]})
        self.assertEqual(hits['はらひ'][keys[0]], hits['はらふ'][keys[0]])
        self.assertNotIn(keys[1], hits['はらひ'])

    @unittest.skipUnless(Path('data/processed/genkai-992954/490.jpg').exists(), 'needs Genkai 490')
    def test_hanakaze_continuation_cannot_be_assigned_to_the_horse(self):
        from kokusho_etl.langextract.corpus import load_profile
        from kokusho_etl.langextract.genkai_binding import load_catalog
        from kokusho_etl.langextract.genkai_homonyms import final_homographs
        from kokusho_etl.langextract.importer import prepare_import
        ledger = json.loads(Path('docs/evidence/genkai-489-490-joined.json').read_bytes())
        snap = prepare_import(ledger['run_id'])
        pages = {p['page']: p for p in snap['pages']}
        record, = snap['records']
        entries = {e['key']: e for e in load_catalog(load_profile('genkai'))['entries'] if e['page'] == 489}
        keys = ['GENKAI:029907', 'GENKAI:029908']
        self.assertIn('病ノ名', record['raw_text'])
        self.assertEqual(final_homographs(record, keys, entries, pages)[0], keys[1])
        self.assertIsNone(final_homographs(record, keys, entries, {489:pages[489]}))
        other = deepcopy(record)
        other['image_reference']['index_id'] = keys[0]
        self.assertIsNone(final_homographs(other, keys, entries, pages))
        pages[490]['raw_text'] = pages[490]['raw_text'][:-1]
        self.assertIsNone(final_homographs(record, keys, entries, pages))

    @unittest.skipUnless(Path('data/processed/genkai-992954/489.jpg').exists(), 'needs Genkai 489')
    def test_hanakaze_before_continuation_requires_both_columns(self):
        from kokusho_etl.langextract.corpus import load_profile
        from kokusho_etl.langextract.genkai_binding import load_catalog
        from kokusho_etl.langextract.genkai_homonyms import final_homographs
        from kokusho_etl.langextract.importer import prepare_import
        ledger = json.loads(Path('docs/evidence/genkai-489-section.json').read_bytes())
        snap = prepare_import(ledger['run_id'])
        page, = snap['pages']
        pair = page['lineage']['slots'][-2:]
        entries = {e['key']: e for e in load_catalog(load_profile('genkai'))['entries'] if e['page'] == 489}
        keys = ['GENKAI:029907', 'GENKAI:029908']
        record, = [r for r in snap['records'] if r['raw_text'].startswith('はな-かぜ(')]
        self.assertIn('馬ノ鼻息', record['raw_text'])
        self.assertIn('病ノ名', pair[1]['definition'][0])
        self.assertEqual(final_homographs(record, keys, entries, {489: page})[0], keys[0])
        self.assertIsNone(final_homographs(record, keys[::-1], entries, {489: page}))
        for field, change in [('hold', ''), ('ocr_boxes', pair[0]['ocr_boxes']), ('end', pair[1]['end'] - 1)]:
            changed = deepcopy(page)
            changed['lineage']['slots'][-1][field] = change
            self.assertIsNone(final_homographs(record, keys, entries, {489: changed}))
        wrong = deepcopy(record)
        wrong['source_segments'][0]['ocr_ranges'] = pair[1]['ocr_ranges']
        self.assertIsNone(final_homographs(wrong, keys, entries, {489: page}))

    @unittest.skipUnless(Path('data/processed/genkai-992954/456.jpg').exists(), 'needs Genkai 456')
    def test_ni_negative_ruby_is_below_the_past_example(self):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section

        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [456]))
        ref = page['lineage']
        audit = review_spec(456)['ordered_pairs']['GENKAI:027603']
        keys = [part['index_id'] for part in audit['parts']]
        pair = [s for s in ref['slots'] if s['index_id'] in keys]
        self.assertTrue(pair[0]['definition'][0].startswith('過去ノ'))
        self.assertTrue(pair[1]['definition'][0].startswith('不ノ變化'))
        self.assertTrue(separate_columns(pair, audit, ref))
        self.assertFalse(separate_columns(pair[::-1], audit, ref))
        for i in range(3):
            bad = deepcopy(audit)
            bad['below_example'][i]['xyxy'][0] += 1
            self.assertFalse(separate_columns(pair, bad, ref))
        bad = deepcopy(audit)
        bad['below_example'][2]['quote'] = 'リ'
        self.assertFalse(separate_columns(pair, bad, ref))

    @unittest.skipUnless(Path('data/processed/genkai-992954/445.jpg').exists(), 'needs Genkai 445')
    def test_na_interjections_require_the_boundaries_and_ruby_on_the_second_gloss(self):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section

        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [445]))
        ref = page['lineage']
        audit = review_spec(445)['ordered_pairs']['GENKAI:026871']
        pair = ref['slots'][5:7]
        self.assertTrue(separate_columns(pair, audit, ref))
        self.assertFalse(separate_columns(pair[::-1], audit, ref))
        self.assertFalse(separate_columns(pair, audit, dict(ref, image_sha256='other')))
        for i in range(3):
            changed = deepcopy(audit)
            changed['inline_ruby'][i]['xyxy'][0] += 1
            self.assertFalse(separate_columns(pair, changed, ref))

    @unittest.skipUnless(Path('data/processed/genkai-992954/407.jpg').is_file(), 'needs Genkai 407')
    def test_moon_example_and_calendar_month_have_only_one_shared_edge(self):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [407]))
        ref = page['lineage']
        audit = deepcopy(review_spec(407)['ordered_pairs']['GENKAI:024313'])
        pair = [s for s in ref['slots'] if s['headword'] == '月']
        self.assertTrue(pair[0]['definition'][-1].endswith('土星ノー」'))
        self.assertTrue(pair[1]['definition'][0].startswith('一年十二分ノ一'))
        self.assertTrue(separate_columns(pair, audit, ref))
        self.assertFalse(separate_columns(pair[::-1], audit, ref))
        ref['ocr_regions'] = list(map(list, ref['ocr_regions']))
        ref['ocr_regions'][221][4] = audit['touching_edges'][1]['xyxy'][2] = 1583
        self.assertFalse(separate_columns(pair, audit, ref))

    def test_sokohi_wraps_to_the_facing_page(self):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        spec = review_spec(360)
        audit = deepcopy(spec['ordered_pairs']['GENKAI:021109'])
        pins = audit['facing_page']
        slots = [dict(index_id=p['index_id'], ocr_boxes=p['boxes']) for p in audit['parts']]
        regions = [None] * 224
        ocr = ''
        for pin in pins:
            start = len(ocr)
            ocr += pin['quote']
            regions[pin['box']] = [start, len(ocr), *pin['xyxy']]
        ref = dict(ocr=ocr, ocr_regions=regions, image_sha256=spec['image_sha256'])
        self.assertTrue(separate_columns(slots, audit, ref))
        self.assertFalse(separate_columns(slots[::-1], audit, ref))
        self.assertFalse(separate_columns(slots, audit, dict(ref, image_sha256='other')))
        self.assertFalse(separate_columns(slots, audit, dict(ref, ocr=ocr[:-1])))
        pins[-1]['xyxy'][1] = 400
        self.assertFalse(separate_columns(slots, audit, ref))
        regions[223][3] = 400
        self.assertFalse(separate_columns(slots, audit, ref))

    def test_shiro_pair_and_ruby_transfer_are_atomic(self):
        from kokusho_etl.langextract.genkai_binding import finalize_image_groups
        spec = review_spec(331)
        pair = spec['ordered_pairs']['GENKAI:019017']
        keys = [p['index_id'] for p in pair['parts']]
        pairs = dict.fromkeys(keys, pair)
        move, = [m for m in spec['transfers'] if m['keys'][0] == keys[1]]
        items = []
        for key in keys + [move['keys'][1]]:
            audit = dict(spec['checks'][key], audit_sha256='same')
            if key in move['keys']:
                audit['transfer'] = move
            items.append(dict(record=key, redirect=audit,
                              detail=dict(headword_index=dict(entry_id=key))))
        items[2]['overlaps'] = [items[1]['redirect']['previous_id']]
        self.assertEqual(finalize_image_groups(items, pairs, self.fail), items)
        for i in range(3):
            remaining = items[:i] + items[i+1:]
            self.assertFalse(finalize_image_groups(remaining, pairs, lambda *_: None))
        items[2]['overlaps'] = [items[0]['redirect']['previous_id']]
        self.assertFalse(finalize_image_groups(items, pairs, lambda *_: None))

    @unittest.skipUnless(Path('data/processed/genkai-992954/330.jpg').is_file(), 'needs Genkai 330')
    def test_shiramu_needs_two_different_legacy_rows_and_all_regions(self):
        from unittest.mock import patch
        from kokusho_etl.langextract.genkai_binding import load_catalog
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [330]))
        entries = {e['key']: e for e in load_catalog(profile)['entries'] if e['page'] == 330}
        keys = ['GENKAI:018930', 'GENKAI:018931']
        records = []
        for slot in page['lineage']['slots']:
            if slot['index_id'] in keys:
                a, b = slot['start'], slot['end']
                records.append(dict(source_entry_key=slot['index_id'], raw_text=page['raw_text'][a:b],
                    fields=dict(definition=[dict(text=t) for t in slot['definition']]),
                    source_segments=[dict(page=330, source_id='992954', char_start=a, char_end=b,
                        evidence_kind='image_transcription_unreviewed', ocr_ranges=slot['ocr_ranges'])]))

        def match(spec):
            with patch('kokusho_etl.langextract.genkai_homonyms.review_spec', return_value=spec):
                return ordered_pairs(records, {k: keys[:] for k in keys}, {330: page}, entries)

        spec = deepcopy(review_spec(330))
        self.assertEqual(list(match(spec)), keys)
        bad = deepcopy(spec)
        bad['checks'][keys[1]] = bad['checks'][keys[0]]
        self.assertFalse(match(bad))
        spec['ordered_pairs'][keys[0]]['regions'].pop()
        self.assertFalse(match(spec))

    @unittest.skipUnless(Path('data/processed/genkai-992954/324.jpg').is_file(), 'needs Genkai 324')
    def test_shusse_requires_all_boxes_and_disjoint_text_axes(self):
        from kokusho_etl.langextract.genkai_homonyms import pinned_columns
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [324]))
        audit = deepcopy(review_spec(324)['ordered_pairs']['GENKAI:018408'])
        pair = [s for s in page['lineage']['slots'] if s['headword'] == '出世']
        self.assertTrue(pinned_columns(pair, audit, page))
        self.assertFalse(pinned_columns(pair[::-1], audit, page))
        pin = audit['regions'][2]
        pin['xyxy'][0] -= 30
        self.assertFalse(pinned_columns(pair, audit, page))
        ref = page['lineage']
        ref['ocr_regions'] = list(map(list, ref['ocr_regions']))
        ref['ocr_regions'][pin['box']][2] = pin['xyxy'][0]
        self.assertFalse(pinned_columns(pair, audit, page))

    @unittest.skipUnless(Path('data/processed/genkai-992954/315.jpg').is_file(), 'needs Genkai 315')
    def test_shrine_and_association_require_both_headers_and_separate_glosses(self):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [315]))
        ref = page['lineage']
        audit = deepcopy(review_spec(315)['ordered_pairs']['GENKAI:017670'])
        pair = [s for s in ref['slots'] if s['headword'] == '社']
        self.assertTrue(separate_columns(pair, audit, ref))
        self.assertFalse(separate_columns(pair[::-1], audit, ref))
        body = audit['adjacent_headers'][4]
        ref['ocr_regions'] = list(map(list, ref['ocr_regions']))
        body['xyxy'][2] += 1
        ref['ocr_regions'][body['box']][4] = body['xyxy'][2]
        self.assertFalse(separate_columns(pair, audit, ref))

    @unittest.skipUnless(Path('data/processed/genkai-992954/305.jpg').is_file(), 'needs Genkai 305')
    def test_shibai_ruby_must_be_below_the_first_example(self):
        self.check_ruby_below_tail(305, 'GENKAI:016952', '芝居')

    @unittest.skipUnless(Path('data/processed/genkai-992954/326.jpg').is_file(), 'needs Genkai 326')
    def test_okina_ruby_must_be_below_the_officer_gloss(self):
        self.check_ruby_below_tail(326, 'GENKAI:018581', '尉')

    def check_ruby_below_tail(self, number, key, head):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [number]))
        ref = page['lineage']
        audit = review_spec(number)['ordered_pairs'][key]
        pair = [s for s in ref['slots'] if s['headword'] == head]
        self.assertTrue(separate_columns(pair, audit, ref))
        self.assertFalse(separate_columns(pair[::-1], audit, ref))
        altered = deepcopy(audit)
        example, _, ruby = altered['below_example']
        ref['ocr_regions'] = list(map(list, ref['ocr_regions']))
        ref['ocr_regions'][ruby['box']][3] = ruby['xyxy'][1] = example['xyxy'][3] - 1
        self.assertFalse(separate_columns(pair, altered, ref))

    @unittest.skipUnless(Path('data/processed/genkai-992954/329.jpg').is_file(), 'needs Genkai 329')
    def test_shirasu_sandbar_tail_is_below_the_court_heading(self):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [329]))
        ref = page['lineage']
        audit = deepcopy(review_spec(329)['ordered_pairs']['GENKAI:018884'])
        pair = [s for s in ref['slots'] if s['headword'] == '白洲']
        self.assertTrue(separate_columns(pair, audit, ref))
        self.assertFalse(separate_columns(pair[::-1], audit, ref))
        ref['ocr_regions'] = list(map(list, ref['ocr_regions']))
        ref['ocr_regions'][294][5] = audit['touching_edges'][1]['xyxy'][3] = 912
        self.assertFalse(separate_columns(pair, audit, ref))

    def test_san_birth_and_products_touch_only_at_the_reviewed_example(self):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        audit=json.loads(Path('config/extraction/genkai-278-reconciliation.json').read_bytes())['ordered_pairs']['GENKAI:015272']
        a,b=audit['touching_edges']
        text=a['quote']+b['quote']
        cut=len(a['quote'])
        regions=[None]*194+[[0,cut,*a['xyxy']],[cut,len(text),*b['xyxy']]]
        pair=[dict(ocr_boxes=[k]) for k in (194,195)]
        ref=dict(ocr=text,ocr_regions=regions)
        self.assertTrue(separate_columns(pair,audit,ref))
        regions[195][3]+=1
        b['xyxy'][1]+=1
        self.assertFalse(separate_columns(pair,audit,ref))

    def test_both_sai_require_all_three_distinct_intervening_entries(self):
        from kokusho_etl.langextract.genkai_binding import load_catalog
        from kokusho_etl.langextract.corpus import load_profile
        from kokusho_etl.langextract.importer import prepare_import
        run=json.loads(Path('docs/evidence/genkai-260-section.json').read_bytes())['run_id']
        if not (Path('data/processed/langextract') / run / 'plan.json').is_file():
            self.skipTest('needs Genkai 260 extraction plan')
        snapshot=prepare_import(run)
        page,=snapshot['pages']
        entries={e['key']:e for e in load_catalog(load_profile('genkai'))['entries'] if e['page']==260}
        keys=list(entries)[19:24]
        self.assertEqual([entries[k]['headwords'][0] for k in keys],['才','妻','砦','財','才'])
        rows={r['source_segments'][0]['char_start']:r for r in snapshot['records']}
        records=[rows[s['start']] for s in page['lineage']['slots'] if s['index_id'] in keys]
        candidates={r['source_entry_key']:([k] if k in keys[1:-1] else keys[::4])
                    for k,r in zip(keys,records,strict=True)}
        def plan(data):
            return ordered_pairs(data,deepcopy(candidates),{260:page},entries)
        pairs=plan(records)
        self.assertEqual(list(pairs),keys[::4])
        items=[dict(record={},detail=dict(headword_index=dict(entry_id=k))) for k in keys]
        for n in (1,2,3):
            self.assertFalse(plan(records[:n]+records[n+1:]))
            remaining=items[:n]+items[n+1:]
            self.assertEqual(complete_pairs(remaining,pairs,lambda *_:None),remaining[1:-1])

    def test_two_ga_require_the_printed_no_column_between_them(self):
        from kokusho_etl.langextract.genkai_homonyms import verified_middle
        from kokusho_etl.langextract.recovery import window_profile
        section=json.loads(Path('config/extraction/genkai-153-section.json').read_bytes())
        keys=['GENKAI:006141','GENKAI:006142','GENKAI:006143']
        rows=[s for g in section['groups'] for s in g if s['index_id'] in keys]
        text='\n\n'.join(r['quote'] for r in rows)
        slots=[]
        for i,row in enumerate(rows):
            a=text.index(row['quote'])
            slots.append(dict(start=a,end=a+len(row['quote']),index_id=keys[i],
                              hold='',category=row['location'],ocr_boxes=[i],ocr_ranges=[i],
                              definition=row['fields']['definition']))
        page=dict(page=153,raw_text=text,lineage=dict(ocr_regions=[
            [0,1,x,0,x+21,10] for x in (40,20,0)]))
        audit=review_spec(153)['ordered_pairs'][keys[0]]
        pin=dict(audit['intervening'],boxes=[1])
        middle=slots[1]
        span=dict(page=153,source_id='992954',evidence_kind='image_transcription_unreviewed',
                  char_start=middle['start'],char_end=middle['end'],ocr_ranges=[1])
        record=dict(raw_text=rows[1]['quote'],source_entry_key=1,source_segments=[span],
                    fields=dict(definition=[dict(text=t) for t in middle['definition']]))
        spec=window_profile(dict(profile=section['profile']),dict(text=record['raw_text']))
        self.assertIn('annotations',spec['required_fields'])
        def check(records,approval=pin):
            return verified_middle(slots,approval,page,records,{1:[keys[1]]})
        self.assertTrue(check([record]))
        self.assertFalse(check([]))
        self.assertFalse(check([record,record]))
        self.assertFalse(check([record],dict(pin,quote_sha256='changed')))
        self.assertFalse(check([dict(record,raw_text='が')]))
        page['lineage']['ocr_regions'].reverse()
        self.assertFalse(check([record]))
        items=[dict(record={},detail=dict(headword_index=dict(entry_id=k))) for k in keys]
        pairs={keys[0]:audit,keys[2]:audit}
        self.assertEqual(complete_pairs(items,pairs,self.fail),items)
        self.assertEqual(complete_pairs(items[::2],pairs,lambda *_:None),[])


class PartitionBeforePair(unittest.TestCase):
    @unittest.skipUnless(Path('data/processed/genkai-992954/543.jpg').exists(), 'needs Genkai 543')
    def test_bon_pins_both_glosses_and_the_two_following_heads(self):
        from kokusho_etl.langextract.corpus import load_profile
        from kokusho_etl.langextract.genkai_binding import load_catalog
        from kokusho_etl.langextract.importer import prepare_import
        from unittest.mock import patch

        spec = review_spec(543)
        keys = [f'GENKAI:{n:06d}' for n in range(33460, 33464)]
        entries = {e['key']: e for e in load_catalog(load_profile('genkai'))['entries'] if e['page'] == 543}
        snap = prepare_import('7d2151bdc21666a86735c6c82a2b5e2ae128610ed773155d8765626afe01775a')
        records = [r for r in snap['records'] if r['raw_text'].startswith('ぼん(名)【盆】')]
        self.assertEqual(sorted(len(r['fields']['definition']) for r in records), [2, 3])

        def check(review):
            candidates = {r['source_entry_key']: keys[:2] for r in records}
            with patch('kokusho_etl.langextract.genkai_homonyms.review_spec', return_value=review):
                return ordered_pairs(records, candidates, {543:snap['pages'][0]}, entries)

        self.assertEqual(set(check(spec)), set(keys[:2]))
        changed = deepcopy(spec)
        changed['ordered_pairs'][keys[0]]['partition_tail'].reverse()
        self.assertFalse(check(changed))
        changed = deepcopy(spec)
        changed['ordered_pairs'][keys[0]]['regions'][3]['quote'] = ''
        self.assertFalse(check(changed))

    def test_nu_shared_row_requires_both_nouns_and_the_two_framed_entries(self):
        from kokusho_etl.langextract.genkai_binding import check_partition_pairs
        from kokusho_etl.langextract.genkai_reconciliation import finalize_partitions
        keys = [f'GENKAI:{n:06d}' for n in range(28073, 28077)]
        pair = review_spec(463)['ordered_pairs'][keys[0]]
        pairs = dict.fromkeys(keys[:2], pair)
        self.assertEqual(pair['partition_tail'], keys[2:])
        items = [dict(record=dict(source_entry_key=k),
                      detail=dict(headword_index=dict(entry_id=k), machine_extraction={},
                                  id=k, headword=h, reading='ぬ', part_of_speech=pos),
                      partition=dict(previous_id='1049167785918923133', parts=keys))
                 for k, h, pos in zip(keys, ['ぬ','ぬ','沼','寐'], ['名','名','名','自動・規・二'], strict=True)]

        def plan(trial):
            def hold(*args):
                pass
            checked = check_partition_pairs(deepcopy(trial), pairs, hold)
            return complete_pairs(finalize_partitions(checked, hold), pairs, hold)

        published = plan(items)
        self.assertEqual(len(published), 4)
        self.assertEqual(published[0].pop('redirect')['parts'], keys)
        self.assertEqual(plan(published), published)
        for trial in (items, published):
            for i in range(4):
                self.assertFalse(plan(trial[:i] + trial[i+1:]))
        for trial in (items, published):
            changed = deepcopy(trial)
            for row in changed:
                correction = row.get('partition') or row['detail']['machine_extraction']['image_correction']
                correction['parts'] = keys[:2] + keys[2:][::-1]
            self.assertFalse(plan(changed))
        published[-1]['detail']['machine_extraction'] = {}
        self.assertFalse(plan(published))

    def test_shi_shared_row_requires_both_ordered_columns(self):
        from kokusho_etl.langextract.genkai_binding import check_partition_pairs
        from kokusho_etl.langextract.genkai_reconciliation import finalize_partitions
        keys = ['GENKAI:015782', 'GENKAI:015783']
        pair = review_spec(288)['ordered_pairs'][keys[0]]
        pairs = dict.fromkeys(keys, pair)
        items = [dict(record=dict(source_entry_key=k),
                      detail=dict(headword_index=dict(entry_id=k), machine_extraction={},
                                  id=k, headword='し', reading='し', part_of_speech='名'),
                      partition=dict(previous_id='183719973793197999', parts=keys))
                 for k in keys]
        def plan(trial):
            def hold(*args):
                pass
            checked = check_partition_pairs(deepcopy(trial), pairs, hold)
            return complete_pairs(finalize_partitions(checked, hold), pairs, hold)
        published = plan(items)
        self.assertEqual(len(published), 2)
        self.assertEqual(published[0].pop('redirect')['parts'], keys)
        self.assertEqual(plan(published), published)
        self.assertFalse(plan(items[:1]))
        self.assertFalse(plan(items[1:]))
        for field, value in [('previous_id', 'other'), ('parts', keys[::-1])]:
            changed = deepcopy(items)
            for item in changed:
                item['partition'][field] = value
            self.assertFalse(plan(changed))
        published[1]['detail']['machine_extraction'].pop('image_correction')
        self.assertFalse(plan(published))

    def test_gusoku_requires_both_columns_and_the_preceding_gusoku(self):
        from kokusho_etl.langextract.genkai_binding import check_partition_pairs
        from kokusho_etl.langextract.genkai_reconciliation import finalize_partitions
        keys = ['GENKAI:010251', 'GENKAI:010252', 'GENKAI:010253']
        pair = review_spec(210)['ordered_pairs'][keys[1]]
        pairs = dict.fromkeys(keys[1:], pair)
        items = [dict(record=dict(source_entry_key=k),
                      detail=dict(headword_index=dict(entry_id=k), machine_extraction={},
                                  id=k, headword=h, reading='ぐそく', part_of_speech='名'),
                      partition=dict(previous_id='985229248001961234', parts=keys))
                 for k, h in zip(keys, ['愚息', '具足', '具足'], strict=True)]
        def plan(trial):
            def hold(*args):
                pass
            checked = check_partition_pairs(deepcopy(trial), pairs, hold)
            return complete_pairs(finalize_partitions(checked, hold), pairs, hold)
        result = plan(items)
        self.assertEqual(len(result), 3)
        self.assertEqual([i['detail']['id'] for i in result if 'redirect' in i], keys[:1])
        for missing in range(3):
            self.assertFalse(plan(items[:missing] + items[missing+1:]))
        items[2]['partition']['previous_id'] = 'other'
        self.assertFalse(plan(items))

    @unittest.skipUnless(Path('data/processed/genkai-992954/210.jpg').is_file(), 'needs Genkai 210')
    def test_gusoku_ruby_is_on_the_etymology_column(self):
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [210]))
        ref = page['lineage']
        audit = review_spec(210)['ordered_pairs']['GENKAI:010252']
        pair = [s for s in ref['slots'] if s['index_id'] in ('GENKAI:010252', 'GENKAI:010253')]
        self.assertTrue(separate_columns(pair, audit, ref))
        self.assertFalse(separate_columns(pair[::-1], audit, ref))
        audit['inline_ruby'][1]['quote'] = ''
        self.assertFalse(separate_columns(pair, audit, ref))

    def test_ohogiri_and_both_ohokuchi_are_atomic(self):
        from kokusho_etl.langextract.genkai_binding import check_partition_pairs
        from kokusho_etl.langextract.genkai_reconciliation import finalize_partitions
        keys=['GENKAI:005687','GENKAI:005688','GENKAI:005689']
        pair=review_spec(146)['ordered_pairs'][keys[1]]
        pairs=dict.fromkeys(keys[1:],pair)
        items=[dict(record=dict(source_entry_key=k),detail=dict(headword_index=dict(entry_id=k),
                    machine_extraction={},id=k,headword=h,reading=r,part_of_speech='名'))
               for k,h,r in zip(keys,['大切','大口','大口'],['おほぎり','おほくち','おほくち'],strict=True)]
        for item in items[:2]:
            item['partition']=dict(previous_id='689428293205011598',parts=keys[:2])
        def plan(trial):
            def hold(*args):
                pass
            checked=check_partition_pairs(deepcopy(trial),pairs,hold)
            return complete_pairs(finalize_partitions(checked,hold),pairs,hold)
        result=plan(items)
        self.assertEqual(len(result),3)
        self.assertEqual([i['redirect']['parts'] for i in result if 'redirect' in i],[keys[:2]])
        for missing in range(3):
            self.assertEqual(plan(items[:missing]+items[missing+1:]),[])
        items[2]['redirect']=dict(previous_id='689428293205011598',audit_sha256='bad')
        self.assertEqual(plan(items),[])


class ContinuedHomographs(unittest.TestCase):
    @unittest.skipUnless(Path('data/processed/genkai-992954/253.jpg').is_file(), 'needs Genkai 253')
    def test_continuation_needs_adjacent_index_tiers_and_pinned_columns(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_homonyms import tier_continuation
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [253]))
        lineage = page['lineage']
        spec = review_spec(253)['ordered_pairs']['GENKAI:013545']
        slots = [s for s in lineage['slots'] if s['index_id'] in ('GENKAI:013545','GENKAI:013546')]
        pins = spec['tier_continuation']
        locations = ['0362b', '0362c']
        self.assertTrue(tier_continuation(slots, pins, lineage, locations))
        for wrong in (locations[::-1], ['0362b','0363c'], ['0362b','0362b']):
            self.assertFalse(tier_continuation(slots, pins, lineage, wrong))
        self.assertFalse(tier_continuation(slots, pins[1:], lineage, locations))
        self.assertFalse(tier_continuation(slots[::-1], pins, lineage, locations))
        lineage['ocr_regions'][124][2] -= 20
        self.assertFalse(tier_continuation(slots, pins, lineage, locations))
        altered = [dict(p, xyxy=lineage['ocr_regions'][p['box']][2:]) for p in pins]
        self.assertFalse(tier_continuation(slots, altered, lineage, locations))


class TripleFixture:
    section = 'ordered_triples'

    def setUp(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        if not Path(f'data/processed/genkai-992954/{self.scan}.jpg').is_file():
            self.skipTest(f'needs Genkai {self.scan}')
        _, (self.page,) = prepare_section(profile, source_pages(profile, [self.scan]))
        self.spec = review_spec(self.scan)[self.section][self.first_key]
        self.keys = [p['index_id'] for p in self.spec['parts']]
        self.anchor = self.spec.get('intervening', {}).get('index_id')
        self.entries = {}
        self.records = []
        for s in self.page['lineage']['slots']:
            key = s['index_id']
            self.entries[key] = dict(key=key, page=self.scan, row={'底本所在':self.location})
            if key not in self.keys and key != self.anchor:
                continue
            span = dict(page=self.scan, source_id='992954', char_start=s['start'], char_end=s['end'],
                        evidence_kind='image_transcription_unreviewed', ocr_ranges=s['ocr_ranges'])
            self.records.append(dict(source_entry_key=key, source_segments=[span],
                raw_text=self.page['raw_text'][s['start']:s['end']],
                fields=dict(definition=[dict(text=t) for t in s['definition']])))

    def bind(self, rows):
        initial = {k:([k] if k == self.anchor else self.keys) for k in (r['source_entry_key'] for r in rows)}
        candidates = deepcopy(initial)
        result = ordered_pairs(rows, candidates, {self.scan:self.page}, self.entries)
        if result:
            self.assertEqual(candidates, {k:[k] for k in initial})
        else:
            self.assertEqual(candidates, initial)
        return result


class TwoTamanowoColumns(TripleFixture, unittest.TestCase):
    section = 'ordered_pairs'
    scan, first_key, location = 386, 'GENKAI:022880', '0621a'

    def test_pinned_pair_requires_both_entries_and_no_redirect(self):
        pairs = self.bind(self.records[::-1])
        self.assertEqual(set(pairs), set(self.keys))
        items = [dict(record=r, detail=dict(headword_index=dict(entry_id=r['source_entry_key'])))
                 for r in self.records]
        self.assertEqual(complete_pairs(items, pairs, self.fail), items)
        self.assertFalse(complete_pairs(items[:1], pairs, lambda *_: None))
        items[0]['redirect'] = {'previous_id': 'unrelated'}
        self.assertFalse(complete_pairs(items, pairs, lambda *_: None))

    def test_reject_moved_ruby_or_mixed_glosses(self):
        altered = deepcopy(self.records)
        altered[0]['fields'] = altered[1]['fields']
        self.assertFalse(self.bind(altered))
        self.page['lineage']['ocr_regions'][15][2] += 1
        self.assertFalse(self.bind(self.records))


class FourShikiColumns(TripleFixture, unittest.TestCase):
    section = 'ordered_quartets'
    scan, first_key, location = 291, 'GENKAI:016019', '0435b'

    def test_require_the_separate_shiki_anchor(self):
        groups = self.bind(self.records[::-1])
        self.assertEqual(set(groups), set(self.keys))
        items = [dict(record=r, detail=dict(headword_index=dict(entry_id=r['source_entry_key'])))
                 for r in self.records]
        self.assertEqual(complete_pairs(items, groups, self.fail), items)
        self.assertFalse(complete_pairs(items[:3]+items[4:], groups, lambda *_: None))
        self.assertFalse(self.bind(self.records[:3]+self.records[4:]))
        self.records[3]['raw_text'] += '誤'
        self.assertFalse(self.bind(self.records))

    def test_require_exact_glosses_and_coordinates(self):
        rows = deepcopy(self.records)
        rows[1]['fields'] = rows[2]['fields']
        self.assertFalse(self.bind(rows))
        self.page['lineage']['ocr_regions'][246][2] += 1
        self.assertFalse(self.bind(self.records))


class ThreeSashiColumns(TripleFixture, unittest.TestCase):
    scan, first_key, location = 271, 'GENKAI:014819', '0398b'

    def test_all_three_without_previous_rows(self):
        groups = self.bind(self.records[::-1])
        self.assertEqual(set(groups), set(self.keys))
        items = [dict(record=r, detail=dict(headword_index=dict(entry_id=k)))
                 for r,k in zip(self.records, self.keys, strict=True)]
        self.assertEqual(complete_pairs(items, groups, self.fail), items)
        self.assertFalse(complete_pairs(items[:2], groups, lambda *_: None))
        items[1]['redirect'] = dict(previous_id='unexpected')
        self.assertFalse(complete_pairs(items, groups, lambda *_: None))
        self.page['lineage']['ocr_regions'][129][2] += 1
        self.assertFalse(self.bind(self.records))


class ThreeKobanColumns(TripleFixture, unittest.TestCase):
    scan, first_key, location = 251, 'GENKAI:013408', '0358c'

    def test_reverse_inference_and_missing_sibling(self):
        groups = self.bind(self.records[::-1])
        self.assertEqual(set(groups), set(self.keys))
        self.assertFalse(self.bind(self.records[:-1]))
        items = [dict(record=r, detail=dict(headword_index=dict(entry_id=k)))
                 for r,k in zip(self.records, self.keys, strict=True)]
        items[-1]['redirect'] = dict(previous_id=self.spec['single_donor']['previous_id'])
        self.assertEqual(complete_pairs(items, groups, self.fail), items)
        self.assertFalse(complete_pairs(items[1:], groups, lambda *_: None))

    def test_changed_definition_or_coordinate(self):
        rows = deepcopy(self.records)
        rows[1]['fields'] = rows[2]['fields']
        self.assertFalse(self.bind(rows))
        self.page['lineage']['ocr_regions'][123][2] += 1
        self.assertFalse(self.bind(self.records))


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
