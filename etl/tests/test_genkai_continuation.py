"""Real image continuation: the last gloss crosses to a new scan."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from kokusho_etl.langextract.corpus import load_profile, source_pages, source_spans, windows
from kokusho_etl.langextract.genkai_continuation import prepare_joined, check_joined, verify_legacy
from kokusho_etl.storage import canonical, digest


ARCHIVE=Path('data/processed/genkai-992954/116-before.json')


class TagishiTests(unittest.TestCase):
    @unittest.skipUnless(ARCHIVE.with_name('554-before.json').is_file(), 'needs Genkai 554–555')
    def test_mae_suffix_preserves_both_citations_and_readings(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [554, 555]))
        proof = json.loads(Path('config/extraction/genkai-555-join.json').read_bytes())
        old, = [r for r in json.loads(ARCHIVE.with_name('554-before.json').read_bytes())
                if r['id'] == proof['previous_id']]
        verify_legacy(old, pages, proof)
        self.assertEqual(pages[0]['lineage']['expected_fields']['part_of_speech'], ['接尾'])
        self.assertEqual(proof['boxes'], [[327,324,325,326,328], [2,1]])
        for label in ('opening_ruby', 'additional_ruby'):
            changed = deepcopy(proof)
            changed[label][0]['xyxy'][0] += 1
            with self.assertRaises(ValueError):
                verify_legacy(old, pages, changed)

    @unittest.skipUnless(ARCHIVE.with_name('508-before.json').is_file(), 'needs Genkai 504–508')
    def test_hisame_shared_quotation_stops_before_the_homophone(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [504, 505]))
        fields = pages[0]['lineage']['expected_fields']
        self.assertEqual(fields['headword'], ['大雨'])
        self.assertEqual(fields['variants'], ['甚雨'])
        self.assertEqual(fields['reading'], ['ひさめ'])
        phrase = '泣ク淚、霈霖ニ降レバ'
        self.assertTrue(pages[1]['raw_text'].endswith(phrase + '」'))
        self.assertNotIn('氷雨', pages[1]['raw_text'])
        section = json.loads(Path('config/extraction/genkai-508-section.json').read_bytes())
        hizuchi, = [r for group in section['groups'] for r in group if r['index_id'] == 'GENKAI:031065']
        self.assertIn(phrase, hizuchi['quote'])

    @unittest.skipUnless(ARCHIVE.with_name('508-before.json').is_file(), 'needs Genkai 507/508')
    def test_hitsuji_only_first_sense_crosses_the_scan_boundary(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [507, 508]))
        audit = json.loads(Path('config/extraction/genkai-508-join.json').read_bytes())
        rows = json.loads(ARCHIVE.with_name('507-before.json').read_bytes())
        old, = [r for r in rows if r['id'] == audit['previous_id']]
        verify_legacy(old, pages, audit)
        fields = pages[0]['lineage']['expected_fields']
        self.assertEqual(fields['headword'], ['未'])
        first, hour, direction = fields['definition']
        self.assertTrue(pages[0]['raw_text'].endswith(first[:-2]))
        self.assertEqual(pages[1]['raw_text'], f'ヨ。(二){hour}(三){direction}')
        with self.assertRaises(ValueError):
            verify_legacy(old, pages, dict(audit, margin=[]))

    @unittest.skipUnless(ARCHIVE.with_name('500-before.json').is_file(), 'needs Genkai 500/501')
    def test_hiogi_separates_two_senses_sharing_the_same_old_citations(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [500,501]))
        audit = json.loads(Path('config/extraction/genkai-501-join.json').read_bytes())
        rows = json.loads(ARCHIVE.with_name('500-before.json').read_bytes())
        old, = [r for r in rows if r['id'] == audit['previous_id']]
        verify_legacy(old, pages, audit)
        first, plant = pages[0]['lineage']['expected_fields']['definition']
        self.assertTrue(first.endswith('皆、官家ノ用ナリ。'))
        self.assertTrue(plant.startswith('草ノ名、'))
        moved = deepcopy(pages)
        moved[0]['lineage']['expected_fields']['definition'] = [first + plant[:4], plant[4:]]
        with self.assertRaisesRegex(ValueError, 'Changed numbered continuation'):
            verify_legacy(old, moved, audit)
        for index in (0, 1):
            wrong = deepcopy(old)
            wrong['senses'][index]['citations'].pop()
            with self.assertRaisesRegex(ValueError, 'Previous citation mismatch'):
                verify_legacy(wrong, pages, dict(audit, previous_sha256=digest(canonical(wrong))))

    @unittest.skipUnless(ARCHIVE.with_name('483-before.json').is_file(), 'needs Genkai 482/483')
    def test_salamander_excludes_folio_and_two_following_heads(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [482,483]))
        audit = json.loads(Path('config/extraction/genkai-483-join.json').read_bytes())
        rows = json.loads(ARCHIVE.with_name('483-before.json').read_bytes())
        old, = [r for r in rows if r['id'] == audit['previous_id']]
        verify_legacy(old, pages, audit)
        self.assertEqual(pages[1]['raw_text'], 'ヲ見ヨ、其大小、二種、共ニイフガ如シ。')
        for change in (dict(page_number=0), dict(omitted_ruby=7), dict(second='GENKAI:029489')):
            wrong = dict(audit,following_spill={**audit['following_spill'], **change})
            with self.assertRaises(ValueError):
                verify_legacy(old, pages, wrong)
        with self.assertRaises(ValueError):
            verify_legacy(old, pages, dict(audit,following_boxes=[2,3]))

    @unittest.skipUnless(ARCHIVE.with_name('478-before.json').is_file(), 'needs Genkai 477/478')
    def test_boufu_joins_only_senjin_and_keeps_both_ruby(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [477,478]))
        audit = json.loads(Path('config/extraction/genkai-478-join.json').read_bytes())
        rows = json.loads(ARCHIVE.with_name('477-before.json').read_bytes())
        old, = [r for r in rows if r['id'] == audit['previous_id']]
        verify_legacy(old, pages, audit)
        self.assertEqual(pages[1]['raw_text'], '先人')
        self.assertEqual([r['quote'] for r in audit['opening_ruby']], ['ボ','ナ'])
        for index in (0,1):
            changed = deepcopy(audit)
            changed['opening_ruby'][index]['main_box'] = 400
            with self.assertRaises(ValueError):
                verify_legacy(old, pages, changed)
        with self.assertRaises(ValueError):
            verify_legacy(old, pages, dict(audit, missing_tail={}))

    @unittest.skipUnless(ARCHIVE.with_name('460-before.json').is_file(), 'needs Genkai 459/460')
    def test_eclipse_preserves_legacy_order_and_both_ruby_spans(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [459,460]))
        audit = json.loads(Path('config/extraction/genkai-460-join.json').read_bytes())
        rows = json.loads(ARCHIVE.with_name('459-before.json').read_bytes())
        old, = [r for r in rows if r['id'] == audit['previous_id']]
        verify_legacy(old, pages, audit)
        self.assertIn('地球ノ交グワツソク', old['original_text'])
        self.assertIn('地球ノ交會シテ', pages[0]['raw_text'])
        self.assertNotIn('グワツソク', pages[0]['raw_text'])
        self.assertIn('日帶蝕、月帶蝕', pages[1]['raw_text'])
        for field in ('legacy_order', 'opening_ruby', 'missing_tail'):
            changed = deepcopy(audit)
            del changed[field]
            with self.assertRaises(ValueError):
                verify_legacy(old, pages, changed)
        for box in (436,437,438,442,443):
            changed = deepcopy(pages)
            changed[0]['lineage']['ocr_regions'][box][4] += 1
            with self.assertRaises(ValueError):
                verify_legacy(old, changed, audit)

    @unittest.skipUnless(ARCHIVE.with_name('459-before.json').is_file(), 'needs Genkai 459')
    def test_calendar_requires_both_dates_and_each_printed_region(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, check_calendar, prepare_section
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [459]))
        review = json.loads(READINGS.read_bytes())['459']
        check_calendar(page, review)
        text = review['transcription']
        self.assertEqual(text.count('陰曆、'), 24)
        self.assertEqual(text.count('陽曆、'), 24)
        self.assertTrue(text.startswith('春　立春　陰曆、正月節　陽曆、二月三日'))
        self.assertTrue(text.endswith('大寒　陰曆、十二月中　陽曆、一月廿日'))
        for change in (dict(calendar_sha256='0'*64),
                       dict(transcription=text.replace('二月三日','二月四日'))):
            with self.assertRaises(ValueError):
                check_calendar(page, dict(review, **change))
        changed = deepcopy(page)
        spans = changed['lineage']['leading_fragment']['ocr_ranges']
        self.assertEqual([r['box'] for r in spans[:5]], [5,3,1,4,2])
        spans[2], spans[3] = spans[3], spans[2]
        with self.assertRaises(ValueError):
            check_calendar(changed, review)
        changed = deepcopy(page)
        changed['lineage']['ocr_regions'][2][2] += 1
        with self.assertRaises(ValueError):
            check_calendar(changed, review)

    def test_namomi_corrected_column_ends_before_second_sense(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, numbered_parts
        review = json.loads(READINGS.read_bytes())['455']
        row = json.loads(Path('config/extraction/genkai-454-section.json').read_bytes())['groups'][-1][-1]
        args = row['quote'], row['fields']['definition']
        first, senses = numbered_parts(*args, review)
        self.assertTrue(row['quote'].endswith('卷耳葈耳蒼耳〓'))
        self.assertTrue(first.endswith('卷耳枲耳蒼耳'))
        self.assertEqual(len(senses), 2)
        self.assertTrue(senses[0].endswith('卷耳枲耳蒼耳'))
        self.assertTrue(senses[1].startswith('又、雌ーアリ'))
        for change in (dict(prior='枲耳蒼耳'), dict(printed='枲耳蒼字'), dict(note='')):
            bad = deepcopy(review)
            bad['end_placeholder']['final_column'].update(change)
            with self.assertRaises(ValueError):
                numbered_parts(*args, bad)

    @unittest.skipUnless(ARCHIVE.with_name('455-before.json').is_file(), 'needs Genkai 454/455')
    def test_namomi_requires_exact_original_column(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, pair, prepare_section
        profile = load_profile('genkai')
        pages = source_pages(profile, [454,455])
        left, right = [prepare_section(profile, [p])[1][0] for p in pages]
        review = json.loads(READINGS.read_bytes())['455']
        self.assertEqual(pair(left, right, review)['following_id'], 'GENKAI:027495')
        for change in (dict(ocr='枲耳 蒼耳'), dict(region=[2167,2171,873,2770,932,2976]),
                       dict(printed='桌耳蒼耳')):
            bad = deepcopy(review)
            bad['end_placeholder']['final_column'].update(change)
            with self.assertRaises(ValueError):
                pair(left, right, bad)

    def test_nagi_ruby_requires_both_exact_ocr_regions(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        regions = {365: [3271,3272,884,2455,919,2495], 366: [3272,3298,842,2160,903,2984]}
        ruby = dict(box=365, main_box=366, quote='ナ')
        self.assertTrue(aligned_ruby(regions, [366], ruby))
        self.assertFalse(aligned_ruby(regions, [366], dict(ruby, quote='メ')))
        for box in regions:
            for i in range(6):
                changed = deepcopy(regions)
                changed[box][i] += 1
                self.assertFalse(aligned_ruby(changed, [366], ruby))

    def test_toshi_annotation_and_held_marker(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, numbered_parts
        review = json.loads(READINGS.read_bytes())['435']
        row = json.loads(Path('config/extraction/genkai-434-section.json').read_bytes())['groups'][-1][-1]
        self.assertEqual(row['index_id'], review['index_id'])
        gloss = row['fields']['definition']
        left, senses = numbered_parts(row['quote'], gloss, review)
        self.assertEqual(left, row['quote'].removesuffix('〓').replace('（一）', '(一)'))
        self.assertEqual(len(senses), 5)
        self.assertTrue(senses[0].startswith('太陽ノ、黃道'))
        self.assertIn('地球ノ、軌道ヲ', senses[0])
        self.assertTrue(senses[-1].endswith('ー祈」'))
        for key, value in [('annotation', '〔過グルヿ〕'), ('first_fragment', left[:-1]),
                           ('completion', review['numbered']['completion'][1:])]:
            changed = deepcopy(review)
            changed['numbered'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                numbered_parts(row['quote'], gloss, changed)
        with self.assertRaises(ValueError):
            numbered_parts(row['quote'].replace('（一）', '（二）'), gloss, review)

    @unittest.skipUnless(ARCHIVE.with_name('435-before.json').is_file(), 'needs Genkai 434–435')
    def test_toshi_first_sense_spans_both_scans(self):
        profile = load_profile('genkai')
        _, (left, right) = prepare_joined(profile, source_pages(profile, [434, 435]))
        fields = left['lineage']['expected_fields']
        self.assertEqual(fields['annotations'], ['〔過グルヿ疾シノ義カト云〕'])
        self.assertEqual(len(fields['definition']), 5)
        self.assertEqual(fields['definition'][0], left['raw_text'].split('(一)')[1]
                         + right['raw_text'].split('(二)')[0])
        parts = left['lineage']['joined']['parts']
        self.assertEqual([part['page'] for part in parts], [434, 435])
        for part, scan in zip(parts, (left, right)):
            self.assertTrue(part['ocr_ranges'])
            self.assertEqual(part['text'], scan['raw_text'])

    @unittest.skipUnless(ARCHIVE.with_name('422-before.json').is_file(), 'needs Genkai 422–423')
    def test_tetsu_second_sense_number_is_on_next_scan(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, pair, prepare_section
        profile = load_profile('genkai')
        scans = source_pages(profile, [422, 423])
        _, pages = prepare_joined(profile, scans)
        left, right = pages
        self.assertTrue(left['raw_text'].endswith('但シ、'))
        self.assertNotIn('(二)', left['raw_text'])
        self.assertNotIn('〓', left['raw_text'])
        self.assertTrue(right['raw_text'].endswith('(二)鐵色。'))
        first, second = left['lineage']['expected_fields']['definition']
        self.assertIn('但シ、炭素ノ量、', first)
        self.assertEqual(second, '鐵色。')
        audit = json.loads(Path('config/extraction/genkai-423-join.json').read_bytes())
        rows = json.loads(ARCHIVE.with_name('422-before.json').read_bytes())
        old, = [r for r in rows if r['id'] == audit['previous_id']]
        verify_legacy(old, pages, audit)
        changed = deepcopy(audit)
        changed['opening_ruby'][-1]['main_box'] = 399
        with self.assertRaises(ValueError):
            verify_legacy(old, pages, changed)
        _, (before,) = prepare_section(profile, scans[:1])
        _, (after,) = prepare_section(profile, scans[1:])
        review = json.loads(READINGS.read_bytes())['423']
        for key, val in [('last_column', 399), ('unprinted_placeholder', '(三)〓')]:
            changed = deepcopy(review)
            changed['numbered'][key] = val
            with self.subTest(key=key), self.assertRaises(ValueError):
                pair(before, after, changed)

    @unittest.skipUnless(ARCHIVE.with_name('410-before.json').is_file(), 'needs Genkai 410–411')
    def test_tsutanashi_has_one_annotation_and_three_senses_on_next_scan(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [410, 411]))
        left, right = pages
        fields = left['lineage']['expected_fields']
        self.assertEqual(fields['annotations'], ['〔傳無シノ意カト云〕'])
        self.assertEqual(left['raw_text'], 'つた-な-し(形・一)【拙】〔傳無シノ意カト云〕')
        self.assertEqual(len(fields['definition']), 3)
        self.assertEqual(right['raw_text'], ''.join(
            f'({n}){s}' for n, s in zip('一二三', fields['definition'], strict=True)))
        audit = json.loads(Path('config/extraction/genkai-411-join.json').read_bytes())
        rows = json.loads(ARCHIVE.with_name('410-before.json').read_bytes())
        old, = [r for r in rows if r['id'] == audit['previous_id']]
        verify_legacy(old, pages, audit)
        changed = deepcopy(audit)
        changed['boxes'][0].pop()
        with self.assertRaises(ValueError):
            verify_legacy(old, pages, changed)

    def test_first_gloss_number_on_either_side_of_page_turn(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, deferred_definitions
        reviews = json.loads(READINGS.read_bytes())
        for page, count in ((107, 2), (411, 3), (522, 2)):
            with self.subTest(page=page):
                opening = json.loads(Path(f'config/extraction/genkai-{page-1}-section.json').read_bytes())['groups'][-1][-1]
                review = reviews[str(page)]
                self.assertEqual(opening['index_id'], review['index_id'])
                senses = deferred_definitions(opening['quote'], opening['fields'], review)
                self.assertEqual(len(senses), count)
                self.assertEqual(review['transcription'].startswith('(一)'), page == 411)
                for changed in (review['transcription'].replace('(二)', '(三)'),
                                '(一)' + review['transcription'], review['transcription'][:-1]):
                    with self.assertRaises(ValueError):
                        deferred_definitions(opening['quote'], opening['fields'], dict(review, transcription=changed))
                with self.assertRaises(ValueError):
                    deferred_definitions(opening['quote'][:-1], opening['fields'], review)

    def test_fukuru_split_note_is_not_a_sense(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, deferred_definitions
        opening = json.loads(Path('config/extraction/genkai-521-section.json').read_bytes())['groups'][-1][-1]
        review = json.loads(READINGS.read_bytes())['522']
        self.assertEqual(deferred_definitions(opening['quote'], opening['fields'], review),
                         ['內ヨリ外ヘ張ル。起チアガル。モチアガル。', '俗ニ、怒ル。ハラダツ。'])
        for change in (dict(annotation_prefix='〔噴クノ轉'), dict(annotation='〔噴クノ轉カ〕'),
                       dict(annotation_prefix=''), dict(annotation_prefix='〔噴クノ轉カト云〕')):
            bad = deepcopy(review)
            bad['deferred_senses'].update(change)
            with self.assertRaises(ValueError):
                deferred_definitions(opening['quote'], opening['fields'], bad)

    @unittest.skipUnless(ARCHIVE.with_name('379-before.json').is_file(), 'needs Genkai 379–380')
    def test_tatsu_legacy_order_and_complete_tenth_sense(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [379,380]))
        audit = json.loads(Path('config/extraction/genkai-380-join.json').read_bytes())
        rows = json.loads(ARCHIVE.with_name('379-before.json').read_bytes())
        old, = [r for r in rows if r['id'] == audit['previous_id']]
        verify_legacy(old, pages, audit)
        for field in ('legacy_order', 'missing_tail', 'previous_sense_count'):
            changed = deepcopy(audit)
            del changed[field]
            with self.assertRaises(ValueError):
                verify_legacy(old, pages, changed)
        for box in (422,423,424,434,441):
            changed = deepcopy(pages)
            changed[0]['lineage']['ocr_regions'][box][4] += 1
            with self.assertRaises(ValueError):
                verify_legacy(old, changed, audit)

    def test_tatsu_tenth_sense_crosses_into_380(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, numbered_parts, opening_reading
        opening = json.loads(Path('config/extraction/genkai-379-section.json').read_bytes())['groups'][-1][-1]
        review = json.loads(READINGS.read_bytes())['380']
        quote, senses = opening['quote'], opening['fields']['definition']
        self.assertEqual(opening['index_id'], review['index_id'])
        self.assertEqual(senses[-1], '成〓')
        before, joined = numbered_parts(quote, senses, review)
        self.assertEqual(before, quote[:-1])
        self.assertEqual(len(joined), 14)
        self.assertEqual(joined[:9], senses[:9])
        self.assertTrue(joined[9].startswith('成シ定ム。'))
        self.assertTrue(joined[10].startswith('モチヰニナス。'))
        self.assertTrue(joined[-1].endswith('面目ヲ全クス。'))
        for changed in (senses[1:], [*senses[:-1], '成'], list(reversed(senses))):
            with self.assertRaises(ValueError):
                numbered_parts(quote, changed, review)
        with self.assertRaises(ValueError):
            opening_reading(quote, opening['fields'], dict(end_placeholder=review['end_placeholder']))
        with self.assertRaises(ValueError):
            numbered_parts(quote, senses, dict(review, transcription=review['transcription'].replace('(十一)', '(十)')))

    @unittest.skipUnless(ARCHIVE.with_name('375-before.json').is_file(), 'needs Genkai 374–375')
    def test_both_reading_fragments_and_the_new_tail_are_required(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [374,375]))
        audit = json.loads(Path('config/extraction/genkai-375-join.json').read_bytes())
        rows = json.loads(ARCHIVE.with_name('374-before.json').read_bytes())
        old, = [r for r in rows if r['id'] == audit['previous_id']]
        verify_legacy(old, pages, audit)
        for field in ('opening_ruby', 'missing_tail'):
            changed = deepcopy(audit)
            del changed[field]
            with self.assertRaises(ValueError):
                verify_legacy(old, pages, changed)
        for ruby in audit['opening_ruby']:
            changed = deepcopy(pages)
            changed[0]['lineage']['ocr_regions'][ruby['box']][4] += 1
            with self.assertRaises(ValueError):
                verify_legacy(old, changed, audit)


@unittest.skipUnless(ARCHIVE.with_name('354-before.json').is_file(), 'needs Genkai 352–354 scans')
class DuplicateExposureTests(unittest.TestCase):
    def test_join_uses_the_indexed_exposure_and_replays_without_353(self):
        profile = load_profile('genkai')
        raw = source_pages(profile, [352, 353, 354])
        run, pages = prepare_joined(profile, raw)
        self.assertEqual('genkai-joined-352-354-1', run['version'])
        self.assertEqual((run, pages), prepare_joined(profile, raw[::2], version=run['version']))
        joined = pages[0]['lineage']['joined']
        self.assertEqual('GENKAI:020551', joined['index_id'])
        self.assertEqual('GENKAI:020552', joined['following_id'])
        self.assertEqual([352, 354], [part['page'] for part in joined['parts']])
        self.assertIn('固メ止ムル', ''.join(part['text'] for part in joined['parts']))
        self.assertEqual([[342, 343], [2, 1, 3]],
                         [[r['box'] for r in part['ocr_ranges']] for part in joined['parts']])
        for invalid in (raw[:2], raw[1:], [raw[0], dict(raw[-1], page=355)]):
            with self.assertRaisesRegex(ValueError, 'adjacent'):
                prepare_joined(profile, invalid)

    def test_duplicate_boundary_requires_exact_images(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, pair
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        before, after = [prepare_section(profile, [r])[1][0]
                         for r in source_pages(profile, [352, 354])]
        review = json.loads(READINGS.read_bytes())['354']
        for page in (before, after):
            original = page['lineage']['image_sha256']
            page['lineage']['image_sha256'] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'duplicate scan'):
                pair(before, after, review)
            page['lineage']['image_sha256'] = original


@unittest.skipUnless(ARCHIVE.with_name('238-before.json').is_file(), 'needs Genkai 237/238 scans')
class HeldPrefixTests(unittest.TestCase):
    def setUp(self):
        from kokusho_etl.langextract.importer import prepare_import
        from kokusho_etl.langextract.genkai_continuation import READINGS
        self.pin = json.loads(READINGS.read_bytes())['238']['opening_conflict']
        receipt = json.loads(Path('docs/evidence/genkai-237-238-joined.json').read_bytes())
        self.join = prepare_import(receipt['run_id'])
        self.prefix = prepare_import(self.pin['run_id'])
        opening, = [r for r in self.prefix['records'] if r['record_sha256'] == self.pin['record_sha256']]
        self.old = dict(payload=opening, lexeme_status='draft', review_status='pending')

    def test_only_one_exact_pending_opening_can_be_extended(self):
        from kokusho_etl.langextract.importer import snapshot_conflicts, separate_conflicts
        records = self.join['records']
        self.assertTrue(separate_conflicts(records, [self.old['payload']])[2])
        self.assertEqual(snapshot_conflicts(self.join, [self.old]), (records, [], []))
        self.assertTrue(records[0]['raw_text'].endswith('イト苦シウ」'))
        altered = deepcopy(self.old)
        altered['payload']['source_segments'][0]['ocr_ranges'][0]['char_start'] += 1
        for prior in [altered, dict(self.old, review_status='rejected'),
                      dict(self.old, review_status='approved'), dict(self.old, lexeme_status='withdrawn')]:
            self.assertTrue(snapshot_conflicts(self.join, [prior])[2])
        other = deepcopy(self.old)
        other['payload']['source_entry_key'] += '-other'
        self.assertTrue(snapshot_conflicts(self.join, [self.old, other])[2])

    def test_preserve_both_margins_and_ocr_offsets(self):
        from kokusho_etl.langextract.genkai_continuation import check_conflicted_prefix
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        _, (next_page,) = prepare_section(profile, source_pages(profile, [238]))
        before, = self.prefix['pages']
        check_conflicted_prefix(before, next_page, self.pin)
        for change in [dict(previous_id='0'), dict(next_boxes=[2,4,5]), dict(next_ocr=''),
                       dict(record_sha256=''), dict(next_image_sha256='')]:
            with self.assertRaises(ValueError):
                check_conflicted_prefix(before, next_page, {**self.pin, **change})
        spec = json.loads(Path('config/extraction/genkai-238-join.json').read_bytes())
        old, = [r for r in json.loads(ARCHIVE.with_name('237-before.json').read_bytes())
                if r['id'] == self.pin['previous_id']]
        verify_legacy(old, self.join['pages'], spec)
        for change in [dict(margin=[]), dict(opening_ruby=[]), dict(additional_ruby=[])]:
            with self.assertRaises(ValueError):
                verify_legacy(old, self.join['pages'], {**spec, **change})


@unittest.skipUnless(ARCHIVE.with_name('224-before.json').is_file(), 'needs Genkai 224/225 scans')
class GanninBoundary(unittest.TestCase):
    def setUp(self):
        self.profile = load_profile('genkai')
        self.raw = source_pages(self.profile, [224, 225])
        self.old = {r['id']: r for r in json.loads(ARCHIVE.with_name('224-before.json').read_bytes())}

    def test_both_running_heads_and_repeated_citations(self):
        _, pages = prepare_joined(self.profile, self.raw)
        review = json.loads(Path('config/extraction/genkai-225-join.json').read_bytes())
        old = self.old[review['previous_id']]
        verify_legacy(old, pages, review)
        self.assertTrue(pages[0]['raw_text'].endswith('願ヲカクル人。(二)'))
        self.assertTrue(pages[1]['raw_text'].startswith('往時、江戶'))
        proof = review['leading_margin']
        for change in (dict(box=1), dict(quote='くわん'), dict(xyxy=[0,0,0,0])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify_legacy(old, pages, dict(review, leading_margin={**proof, **change}))
        for change in (dict(trailing_margin=[]), dict(opening_ruby=[]), dict(previous_sense_count=1)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify_legacy(old, pages, {**review, **change})

    def test_kannin_ends_before_gannin_ruby(self):
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import margin_spec, next_opening_matches
        _, (page,) = prepare_section(self.profile, self.raw[:1])
        key = 'GENKAI:011317'
        spec = margin_spec(224, key)
        old = self.old[spec['checks'][key]['previous_id']]
        self.assertTrue(next_opening_matches(old, page, spec, key))
        for change in (dict(box=413), dict(quote='願'), dict(main_box=413), dict(xyxy=[0,0,0,0])):
            changed = deepcopy(spec)
            changed['checks'][key]['next_opening']['borrowed_ruby'].update(change)
            with self.subTest(change=change):
                self.assertFalse(next_opening_matches(old, page, changed, key))
        spec['checks'][key]['next_opening']['record_sha256'] = '0' * 64
        self.assertFalse(next_opening_matches(old, page, spec, key))


class SenseBoundary(unittest.TestCase):
    @unittest.skipUnless(all(Path(f'data/processed/genkai-992954/{n}.jpg').is_file()
                             for n in (385, 386)), 'needs Genkai 385–386')
    def test_onion_ruby_is_distinct_from_the_final_body_comma(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, pair
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        raw = source_pages(profile, [385, 386])
        left, right = [prepare_section(profile, [page])[1][0] for page in raw]
        review = json.loads(READINGS.read_bytes())['386']
        parts = pair(left, right, review)['parts']
        self.assertEqual([s['box'] for s in parts[0]['ocr_ranges']], [371, 372, 373, 370])
        self.assertEqual(''.join(p['text'] for p in parts),
                         'たま-ねぎ(名)【玉葱】葱ノ類ニテ、根、大ナル塊ヲナス、近年西洋舶來ノ種ナリ。')
        for delta in (dict(reading='クワイ'), dict(quote='タマ'), dict(main_box=371)):
            altered = deepcopy(review)
            altered['end_placeholder']['trailing_ruby'].update(delta)
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                pair(left, right, altered)
        left['lineage']['ocr_regions'][370][2] -= 1
        with self.assertRaises(ValueError):
            pair(left, right, review)

    @unittest.skipUnless(all(Path(f'data/processed/genkai-992954/{n}.jpg').is_file()
                             for n in (350, 351)), 'needs Genkai 350–351')
    def test_zekku_ends_in_main_column_before_ruby(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, pair
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        raw = source_pages(profile, [350, 351])
        left, right = [prepare_section(profile, [page])[1][0] for page in raw]
        review = json.loads(READINGS.read_bytes())['351']
        parts = pair(left, right, review)['parts']
        self.assertEqual([s['box'] for s in parts[0]['ocr_ranges']], [364, 365, 363])
        self.assertTrue(left['raw_text'].endswith('對句ヲ〓'))
        self.assertEqual(''.join(p['text'] for p in parts),
                         'ぜつ-く(名)【絶句】詩ノ一體、律ノ中ノ二ノ對句ヲ絕チテ、首尾ノ四句ニテ成ルモノ。')
        for change in [dict(box=364), dict(main_box=364), dict(quote='リ'),
                       dict(xyxy=[701, 2550, 729, 2601])]:
            changed = deepcopy(review)
            changed['end_placeholder']['trailing_ruby'].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                pair(left, right, changed)
        del changed['end_placeholder']['trailing_ruby']
        with self.assertRaises(ValueError):
            pair(left, right, changed)

    @unittest.skipUnless(all(Path(f'data/processed/genkai-992954/{n}.jpg').is_file()
                             for n in (343, 344)), 'needs Genkai 343–344')
    def test_suikan_carries_silk_then_starts_second_sense_before_drought(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, pair
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        raw = source_pages(profile, [343,344])
        _, pages = prepare_joined(profile, raw)
        fields = pages[0]['lineage']['expected_fields']
        self.assertEqual(fields['headword'], ['水干'])
        first, second = fields['definition']
        self.assertEqual(first, '糊ヲ用ヰズ水張ニシテ干シタル絹、「ーノ袍」ーノ狩衣」')
        self.assertTrue(second.startswith('常ニ、專ラ、ーノ狩衣ノ略稱'))
        self.assertTrue(second.endswith('袴ハ直垂ノ袴ノ如シ。'))
        left, right = [prepare_section(profile, [s])[1][0] for s in raw]
        self.assertTrue(left['raw_text'].endswith('干〓'))
        self.assertEqual(right['lineage']['slots'][0]['headword'], '水旱')
        review = json.loads(READINGS.read_bytes())['344']
        parts = pair(left, right, review)['parts']
        self.assertEqual([[r['box'] for r in p['ocr_ranges']] for p in parts],
                         [[342,343,344], list(range(1,8))])
        for key, change in [('end_placeholder', dict(box=343)),
                            ('numbered', dict(completion='シタル絹。')),
                            ('numbered', dict(first_fragment=left['raw_text'][-24:]))]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                pair(left, right, dict(review, **{key: {**review[key], **change}}))

    @unittest.skipUnless(all(Path(f'data/processed/genkai-992954/{n}.jpg').is_file()
                             for n in (231, 232)), 'needs Genkai 231–232')
    def test_kehashi_retains_both_sources_and_rejects_changed_marker(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, pair
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        raw = source_pages(profile, [231,232])
        _, pages = prepare_joined(profile, raw)
        self.assertTrue(pages[0]['raw_text'].endswith('〈嶮〉行キ過グルニ危'))
        self.assertTrue(pages[1]['raw_text'].startswith('シ。險難ナリ。'))
        self.assertEqual(pages[0]['lineage']['expected_fields']['variants'], ['嶮'])
        left, right = [prepare_section(profile, [s])[1][0] for s in raw]
        review = json.loads(READINGS.read_bytes())['232']
        self.assertTrue(left['raw_text'].endswith('危〓'))
        for change in (dict(box=424), dict(quote_sha256='0'*64), dict(image_sha256='0'*64)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                pair(left, right, dict(review, end_placeholder={**review['end_placeholder'], **change}))

    @unittest.skipUnless(all(Path(f'data/processed/genkai-992954/{n}.jpg').is_file()
                             for n in (201, 202)), 'needs Genkai 201–202')
    def test_keisaku_crosses_after_first_character_of_first_sense(self):
        from kokusho_etl.genkai_joined_drafts import reviewed_joins, check_sense
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        raw = source_pages(profile, [201, 202])
        _, pages = prepare_joined(profile, raw)
        _, (following,) = prepare_section(profile, raw[1:])
        first = following['lineage']['slots'][0]
        joined = pages[0]['lineage']['joined']
        (record, _, row), = reviewed_joins('genkai-joined-201-202')
        self.assertEqual(row['index_id'], 'GENKAI:009614')
        self.assertEqual((joined['following_id'], first['headword']), (first['index_id'], '迎山'))
        self.assertFalse({r['box'] for r in joined['parts'][1]['ocr_ranges']}
                         .intersection(first['ocr_boxes']))
        a, b = [check_sense(s, f, joined['parts']) for s, f in
                zip(row['senses'], record['fields']['definition'], strict=True)]
        self.assertEqual([(s['page'], s['raw_text']) for s in a],
                         [(201, '及'), (202, '第ノ語、詩文ノ秀逸。カウザク。')])
        self.assertEqual([s['page'] for s in b], [202])
        self.assertTrue(b[0]['raw_text'].startswith('轉ジテ、'))

    @unittest.skipUnless(all(Path(f'data/processed/genkai-992954/{n}.jpg').is_file()
                             for n in (199, 200)), 'needs Genkai 199–200')
    def test_kinsatsu_sign_ends_before_kinsatsu_banknote(self):
        from kokusho_etl.genkai_joined_drafts import reviewed_joins, check_sense
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        raw = source_pages(profile, [199, 200])
        _, pages = prepare_joined(profile, raw)
        _, (following,) = prepare_section(profile, raw[1:])
        next_slot = following['lineage']['slots'][0]
        (record, _, row), = reviewed_joins('genkai-joined-199-200')
        joined = pages[0]['lineage']['joined']
        self.assertEqual(row['index_id'], 'GENKAI:009447')
        self.assertEqual(joined['following_id'], next_slot['index_id'])
        self.assertEqual(next_slot['headword'], '金札')
        self.assertTrue(next_slot['definition'][0].startswith('政府ヨリ發行シテ'))
        self.assertEqual(record['image_reference']['parts'], joined['parts'])
        field, = record['fields']['definition']
        note, = row['senses']
        spans = check_sense(note, field, joined['parts'])
        self.assertEqual([(s['page'], s['raw_text']) for s in spans],
                         [(199, '〔或ハ金札ナドトモ記ス〕禁制ノ'), (200, '制札。')])
        self.assertFalse({x['box'] for x in joined['parts'][1]['ocr_ranges']}
                         .intersection(next_slot['ocr_boxes']))
        with self.assertRaises(ValueError):
            check_sense(note, dict(field, source_segments=field['source_segments'][:1]), joined['parts'])

    @unittest.skipUnless(all(Path(f'data/processed/genkai-992954/{n}.jpg').is_file()
                             for n in (197, 198)), 'needs Genkai 197–198')
    def test_giboshi_third_sense_continues_on_scan_198(self):
        from kokusho_etl.genkai_joined_drafts import reviewed_joins, check_sense
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [197, 198]))
        (record, _, row), = reviewed_joins('genkai-joined-197-198')
        self.assertEqual(row['index_id'], 'GENKAI:009283')
        parts = pages[0]['lineage']['joined']['parts']
        self.assertEqual(record['image_reference']['parts'], parts)
        self.assertEqual(parts[1]['text'], '紫ニシテ、亦、正シク開カズ。紫萼')
        fields = record['fields']['definition']
        for note, field, expected in zip(row['senses'], fields, [[197],[197],[197,198]], strict=True):
            spans = check_sense(note, field, parts)
            self.assertEqual([s['page'] for s in spans], expected)
        self.assertIn('淡紫ニシテ', fields[-1]['text'])
        changed = dict(fields[-1], source_segments=fields[-1]['source_segments'][:1])
        with self.assertRaises(ValueError):
            check_sense(row['senses'][-1], changed, parts)

    @unittest.skipUnless(all(Path(f'data/processed/genkai-992954/{n}.jpg').is_file()
                             for n in (194, 195)), 'needs Genkai 194–195')
    def test_kisuguni_variant_requires_both_original_scans(self):
        from kokusho_etl.langextract.genkai_binding import verified_spelling_source
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [194, 195]))
        pages = {p['page']: p for p in pages}
        record = json.loads(Path('docs/evidence/genkai-194-195-joined.json').read_bytes())['extraction']
        entry = dict(page=194, key='GENKAI:009060', headwords=['木強'])
        self.assertTrue(verified_spelling_source(record, entry, '木强', pages))
        self.assertFalse(verified_spelling_source(record, entry, '木強', pages))
        self.assertFalse(verified_spelling_source(record, dict(entry,key='GENKAI:009061'), '木强', pages))
        for index in (0, 1):
            for field, value in [('page_id',''), ('raw_text',''), ('ocr_ranges',[])]:
                changed = deepcopy(record)
                changed['source_segments'][index][field] = value
                self.assertFalse(verified_spelling_source(changed, entry, '木强', pages))
            changed = deepcopy(record)
            changed['image_reference']['parts'][index]['image_sha256'] = '0'*64
            self.assertFalse(verified_spelling_source(changed, entry, '木强', pages))
        incomplete = dict(record,source_segments=record['source_segments'][:1])
        self.assertFalse(verified_spelling_source(incomplete, entry, '木强', pages))

    def test_kikutoji_held_glyph_and_ruby(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, opening_reading, aligned_ruby
        review=json.loads(READINGS.read_bytes())['193']
        original=json.loads(Path('config/extraction/genkai-192-section.json').read_bytes())['groups'][-1][-1]
        record=json.loads(Path('docs/evidence/genkai-192-193-joined.json').read_bytes())['extraction']
        before,fields=opening_reading(original['quote'],original['fields'],review)
        self.assertIn('餘リヲ縮ネテ',original['fields']['definition'][0])
        self.assertIn('餘リヲ綰ネテ',before)
        self.assertEqual(before+review['transcription'],record['raw_text'])
        self.assertEqual(fields['definition'][0]+review['transcription'],record['fields']['definition'][0]['text'])
        for change in ({'prior':'ネ'}, {'printed':'綰ネ'}, {'quote_sha256':'0'*64}):
            bad=dict(review,opening_glyph={**review['opening_glyph'],**change})
            with self.assertRaises(ValueError):
                opening_reading(original['quote'],original['fields'],bad)
        spec=json.loads(Path('config/extraction/genkai-193-join.json').read_bytes())
        ruby,=spec['opening_ruby']
        regions={366:[3074,3075,*ruby['xyxy']],367:[3075,3099,761,2117,820,2883]}
        self.assertTrue(aligned_ruby(regions,regions,ruby))
        self.assertFalse(aligned_ruby(regions,regions,dict(ruby,quote='縮')))
        regions[366][3]+=1
        self.assertFalse(aligned_ruby(regions,regions,ruby))

    def test_saezuru_correction_is_limited_to_the_final_sense(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, opening_reading, aligned_ruby
        review=json.loads(READINGS.read_bytes())['278']
        original=json.loads(Path('config/extraction/genkai-277-section.json').read_bytes())['groups'][-1][-1]
        quote, fields=opening_reading(original['quote'], original['fields'], review)
        self.assertEqual(fields['definition'][:2], original['fields']['definition'][:2])
        self.assertIn('簑笠',fields['definition'][2])
        self.assertEqual(quote,original['quote'].replace('藥笠','簑笠'))
        for change in ({'sense':2},{'prior':'節'},{'quote_sha256':'0'*64}):
            bad=dict(review,opening_glyph={**review['opening_glyph'],**change})
            with self.assertRaises(ValueError):
                opening_reading(original['quote'], original['fields'], bad)
        audit=json.loads(Path('config/extraction/genkai-278-join.json').read_bytes())
        for ruby,main in zip(audit['opening_ruby'],[(917,2131,973,2920),(665,2127,725,2923)],strict=True):
            regions={ruby['box']:[0,1,*ruby['xyxy']],ruby['main_box']:[1,25,*main]}
            self.assertTrue(aligned_ruby(regions,regions,ruby))
            regions[ruby['box']][3]=0
            regions[ruby['box']][5]=1
            self.assertFalse(aligned_ruby(regions,regions,ruby))

    def test_sawagashi_preserves_printed_second_sense_prefix(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, numbered_parts
        review=json.loads(READINGS.read_bytes())['286']
        entry=json.loads(Path('config/extraction/genkai-285-section.json').read_bytes())['groups'][-1][-1]
        args=(entry['quote'],entry['fields']['definition'])
        left,defs=numbered_parts(*args,review)
        self.assertTrue(left.endswith('(二)騷'))
        self.assertEqual(defs,[args[1][0],'騷'+review['transcription']])
        for prefix in ('','騒','騷騷','〓'):
            with self.assertRaises(ValueError):
                numbered_parts(*args,dict(review,numbered=dict(review['numbered'],printed_prefix=prefix)))

    @unittest.skipUnless(Path('data/processed/genkai-992954/336.jpg').is_file(), 'needs Genkai 336')
    def test_sukuhi_duplicate_requires_equal_text_and_rectangle(self):
        from kokusho_etl.langextract.genkai_continuation import printed_fragment
        from kokusho_etl.langextract.image_page import prepare_section
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [336]))
        ref = page['lineage']
        carry = ref['leading_fragment']
        spans = carry['ocr_ranges']
        self.assertEqual([s['box'] for s in spans], [1,2,122])
        self.assertEqual(printed_fragment(ref, spans), carry['text'])
        i = spans[-1]['char_start']
        other = dict(ref, ocr=ref['ocr'][:i]+'援'+ref['ocr'][i+1:])
        self.assertEqual(printed_fragment(other, spans), carry['text']+'援兵')
        shifted = deepcopy(ref)
        shifted['ocr_regions'][122][2] += 1
        self.assertEqual(printed_fragment(shifted, spans), carry['text']+'授兵')

    def test_sukuhi_third_number_stays_on_first_scan(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, numbered_parts
        review = json.loads(READINGS.read_bytes())['336']
        row = json.loads(Path('config/extraction/genkai-335-section.json').read_bytes())['groups'][-1][-1]
        args = row['quote'], row['fields']['definition']
        left, definitions = numbered_parts(*args, review)
        self.assertEqual(left, row['quote'])
        self.assertTrue(left.endswith('賑恤(三)'))
        self.assertEqual(definitions, ['救フヿ。', '賑ハスヿ。賑恤', review['transcription']])
        for tail in ('', '〓', '(三)'+review['transcription'], review['transcription']+'(四)'):
            with self.assertRaises(ValueError):
                numbered_parts(*args, dict(review, transcription=tail))
        with self.assertRaises(ValueError):
            numbered_parts(*args, dict(review, numbered=dict(review['numbered'], next_marker='(二)')))
        with self.assertRaises(ValueError):
            numbered_parts(left, [definitions[0], definitions[1]], review)

    def test_kansho_second_number_before_page_turn(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, numbered_parts
        review=json.loads(READINGS.read_bytes())['183']
        entry=json.loads(Path('config/extraction/genkai-182-section.json').read_bytes())['groups'][-1][-1]
        args=(entry['quote'],entry['fields']['definition'])
        left,defs=numbered_parts(*args,review)
        self.assertTrue(left.endswith('(二)'))
        self.assertEqual(defs,['冬ノ寒サト、夏ノ暑サト。','寒中ト、暑中ト。'])
        for tail in ('','〓','(二)寒中ト、暑中ト。','寒中ト、暑中ト。かん-しよ(名)【漢書】'):
            with self.assertRaises(ValueError):
                numbered_parts(*args,dict(review,transcription=tail))
        with self.assertRaises(ValueError):
            numbered_parts(left+'字',[defs[0],'字'],review)

    @unittest.skipUnless(Path('data/processed/genkai-992954/177-before.json').is_file(), 'needs scan 177')
    def test_kabusu_requires_missing_body_character_and_ruby_evidence(self):
        from kokusho_etl.langextract.importer import prepare_import
        audit = json.loads(Path('config/extraction/genkai-178-join.json').read_bytes())
        run = json.loads(Path('docs/evidence/genkai-177-178-joined.json').read_bytes())
        pages = prepare_import(run['run_id'])['pages']
        old, = [o for o in json.loads(Path('data/processed/genkai-992954/177-before.json').read_bytes())
                if o['id']==audit['previous_id']]
        verify_legacy(old, pages, audit)
        fragments = audit['opening_fragments']
        for change in [dict(quote='二'), dict(context='蒂、二重ニシテ'), dict(xyxy=[0,0,1,1])]:
            changed = [dict(p, **change) if p['box']==370 else p for p in fragments]
            with self.assertRaises(ValueError):
                verify_legacy(old, pages, dict(audit, opening_fragments=changed))
        with self.assertRaises(ValueError):
            verify_legacy(old, pages, dict(audit, opening_fragments=fragments[:-1]))

    @unittest.skipUnless(ARCHIVE.with_name('362-before.json').is_file(), 'needs Genkai 362–363 scans')
    def test_sobiku_requires_head_mark_running_title_and_complete_tail(self):
        audit = json.loads(Path('config/extraction/genkai-363-join.json').read_bytes())
        old, = [o for o in json.loads(ARCHIVE.with_name('362-before.json').read_bytes())
                if o['id'] == audit['previous_id']]
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [362, 363]))
        verify_legacy(old, pages, audit)
        self.assertEqual('探リ知ラムガ爲ニ誘フ。「人ノ心ヲー」', pages[1]['raw_text'])
        mark, = audit['opening_fragments']
        for change in (dict(opening_fragments=[]), dict(opening_fragments=[dict(mark, quote='そ')]),
                       dict(opening_fragments=[dict(mark, box=364)]),
                       dict(opening_fragments=[dict(mark, xyxy=[743, 2110, 773, 2145])]),
                       dict(margin=[], trailing_margin=[]),
                       dict(missing_tail=dict(audit['missing_tail'], sha256=''))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify_legacy(old, pages, dict(audit, **change))

    def test_katadzuku_keeps_one_printed_number_and_two_senses(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, numbered_parts
        review=json.loads(READINGS.read_bytes())['169']
        opening=json.loads(Path('docs/evidence/genkai-168-section.json').read_bytes())['rows'][-1]
        before=opening['transcription']
        self.assertEqual(numbered_parts(before,['(一)亂レ'],review),
            (before,['亂レタルガ定マル。調フ。治マル。オチツク。整頓','嫁ク。ヨメイル。嫁']))
        for fragment in ['(一)','(二)亂レ','(一)亂レタ','(一)レ']:
            with self.assertRaises(ValueError):
                numbered_parts(before,[fragment],review)

    @unittest.skipUnless(Path('data/processed/genkai-992954/168-before.json').is_file(), 'needs NDL evidence')
    def test_katadzuku_rejects_loss_of_second_sense(self):
        from kokusho_etl.langextract.importer import prepare_import
        record=json.loads(Path('docs/evidence/genkai-168-169-joined.json').read_bytes())
        pages=prepare_import(record['run_id'])['pages']
        audit=record['audit']
        old,=[o for o in json.loads(Path('data/processed/genkai-992954/168-before.json').read_bytes())
              if o['id']==audit['previous_id']]
        verify_legacy(old,pages,audit)
        pages[0]['lineage']['expected_fields']['definition'].pop()
        with self.assertRaisesRegex(ValueError,'Changed numbered continuation'):
            verify_legacy(old,pages,audit)

    def test_kaku_first_three_senses_are_pinned(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, numbered_parts
        review=json.loads(READINGS.read_bytes())['161']
        opening=json.loads(Path('config/extraction/genkai-160-section.json').read_bytes())['groups'][-1][-1]
        senses=opening['fields']['definition']
        before,joined=numbered_parts(opening['quote'],senses,review)
        self.assertEqual(before,opening['quote'])
        self.assertEqual(len(joined),19)
        self.assertEqual(joined[:2],senses[:2])
        self.assertEqual(joined[2],senses[2]+review['numbered']['completion'])
        self.assertTrue(joined[3].startswith('注ギ撒ク。'))
        self.assertTrue(joined[-1].endswith('詞ヲー。呼ブ。'))
        for changed in [senses[1:],list(reversed(senses)),[*senses,'補足']]:
            with self.assertRaises(ValueError):
                numbered_parts(before,changed,review)
        with self.assertRaises(ValueError):
            numbered_parts(before,senses,dict(review,transcription=review['transcription'].replace('(四)','(三)')))

    def test_kaitei_only_second_sense_crosses_into_155(self):
        report=json.loads(Path('docs/evidence/genkai-154-155-joined.json').read_bytes())
        first,last=report['extraction']['fields']['definition']
        self.assertEqual(report['joined']['index_id'],'GENKAI:006229')
        self.assertEqual([first['text'],last['text']],['キザハシ。ハシゴ。','手引。(學術ナドニ)'])
        self.assertEqual([s['page'] for s in first['source_segments']],[154])
        self.assertEqual([(s['page'],s['raw_text']) for s in last['source_segments']],
                         [(154,'手引。(學'),(155,'術ナドニ)')])
        following=json.loads(Path('docs/evidence/genkai-155-section.json').read_bytes())['rows'][0]
        self.assertEqual(following['index_id'],report['joined']['following_id'])
        self.assertFalse(set(following['boxes']).intersection(report['audit']['boxes'][1]))

    def test_ohokishi_annotation_precedes_first_sense(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, numbered_parts
        entry=json.loads(Path('config/extraction/genkai-145-section.json').read_bytes())['groups'][-1][-1]
        review=json.loads(READINGS.read_bytes())['146']
        audit=review['numbered']
        initial,=entry['fields']['definition']
        self.assertEqual(numbered_parts(entry['quote'],[initial],review),
                         (audit['first_fragment'],['甚シキ嵩ニテアリ。「形ー」','甚ダ高シ。「聲ー」']))
        note=audit['annotation']
        for changed in (note.replace('多キ','大キ'),note.replace('多キ','多キ、'),note[:-1]):
            revised=dict(audit,annotation=changed,first_fragment=audit['first_fragment'].replace(note,changed))
            with self.assertRaises(ValueError):
                numbered_parts(entry['quote'],[initial],dict(review,numbered=revised))
        for changed in (initial.replace('(一)','(二)'),initial+'嵩',initial[:-1]):
            with self.assertRaises(ValueError):
                numbered_parts(entry['quote'].replace(initial,changed),[changed],review)

    def test_published_okoshigome_requires_the_same_opening_and_tail(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, check_published_prefix
        review=json.loads(READINGS.read_bytes())['140']
        pin=review['opening_publication']
        row=json.loads(Path('docs/evidence/genkai-139-section.json').read_bytes())['rows'][-1]
        text=row['transcription']
        slot=dict(index_id=row['index_id'],start=0,end=len(text),ocr_boxes=row['boxes'])
        prev=dict(page=139,raw_text=text,lineage=dict(slots=[slot]))
        carry=dict(text=pin['next_ocr'],ocr_ranges=[dict(box=1),dict(box=2)])
        page=dict(lineage=dict(image_sha256=pin['next_image_sha256'],leading_fragment=carry))
        check_published_prefix(prev,page,pin)
        for change in (dict(next_boxes=[1,2,3]),dict(next_ocr=review['transcription']),
                       dict(next_image_sha256='0'*64),dict(record_sha256='0'*64)):
            with self.assertRaises(ValueError):
                check_published_prefix(prev,page,{**pin,**change})

    def test_blank_headword_is_counted_only_as_a_failed_attempt(self):
        from kokusho_etl.langextract.joined_report import rejected_prediction
        report=json.loads(Path('docs/evidence/genkai-132-133-joined.json').read_bytes())
        rejected,=report['rejected_attempts']
        error,=rejected['errors']
        self.assertTrue(rejected_prediction(error))
        self.assertFalse(rejected_prediction(dict(error,reason='unknown')))
        self.assertFalse(rejected_prediction(dict(error,candidate={})))
        self.assertEqual(report['cumulative_usage']['successful_requests'],2)
        fields=report['extraction']['fields']
        self.assertEqual(fields['headword'][0]['text'],'うれ-ふ')
        self.assertEqual(len(fields['definition']),4)

    def test_new_scan_starts_at_second_sense(self):
        from kokusho_etl.langextract.genkai_continuation import numbered_parts
        path=Path('config/extraction/genkai-132-section.json')
        entry=json.loads(path.read_bytes())['groups'][-1][-1]
        initial,=entry['fields']['definition']
        opening='うれ-ふ(他動・規・二)(一)'+initial
        later=['歎キ思フ。シンパイニオモフ。アンジル。憂','悲ム。ナゲク。愁','病ム。患']
        tail='(二)'+later[0]+'(三)'+later[1]+'(四)'+later[2]
        audit=dict(first_fragment=opening,completion='',later_senses=later,
                   note='132コマ末の愁訴で第一義が終わる。133コマ冒頭は第二義。')
        def check(text, **changes):
            return numbered_parts(entry['quote'],[initial],
                                  dict(transcription=text,numbered={**audit,**changes}))
        self.assertEqual(check(tail),(opening,[initial,*later]))
        for text in (tail[3:],tail.replace('(二)','(三)'), '愁訴'+tail):
            with self.assertRaises(ValueError):
                check(text)
        with self.assertRaises(ValueError):
            check(' '+tail,completion=' ')


class RubyGeometry(unittest.TestCase):
    def test_fusu_requires_the_exact_nin_reading_and_main_column(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        regions = {354: [3312,3313,863,2816,895,2866], 356: [3328,3349,820,2441,881,2949]}
        ruby = dict(box=354, main_box=356, quote='ン', xyxy=[863,2816,895,2866])
        self.assertTrue(aligned_ruby(regions, regions, ruby))
        for change in (dict(main_box=None), dict(quote='ニ')):
            self.assertFalse(aligned_ruby(regions, regions, {**ruby, **change}))
        for box in regions:
            for i in range(6):
                shifted = deepcopy(regions)
                shifted[box][i] += 1
                self.assertFalse(aligned_ruby(shifted, shifted, ruby))

    def test_sakura_requires_exact_kanji_columns_and_ruby(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        for main, index, quote, small, body in (
                (281,277,'+',[812,2486,842,2522],[770,2332,823,2902]),
                (283,282,'苫',[751,2163,780,2217],[706,2123,762,2724])):
            regions={index:[0,1,*small], main:[2,20,*body]}
            ruby=dict(box=index,main_box=main,quote=quote)
            self.assertTrue(aligned_ruby(regions,regions,ruby))
            for changed in (dict(main_box=None),dict(quote='別')):
                self.assertFalse(aligned_ruby(regions,regions,{**ruby,**changed}))
            for i in regions:
                edited={**regions,i:[*regions[i][:-1],regions[i][-1]+1]}
                self.assertFalse(aligned_ruby(edited,edited,ruby))

    def test_kirikizu_requires_the_verified_ruby_and_body_column(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        regions={476:[0,4,719,2412,751,2506],478:[8,29,680,2306,730,2870]}
        ruby=dict(box=476,main_box=478,quote='キリキズ')
        self.assertTrue(aligned_ruby(regions,regions,ruby))
        for changed in (dict(main_box=None),dict(quote='キリキス')):
            self.assertFalse(aligned_ruby(regions,regions,{**ruby,**changed}))
        for i in regions:
            edited={**regions,i:[*regions[i][:-1],regions[i][-1]+1]}
            self.assertFalse(aligned_ruby(edited,edited,ruby))

    def test_single_kana_over_takasa_requires_pinned_anchor(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        regions={1:[3,4,4226,410,4255,464],2:[4,26,4178,410,4232,1043]}
        ruby=dict(box=1,main_box=2,quote='カ')
        self.assertTrue(aligned_ruby(regions,[1,2],ruby))
        for changed in (dict(main_box=None),dict(quote='嵩'),dict(quote='カサ')):
            self.assertFalse(aligned_ruby(regions,[1,2],{**ruby,**changed}))
        regions[1][3]+=1
        self.assertFalse(aligned_ruby(regions,[1,2],ruby))

    def test_shitabau_requires_pinned_ruby_on_each_side_of_page_break(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        for i,j,q,small,main in [
                (355,356,'v',[786,2224,815,2254],[746,2094,796,2485]),
                (1,3,'シタバヘ',[4022,870,4056,971],[3975,471,4036,1240])]:
            regions={i:[0,len(q),*small],j:[len(q),30,*main]}
            ruby=dict(box=i,main_box=j,quote=q)
            self.assertTrue(aligned_ruby(regions,regions,ruby))
            for changed in (dict(main_box=None),dict(quote='下延')):
                self.assertFalse(aligned_ruby(regions,regions,{**ruby,**changed}))
            for k in regions:
                edited={**regions,k:[*regions[k][:-1],regions[k][-1]+1]}
                self.assertFalse(aligned_ruby(edited,edited,ruby))

    def test_komeya_ruby_matches_only_the_last_gen(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        regions={322:[3075,3076,650,2864,685,2920],325:[3082,3098,608,2299,664,2920]}
        ruby=dict(box=322,main_box=325,quote='白')
        self.assertTrue(aligned_ruby(regions,regions,ruby))
        for changed in (dict(main_box=None),dict(quote='玄')):
            self.assertFalse(aligned_ruby(regions,regions,{**ruby,**changed}))
        for i in regions:
            edited={**regions,i:[*regions[i][:2],regions[i][2]+1,*regions[i][3:]]}
            self.assertFalse(aligned_ruby(edited,edited,ruby))

    def test_tougushi_ruby_preserves_ocr_misreading_and_ranges(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        regions={350:[3159,3163,734,2445,775,2545],354:[3171,3190,687,2260,756,2921]}
        ruby=dict(box=350,main_box=354,quote='スキグン')
        self.assertTrue(aligned_ruby(regions,regions,ruby))
        for changed in (dict(main_box=None),dict(quote='スキグシ')):
            self.assertFalse(aligned_ruby(regions,regions,{**ruby,**changed}))
        for box in regions:
            for pos in range(6):
                edited={i:r.copy() for i,r in regions.items()}
                edited[box][pos]+=1
                self.assertFalse(aligned_ruby(edited,edited,ruby))

    def test_kurau_dokoro_ruby_requires_both_inspected_rectangles(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        regions={1:[24,25,4027,1039,4059,1091],2:[25,47,3985,406,4040,1187]}
        ruby=dict(box=1,main_box=2,quote='x')
        self.assertTrue(aligned_ruby(regions,regions,ruby))
        for changed in (dict(main_box=None),dict(quote='職')):
            self.assertFalse(aligned_ruby(regions,regions,{**ruby,**changed}))
        for i in regions:
            edited={**regions,i:[*regions[i][:-1],regions[i][-1]+1]}
            self.assertFalse(aligned_ruby(edited,edited,ruby))

    def test_odd_width_rounding_requires_the_pinned_column_and_short_ruby(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        regions={404:[3202,3204,788,2506,818,2551],406:[3208,3230,743,2225,802,2843]}
        ruby=dict(box=404,main_box=406)
        self.assertTrue(aligned_ruby(regions,[406,404],ruby))
        self.assertFalse(aligned_ruby(regions,[406,404],dict(box=404)))
        for box in [[788,2506,819,2551],[803,2506,833,2551],
                    [788,2224,818,2300],[788,2225,818,2534]]:
            regions[404]=[3202,3204,*box]
            self.assertFalse(aligned_ruby(regions,[406,404],ruby))

    def test_rejected_responses_included_once_in_continuation_usage(self):
        report=json.loads(Path('docs/evidence/genkai-123-124-joined.json').read_bytes())
        rejected=report['rejected_attempts']
        self.assertEqual(len(rejected),2)
        self.assertEqual(len({r['run_id'] for r in [report,*rejected]}),3)
        for attempt in rejected:
            self.assertTrue(attempt['reason'])
            self.assertEqual({e['reason'] for e in attempt['errors']},{'continuation_mismatch'})
        for key,total in report['cumulative_usage'].items():
            self.assertEqual(total,sum(r['usage'][key] for r in [report,*rejected]))
        self.assertEqual(report['cumulative_usage']['successful_requests'],3)

    def test_slight_overhang_requires_the_pinned_adjacent_column(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        regions={387:[0,1,788,2129,817,2185],388:[1,2,742,2131,809,2926]}
        ruby=dict(box=387,main_box=388)
        self.assertTrue(aligned_ruby(regions,[387,388],ruby))
        self.assertFalse(aligned_ruby(regions,[387,388],dict(box=387)))
        self.assertFalse(aligned_ruby(regions,[387,388],dict(ruby,main_box=386)))
        for box in [[788,2128,817,2185],[810,2129,839,2185],[788,2129,817,2140]]:
            regions[387]=[0,1,*box]
            self.assertFalse(aligned_ruby(regions,[387,388],ruby))


@unittest.skipUnless(Path('data/processed/genkai-992954/124.jpg').is_file(), 'requires NDL scans')
class SingleSenseContinuation(unittest.TestCase):
    def test_verb_note_stays_out_of_gloss_and_both_examples_stay_in_it(self):
        profile=load_profile('genkai')
        raw=source_pages(profile,[123,124])
        prompt,pages=prepare_joined(profile,raw)
        prior,original=prepare_joined(profile,raw,version='genkai-joined-123-124-1')
        self.assertEqual([p['raw_text'] for p in pages],[p['raw_text'] for p in original])
        self.assertNotIn('annotations',original[0]['lineage']['expected_fields'])
        self.assertEqual([e['page'] for e in prompt['examples']],[112])
        self.assertNotIn('打タルノ轉カ',str(prompt['examples'])+prompt['prompt'])
        fields=pages[0]['lineage']['expected_fields']
        self.assertEqual(fields['headword'],['う-つ'])
        self.assertEqual(fields['annotations'],['〔打タルノ轉カ〕'])
        gloss,=fields['definition']
        self.assertNotIn('打タル',gloss)
        self.assertIn('ムケニ、ウテテゾ',gloss)
        self.assertTrue(gloss.endswith('カナシキ」所壓'))
        self.assertNotIn('ウツロナル',gloss)
        self.assertEqual(original[0]['lineage']['expected_fields']['definition'],[fields['annotations'][0]+gloss])


@unittest.skipUnless(ARCHIVE.is_file(), 'needs Genkai 115/116 and pre-publication snapshot')
class GenkaiContinuation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile=load_profile('genkai')
        cls.raw=source_pages(cls.profile,[115,116])
        _,cls.pages=prepare_joined(cls.profile,cls.raw)
        cls.review=json.loads(Path('config/extraction/genkai-116-join.json').read_bytes())
        cls.old,=[o for o in json.loads(ARCHIVE.read_bytes()) if o['id']==cls.review['previous_id']]

    def test_nonadjacent_or_unconfirmed(self):
        for pair in ([self.raw[0]]*2,[{'page':114},self.raw[0]]):
            with self.assertRaises(ValueError):
                prepare_joined(self.profile,pair)

    def test_exact_source_offsets(self):
        window,=windows(self.pages,200,12)
        pages={p['id']:p for p in self.pages}
        text=window['text']
        start=text.index('天然')
        result=source_spans(start,len(text),window,pages)
        self.assertEqual([(s['page'],s['char_start'],s['char_end']) for s in result],[(115,11,26),(116,0,12)])
        self.assertEqual(''.join(s['raw_text'] for s in result),text[start:])
        entry=dict(start=0,end=len(text),raw_text=text,source_segments=source_spans(0,len(text),window,pages),fields={})
        for key,values in self.pages[0]['lineage']['expected_fields'].items():
            for v in values:
                lo=text.index(v)
                entry['fields'].setdefault(key,[]).append(dict(text=v,source_segments=source_spans(lo,lo+len(v),window,pages)))
        check_joined(entry,self.pages)
        entry['fields']['definition'][0]['source_segments'].pop()
        with self.assertRaisesRegex(ValueError,'quote_mismatch'):
            check_joined(entry,self.pages)

    def test_legacy_quote_has_no_unaccounted_boxes(self):
        verify_legacy(self.old,self.pages,self.review)
        old=deepcopy(self.old)
        old['senses'][0]['citations'].pop()
        with self.assertRaisesRegex(ValueError,'Changed previous'):
            verify_legacy(old,self.pages,self.review)
        with self.assertRaisesRegex(ValueError,'citation mismatch'):
            verify_legacy(old,self.pages,dict(self.review,previous_sha256=digest(canonical(old))))
        with self.assertRaises(ValueError):
            verify_legacy(self.old,self.pages,dict(self.review,following_boxes=[3,4,5]))

    @unittest.skipUnless(ARCHIVE.with_name('117-before.json').is_file(), 'needs 117 snapshot')
    def test_unindexed_donor_excludes_only_inspected_ruby(self):
        _, pages = prepare_joined(self.profile, source_pages(self.profile,[116,117]))
        audit = json.loads(Path('config/extraction/genkai-117-join.json').read_bytes())
        old, = [r for r in json.loads(ARCHIVE.with_name('117-before.json').read_bytes())
                if r['id']==audit['previous_id']]
        verify_legacy(old,pages,audit)
        for change in [dict(redirect_unindexed=False), dict(additional_ruby=[]),
                       dict(additional_ruby=[dict(audit['additional_ruby'][0],box=2)])]:
            with self.assertRaises(ValueError):
                verify_legacy(old,pages,{**audit,**change})


@unittest.skipUnless(ARCHIVE.with_name('120-before.json').is_file(), 'needs Genkai 119/120 snapshot')
class NumberedContinuation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        profile = load_profile('genkai')
        _, cls.pages = prepare_joined(profile, source_pages(profile, [119, 120]))
        cls.audit = json.loads(Path('config/extraction/genkai-120-join.json').read_bytes())
        cls.old, = [r for r in json.loads(ARCHIVE.with_name('120-before.json').read_bytes())
                    if r['id'] == cls.audit['previous_id']]

    def test_different_sources_for_each_definition(self):
        window, = windows(self.pages, 300, 12)
        pages = {p['id']:p for p in self.pages}
        text = window['text']
        first, second = self.pages[0]['lineage']['expected_fields']['definition']
        self.assertTrue(text.endswith('(一)'+first+'(二)'+second))
        for definition, expected in [(first, [119,120]), (second, [120])]:
            start = text.index(definition)
            spans = source_spans(start,start+len(definition),window,pages)
            self.assertEqual([s['page'] for s in spans], expected)
            self.assertEqual(''.join(s['raw_text'] for s in spans), definition)

    def test_numbering_cannot_move_or_create_text(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, numbered_parts
        review = json.loads(READINGS.read_bytes())['120']
        audit = review['numbered']
        before, initial = audit['first_fragment'].split('(一)')
        for changes in [dict(completion=audit['completion'][:-1]), dict(later_senses=[]),
                        dict(first_fragment=audit['first_fragment'].replace('(一)','(二)')),
                        dict(later_senses=[audit['later_senses'][0]+'〓'])]:
            with self.assertRaises(ValueError):
                numbered_parts(before+initial, [initial], dict(review, numbered={**audit, **changes}))

    def test_validate_second_copy_and_protect_drafts(self):
        verify_legacy(self.old,self.pages,self.audit)
        for change in ('citation','draft'):
            old = deepcopy(self.old)
            if change == 'citation':
                old['senses'][1]['citations'].pop()
            else:
                old['senses'][1]['definition_modern'] = '牛黄の別名。'
            with self.assertRaises(ValueError):
                verify_legacy(old,self.pages,dict(self.audit,previous_sha256=digest(canonical(old))))
        with self.assertRaises(ValueError):
            verify_legacy(self.old,self.pages,dict(self.audit,previous_sense_count=1))


@unittest.skipUnless(ARCHIVE.with_name('464-before.json').is_file(), 'needs Genkai 464/465 scans')
class MergedLastSense(unittest.TestCase):
    def test_nushi_fourth_sense_requires_the_number_and_the_full_old_tail(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [464, 465]))
        audit = json.loads(Path('config/extraction/genkai-465-join.json').read_bytes())
        old, = [r for r in json.loads(ARCHIVE.with_name('464-before.json').read_bytes())
                if r['id'] == audit['previous_id']]
        self.assertEqual(len(old['senses']), 3)
        meanings = pages[0]['lineage']['expected_fields']['definition']
        self.assertEqual(len(meanings), 4)
        self.assertTrue(pages[0]['raw_text'].endswith('主人(四)'))
        self.assertEqual(meanings[3], pages[1]['raw_text'])
        verify_legacy(old, pages, audit)
        for key, value in [('quote','三'), ('box',349), ('xyxy',[0,0,1,1])]:
            changed = deepcopy(audit)
            changed['unparsed_marker'][key] = value
            with self.assertRaises(ValueError):
                verify_legacy(old, pages, changed)
        for key in ('definition_original','citations'):
            changed = deepcopy(old)
            changed['senses'][-1][key] = changed['senses'][-1][key][:-1]
            with self.assertRaises(ValueError):
                verify_legacy(changed, pages, dict(audit, previous_sha256=digest(canonical(changed))))


@unittest.skipUnless(ARCHIVE.with_name('160-before.json').is_file(), 'needs Genkai 160/161 scans')
class ExtendedNumberedEntry(unittest.TestCase):
    def test_three_legacy_senses_do_not_license_an_arbitrary_tail(self):
        profile=load_profile('genkai')
        _,pages=prepare_joined(profile,source_pages(profile,[160,161]))
        audit=json.loads(Path('config/extraction/genkai-161-join.json').read_bytes())
        old,=[r for r in json.loads(ARCHIVE.with_name('160-before.json').read_bytes())
              if r['id']==audit['previous_id']]
        verify_legacy(old,pages,audit)
        changed=deepcopy(pages)
        changed[0]['lineage']['expected_fields']['definition'].pop()
        with self.assertRaises(ValueError):
            verify_legacy(old,changed,audit)
        wrong=deepcopy(audit)
        wrong['opening_ruby'][0]['main_box']=292
        with self.assertRaises(ValueError):
            verify_legacy(old,pages,wrong)


@unittest.skipUnless(ARCHIVE.with_name('216-before.json').is_file(), 'needs Genkai 215/216 scans')
class IndexedTruncatedEntry(unittest.TestCase):
    @unittest.skipUnless(ARCHIVE.with_name('399-before.json').is_file(), 'needs NDL evidence')
    def test_indexed_chawan_requires_both_numbered_senses(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [399, 400]))
        audit = json.loads(Path('config/extraction/genkai-400-join.json').read_bytes())
        old, = [r for r in json.loads(ARCHIVE.with_name('399-before.json').read_bytes())
                if r['id'] == audit['previous_id']]
        self.assertEqual(old['headword_index']['entry_id'], 'GENKAI:023868')
        verify_legacy(old, pages, audit)
        senses = pages[0]['lineage']['expected_fields']['definition']
        self.assertTrue(senses[0].endswith('茶漬ーナドイフ。'))
        self.assertEqual(senses[1], '古クハ、泛ク磁器ヲモイヒ、茶碗ノ枕ナドイヘリ。')
        for changed in [senses[:1], senses[::-1], [senses[0], senses[1][1:]]]:
            altered = deepcopy(pages)
            altered[0]['lineage']['expected_fields']['definition'] = changed
            with self.assertRaises(ValueError):
                verify_legacy(old, altered, audit)
        for i in (0, 1):
            altered = deepcopy(pages)
            altered[i]['raw_text'] = altered[i]['raw_text'][:-1]
            with self.assertRaises(ValueError):
                verify_legacy(old, altered, audit)

    def test_gumi_keeps_indexed_opening_ruby_and_verified_tail(self):
        profile = load_profile('genkai')
        _, pages = prepare_joined(profile, source_pages(profile, [215, 216]))
        audit = json.loads(Path('config/extraction/genkai-216-join.json').read_bytes())
        old, = [r for r in json.loads(ARCHIVE.with_name('215-before.json').read_bytes())
                if r['id'] == audit['previous_id']]
        opening, tail = pages
        self.assertEqual(old['headword_index']['entry_id'], 'GENKAI:010628')
        self.assertTrue(opening['raw_text'].endswith('葉ハ互生シ、'))
        self.assertTrue(tail['raw_text'].startswith('いたびニ似テ'))
        self.assertTrue(tail['raw_text'].endswith('各條ニ注ス。'))
        verify_legacy(old, pages, audit)
        for update in (dict(redirect_unindexed=True), dict(trailing_margin=[]),
                       dict(opening_ruby=audit['opening_ruby'][:1]),
                       dict(missing_tail=dict(audit['missing_tail'], page=217))):
            with self.subTest(update=update), self.assertRaises(ValueError):
                verify_legacy(old, pages, {**audit, **update})
        for i in (0, 1):
            changed = deepcopy(pages)
            changed[i]['raw_text'] = changed[i]['raw_text'][:-1]
            with self.assertRaisesRegex(ValueError, 'indexed continuation'):
                verify_legacy(old, changed, audit)
        changed = deepcopy(old)
        changed['headword_index']['definition_status'] = 'unlinked'
        with self.assertRaisesRegex(ValueError, 'indexed continuation'):
            verify_legacy(changed, pages, dict(audit, previous_sha256=digest(canonical(changed))))


@unittest.skipUnless(ARCHIVE.with_name('126-before.json').is_file(), 'needs Genkai 125/126 scans')
class TruncatedNumberedEntry(unittest.TestCase):
    def test_only_final_sense_extends_and_both_legacy_citations_must_match(self):
        profile=load_profile('genkai')
        _,pages=prepare_joined(profile,source_pages(profile,[125,126]))
        audit=json.loads(Path('config/extraction/genkai-126-join.json').read_bytes())
        old,=[r for r in json.loads(ARCHIVE.with_name('125-before.json').read_bytes())
              if r['id']==audit['previous_id']]
        self.assertEqual(pages[0]['lineage']['expected_fields']['definition'],
                         ['親シマズ。オロソカニナス。','親シムヲ好マズ。忌ミキラフ。ツレナクスル。ウトンズ。'])
        verify_legacy(old,pages,audit)
        for i in range(2):
            changed=deepcopy(old)
            changed['senses'][i]['citations'].pop()
            with self.assertRaisesRegex(ValueError,'citation mismatch'):
                verify_legacy(changed,pages,dict(audit,previous_sha256=digest(canonical(changed))))


@unittest.skipUnless(ARCHIVE.with_name('125-before.json').is_file(), 'needs Genkai 124/125 scans')
class TruncatedWithMargin(unittest.TestCase):
    def test_verify_running_title_before_extending_definition(self):
        profile=load_profile('genkai')
        _,pages=prepare_joined(profile,source_pages(profile,[124,125]))
        audit=json.loads(Path('config/extraction/genkai-125-join.json').read_bytes())
        old,=[r for r in json.loads(ARCHIVE.with_name('124-before.json').read_bytes())
              if r['id']==audit['previous_id']]
        self.assertTrue(old['original_text'].endswith('うつま'))
        self.assertEqual(''.join(p['raw_text'] for p in pages),'うづま-る(自動・規・一)【埋】うづもるニ同ジ。')
        verify_legacy(old,pages,audit)
        proof,=audit['trailing_margin']
        for update in [dict(trailing_margin=[]),dict(trailing_margin=[dict(proof,quote='うづま')]),
                       dict(trailing_margin=[dict(proof,xyxy=[0,0,0,0])]),dict(margin=[246]),
                       dict(margin=[],trailing_margin=[])]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                verify_legacy(old,pages,{**audit,**update})


@unittest.skipUnless(ARCHIVE.with_name('120-before.json').is_file(), 'needs Genkai 120/121 snapshot')
class TruncatedContinuation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        profile = load_profile('genkai')
        _, cls.pages = prepare_joined(profile, source_pages(profile, [120,121]))
        cls.audit = json.loads(Path('config/extraction/genkai-121-join.json').read_bytes())
        cls.old, = [r for r in json.loads(ARCHIVE.with_name('120-before.json').read_bytes())
                    if r['id'] == cls.audit['previous_id']]

    def test_missing_tail_requires_both_image_fragments(self):
        verify_legacy(self.old,self.pages,self.audit)
        opening, tail = self.pages
        self.assertEqual(opening['lineage']['expected_fields']['reading'], ['うす-の-き'])
        self.assertTrue(opening['raw_text'].endswith('葉ハ卵'))
        self.assertTrue(tail['raw_text'].startswith('圓ニテ'))
        self.assertTrue(tail['raw_text'].endswith('ウスノミ。'))
        self.assertNotIn('うすのみ(名)',tail['raw_text'])
        unsigned = dict(self.audit)
        del unsigned['missing_tail']
        with self.assertRaisesRegex(ValueError,'citation mismatch'):
            verify_legacy(self.old,self.pages,unsigned)
        for update in (dict(missing_tail=dict(self.audit['missing_tail'],page=122)),
                       dict(missing_tail=dict(self.audit['missing_tail'],sha256='')),
                       dict(following_boxes=[7]),dict(additional_ruby=[{'box':2}])):
            with self.assertRaises(ValueError):
                verify_legacy(self.old,self.pages,{**self.audit,**update})

    def test_changed_legacy_text_even_if_repinned(self):
        old = dict(self.old,original_text=self.old['original_text'][:-1])
        with self.assertRaisesRegex(ValueError,'extension'):
            verify_legacy(old,self.pages,dict(self.audit,previous_sha256=digest(canonical(old))))

    def test_dividers_cannot_supply_a_reading(self):
        from kokusho_etl.langextract.genkai_continuation import opening_reading, READINGS
        review = json.loads(READINGS.read_bytes())['121']
        for altered in ['うす-の-ぎ','うす--のき','うすのき','うす-の-き-']:
            invalid = dict(review,reading_dividers=dict(review['reading_dividers'],printed=altered))
            with self.assertRaisesRegex(ValueError,'Changed kana'):
                opening_reading(self.old['original_text'],dict(reading=['うすのき']),invalid)


class UnlinkedContinuation(unittest.TestCase):
    @unittest.skipUnless(Path('data/processed/genkai-992954/106-before.json').is_file(),'needs 106 snapshot')
    def test_annotation_and_senses_on_different_scans(self):
        from kokusho_etl.langextract.recovery import window_profile
        profile=load_profile('genkai')
        raw=source_pages(profile,[106,107])
        active,pages=prepare_joined(profile,raw)
        effective=window_profile(dict(profile=active),dict(text=''.join(p['raw_text'] for p in pages)))
        self.assertEqual(active['version'],'genkai-joined-106-107-5')
        self.assertIn('reading',effective['required_fields'])
        self.assertIn('いや',effective['examples'][0]['text'])
        fields=pages[0]['lineage']['expected_fields']
        self.assertEqual(fields['annotations'],['〔心、痛ハシノ轉〕'])
        self.assertEqual('(二)'.join(fields['definition']),pages[1]['raw_text'])
        audit=json.loads(Path('config/extraction/genkai-107-join.json').read_bytes())
        old,=[r for r in json.loads(Path('data/processed/genkai-992954/106-before.json').read_bytes())
              if r['id']==audit['previous_id']]
        verify_legacy(old,pages,audit)
        for ruby in [[],[dict(audit['opening_ruby'][0],quote='イタ')]]:
            with self.assertRaises(ValueError):
                verify_legacy(old,pages,dict(audit,opening_ruby=ruby))
        with self.assertRaisesRegex(ValueError,'Unknown continuation profile'):
            prepare_joined(profile,raw,version='genkai-joined-106-107-6')

    def test_unlinked_ichikura_requires_exact_index_and_unoccupied_target(self):
        from kokusho_etl.langextract.genkai_continuation import check_empty_index
        audit=json.loads(Path('config/extraction/genkai-102-join.json').read_bytes())
        ref=json.loads(Path('docs/evidence/genkai-102-section.json').read_bytes())['continuation']
        target=dict(id=audit['index_only_id'],headword_index=dict(definition_status='unlinked'),senses=[])
        check_empty_index(target,ref,audit)
        for change in [dict(senses=[{}]),dict(id=''),dict(headword_index=dict(definition_status='linked_ocr'))]:
            with self.assertRaises(ValueError):
                check_empty_index({**target,**change},ref,audit)
        for change in [dict(boxes=audit['boxes'][:1]),dict(redirect_unindexed=True),dict(previous_id=target['id'])]:
            with self.assertRaises(ValueError):
                check_empty_index(target,ref,{**audit,**change})
