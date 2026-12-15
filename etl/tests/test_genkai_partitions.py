import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from kokusho_etl.langextract.genkai_reconciliation import finalize_partitions,partition_member
from kokusho_etl.langextract.genkai_reconciliation import finalize_transfers,transferred_box
from kokusho_etl.langextract.publication import check_replay
from kokusho_etl.langextract.recovery import slot_windows
from kokusho_etl.langextract.genkai_binding import disambiguate_partitions, pair_namesakes
from kokusho_etl.storage import canonical,digest


class HomonymTests(unittest.TestCase):
    @unittest.skipUnless(Path('data/processed/genkai-992954/536-before.json').is_file(), 'needs Genkai 536')
    def test_hewo_excludes_the_kana_heading_and_preserves_the_unread_example(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import _held_interval
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [536]))
        old, = [o for o in json.loads(Path('data/processed/genkai-992954/536-before.json').read_bytes())
                if o['id'] == '350816924729520438']
        group = json.loads(Path('config/extraction/genkai-536-partitions.json').read_bytes())['groups'][old['id']]
        ref = page['lineage']
        positions = [37,39,40]
        self.assertEqual(_held_interval(page, old, group, positions),
                         {tuple(ref['ocr_regions'][i][:2]) for i in (314,315,316)})
        self.assertIsNone(_held_interval(page, old, group, [37,38,39,40]))
        self.assertIsNone(_held_interval(page, old, dict(group,margin=[]), positions))
        self.assertIsNone(_held_interval(page, old, dict(group,held_interval={}), positions))
        ref['excluded'].remove(313)
        self.assertIsNone(_held_interval(page, old, group, positions))

    @unittest.skipUnless(Path('data/processed/genkai-992954/534-before.json').is_file(), 'needs Genkai 534')
    def test_henami_keeps_only_the_ruby_of_the_held_entry_outside_the_pair(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import _held_interval
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [534]))
        old, = [o for o in json.loads(Path('data/processed/genkai-992954/534-before.json').read_bytes())
                if o['id'] == '511329182584803181']
        group = json.loads(Path('config/extraction/genkai-534-partitions.json').read_bytes())['groups'][old['id']]
        ref = page['lineage']
        positions = [37,38]
        self.assertEqual(_held_interval(page, old, group, positions), {tuple(ref['ocr_regions'][179][:2])})
        self.assertIsNone(_held_interval(page, old, group, [37,38,39]))
        self.assertIsNone(_held_interval(page, old, dict(group,held_interval={}), positions))
        ref['slots'][37]['category'] = '左頁上段'
        self.assertIsNone(_held_interval(page, old, group, positions))
        ref['slots'][37]['category'] = '右頁下段'
        old['senses'][0]['citations'].pop()
        self.assertIsNone(_held_interval(page, old, group, positions))

    @unittest.skipUnless(Path('data/processed/genkai-992954/531-before.json').is_file(), 'needs Genkai 531')
    def test_furiwakegami_excludes_the_entire_held_second_heading(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import _held_interval
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [531]))
        old, = [o for o in json.loads(Path('data/processed/genkai-992954/531-before.json').read_bytes())
                if o['id'] == '454338642195731893']
        group = json.loads(Path('config/extraction/genkai-531-partitions.json').read_bytes())['groups'][old['id']]
        regions = page['lineage']['ocr_regions']
        self.assertEqual(_held_interval(page, old, group, [0]),
                         {tuple(regions[i][:2]) for i in range(4,10)})
        self.assertIsNone(_held_interval(page, old, group, [0,1]))
        changed = copy.deepcopy(group)
        changed['held_interval']['boxes'].pop(0)
        self.assertIsNone(_held_interval(page, old, changed, [0]))
        old['senses'][0]['citations'].pop()
        self.assertIsNone(_held_interval(page, old, group, [0]))

    @unittest.skipUnless(Path('data/processed/genkai-992954/525-before.json').is_file(), 'needs Genkai 525')
    def test_fuji_retains_the_next_heading_and_checks_both_copies(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import _held_interval
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [525]))
        old, = [o for o in json.loads(Path('data/processed/genkai-992954/525-before.json').read_bytes())
                if o['id'] == '755507801449534270']
        group = json.loads(Path('config/extraction/genkai-525-partitions.json').read_bytes())['groups'][old['id']]
        regions = page['lineage']['ocr_regions']
        self.assertEqual(_held_interval(page, old, group, [37]),
                         {tuple(regions[i][:2]) for i in range(190,195)})
        self.assertIsNone(_held_interval(page, old, group, [37,38]))
        self.assertIsNone(_held_interval(page, old, dict(group, additional_boxes=[]), [37]))
        for i in (0,1):
            altered = copy.deepcopy(old)
            altered['senses'][i]['citations'].pop()
            self.assertIsNone(_held_interval(page, altered, group, [37]))

    @unittest.skipUnless(Path('data/processed/genkai-992954/485-before.json').is_file(), 'needs Genkai 485')
    def test_hadagi_does_not_inherit_hataku_or_its_duplicate_ocr(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import _held_interval
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [485]))
        old, = [o for o in json.loads(Path('data/processed/genkai-992954/485-before.json').read_bytes())
                if o['id'] == '581971643697861986']
        group = json.loads(Path('config/extraction/genkai-485-partitions.json').read_bytes())['groups'][old['id']]
        regions = page['lineage']['ocr_regions']
        self.assertEqual(_held_interval(page, old, group, [12]),
                         {tuple(regions[i][:2]) for i in (57,58,59,60,166,61)})
        self.assertIsNone(_held_interval(page, old, group, [12,13]))
        self.assertIsNone(_held_interval(page, old, dict(group, held_interval={}), [12]))
        old['senses'][0]['citations'].pop(-2)
        self.assertIsNone(_held_interval(page, old, group, [12]))

    @unittest.skipUnless(Path('data/processed/genkai-992954/477-before.json').is_file(), 'needs Genkai 477')
    def test_boushu_merge_keeps_last_column_on_hold(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import _held_interval
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [477]))
        old, = [o for o in json.loads(Path('data/processed/genkai-992954/477-before.json').read_bytes())
                if o['id'] == '1006681423023787857']
        group = json.loads(Path('config/extraction/genkai-477-partitions.json').read_bytes())['groups'][old['id']]
        regions = page['lineage']['ocr_regions']
        self.assertEqual(_held_interval(page, old, group, [26,27]),
                         {tuple(regions[i][:2]) for i in range(139,143)})
        for changed in ([26], [26,28], [26,27,28]):
            self.assertIsNone(_held_interval(page, old, group, changed))
        self.assertIsNone(_held_interval(page, old, dict(group, additional_boxes=[]), [26,27]))
        page['lineage']['slots'][28]['ocr_boxes'].pop()
        self.assertIsNone(_held_interval(page, old, group, [26,27]))

    @unittest.skipUnless(Path('data/processed/genkai-992954/474-before.json').is_file(), 'needs Genkai 474')
    def test_noro_excludes_only_the_pinned_following_column(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import _held_interval
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [474]))
        old, = [o for o in json.loads(Path('data/processed/genkai-992954/474-before.json').read_bytes())
                if o['id'] == '504549608465026052']
        group = json.loads(Path('config/extraction/genkai-474-partitions.json').read_bytes())['groups'][old['id']]
        regions = page['lineage']['ocr_regions']
        self.assertEqual(_held_interval(page, old, group, [18]),
                         {tuple(regions[i][:2]) for i in [100,101,102,108,110]})
        self.assertIsNone(_held_interval(page, old, group, [18,19]))
        self.assertIsNone(_held_interval(page, old, dict(group,margin=[{}]), [18]))
        self.assertIsNone(_held_interval(page, dict(old, reading='のろし'), group, [18]))
        old['senses'][0]['citations'].pop()
        self.assertIsNone(_held_interval(page, old, group, [18]))

    @unittest.skipUnless(Path('data/processed/genkai-992954/470-before.json').is_file(), 'needs Genkai 470')
    def test_no_keeps_the_held_column_out_of_both_particles(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import _held_interval
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [470]))
        old, = [row for row in json.loads(Path('data/processed/genkai-992954/470-before.json').read_bytes())
                if row['id'] == '91002505960070986']
        spec = json.loads(Path('config/extraction/genkai-470-partitions.json').read_bytes())
        group = spec['groups'][old['id']]
        ref = page['lineage']
        positions = [40,42,43]
        self.assertEqual(_held_interval(page, old, group, positions),
                         {tuple(ref['ocr_regions'][i][:2]) for i in (314,315)})
        for field in ('hold','range','margin','position','citation','pin'):
            test, prior, pin, order = copy.deepcopy((page,old,group,positions))
            slot = test['lineage']['slots'][41]
            if field == 'hold':
                slot['hold'] = ''
            elif field == 'range':
                slot['ocr_ranges'][0]['char_end'] += 1
            elif field == 'margin':
                pin['margin'][0]['box'] = 316
            elif field == 'position':
                order[1] = 41
            elif field == 'citation':
                prior['senses'][0]['citations'].pop(2)
            else:
                pin['held_interval']['index_id'] = 'GENKAI:028590'
            with self.subTest(field=field):
                self.assertIsNone(_held_interval(test,prior,pin,order))

    @unittest.skipUnless(Path("data/processed/genkai-992954/438-before.json").is_file(), "needs Genkai 438")
    def test_toiya_column_requires_both_original_citation_sequences(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, split_tier_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [438]))
        ref = page['lineage']
        spec = review_spec(438)
        move, = spec['transfers']
        rows = json.loads(Path('data/processed/genkai-992954/438-before.json').read_bytes())
        for donor, identity in [(True, '254080564241429331'), (False, '449759605893130560')]:
            old, = [r for r in rows if r['id'] == identity]
            self.assertTrue(split_tier_transfer(spec, ref, move, old, donor=donor))
            for wrong in [dict(move, box=179), dict(move, recipient_part='GENKAI:026431')]:
                self.assertFalse(split_tier_transfer(spec, ref, wrong, old, donor=donor))
            old['senses'][0]['citations'].reverse()
            self.assertFalse(split_tier_transfer(spec, ref, move, old, donor=donor))

    def test_tate_pair_must_account_for_third_ocr_homonym(self):
        spec = json.loads(Path('config/extraction/genkai-380-reconciliation.json').read_bytes())
        pair = spec['ordered_pairs']['GENKAI:022562']
        fish, sack, other = [spec['checks'][f'GENKAI:0225{i}'] for i in (62, 63, 60)]
        for own, sibling in ((fish, sack), (sack, fish)):
            ids = [other['previous_id'], sibling['previous_id']]
            self.assertEqual(pair_namesakes(pair, own, ids), ids[:1])
            self.assertIsNone(pair_namesakes(pair, own, ids[1:]))
            self.assertIsNone(pair_namesakes(pair, own, ids + ['unknown']))
            self.assertIsNone(pair_namesakes(pair, dict(own, transfer={}), ids))

    @unittest.skipUnless(Path("data/processed/genkai-992954/376-before.json").is_file(), "needs Genkai 376")
    def test_takenoko_recovers_spring_gloss_from_dako(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, tier_end_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [376]))
        ref = page['lineage']
        spec = review_spec(376)
        move, = spec['transfers']
        rows = json.loads(Path('data/processed/genkai-992954/376-before.json').read_bytes())
        for key in ('GENKAI:022286', 'GENKAI:022264'):
            old, = [r for r in rows if r['id'] == spec['checks'][key]['previous_id']]
            self.assertTrue(tier_end_transfer(spec, ref, move, key, old))
            self.assertFalse(tier_end_transfer(spec, ref, dict(move, box=169), key, old))
            self.assertFalse(tier_end_transfer(spec, ref, dict(move, tier_end=289), key, old))
            old['senses'][0]['citations'].pop()
            self.assertFalse(tier_end_transfer(spec, ref, move, key, old))

    @unittest.skipUnless(Path("data/processed/genkai-992954/375-before.json").is_file(), "needs Genkai 375")
    def test_taku_requires_both_columns_and_all_three_citations(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, tier_end_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [375]))
        ref = page['lineage']
        spec = review_spec(375)
        move, = spec['transfers']
        rows = json.loads(Path('data/processed/genkai-992954/375-before.json').read_bytes())
        for key in ('GENKAI:022208', 'GENKAI:022184'):
            old, = [r for r in rows if r['id'] == spec['checks'][key]['previous_id']]
            self.assertTrue(tier_end_transfer(spec, ref, move, key, old))
            self.assertFalse(tier_end_transfer(spec, ref, dict(move, companions=[]), key, old))
            old['senses'][-1]['citations'].pop()
            self.assertFalse(tier_end_transfer(spec, ref, move, key, old))

    @unittest.skipUnless(Path('data/processed/genkai-992954/343.jpg').is_file(), 'needs Genkai 343')
    def test_suriusu_keeps_husking_column_separate_from_suru(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, split_tier_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [343]))
        ref = page['lineage']
        spec = review_spec(343)
        move, = [m for m in spec['transfers'] if 'recipient_parts' in m]
        for donor, key, count, boxes in [
            (True, '1125895364589679490', 1, [*range(161,169),52,*range(173,180)]),
            (False, '73982367393794578', 1, [44,45,46,50,51,53,54,56]),
        ]:
            cited = [dict(span_start=ref['ocr_regions'][i][0], span_end=ref['ocr_regions'][i][1]) for i in boxes]
            old = dict(id=key, senses=[dict(citations=cited.copy()) for _ in range(count)])
            self.assertTrue(split_tier_transfer(spec, ref, move, old, donor=donor))
            self.assertFalse(split_tier_transfer(spec, ref, dict(move, box=53), old, donor=donor))
            wrong = dict(move, recipient_part='GENKAI:019716')
            self.assertFalse(split_tier_transfer(spec, ref, wrong, old, donor=donor))
            old['senses'][-1]['citations'].reverse()
            self.assertFalse(split_tier_transfer(spec, ref, move, old, donor=donor))

    @unittest.skipUnless(Path('data/processed/genkai-992954/342.jpg').is_file(), 'needs Genkai 342')
    def test_sumu_fourth_sense_is_separate_from_sumera(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, split_tier_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [342]))
        ref = page['lineage']
        spec = review_spec(342)
        move, = [m for m in spec['transfers'] if 'recipient_parts' in m]
        for donor, key, count, boxes in [
            (True, '460127179376770552', 1, [296,297,298,299,301,302,176,178]),
            (False, '619669185219069848', 5, [160,161,162,163,164,166,167,168,170,171,172,173,174,56,57,179,180]),
        ]:
            cited = [dict(span_start=ref['ocr_regions'][i][0], span_end=ref['ocr_regions'][i][1]) for i in boxes]
            old = dict(id=key, senses=[dict(citations=cited.copy()) for _ in range(count)])
            self.assertTrue(split_tier_transfer(spec, ref, move, old, donor=donor))
            self.assertFalse(split_tier_transfer(spec, ref, dict(move, companions=[]), old, donor=donor))
            wrong = dict(move, recipient_part='GENKAI:019629')
            self.assertFalse(split_tier_transfer(spec, ref, wrong, old, donor=donor))
            old['senses'][-1]['citations'].reverse()
            self.assertFalse(split_tier_transfer(spec, ref, move, old, donor=donor))

    @unittest.skipUnless(Path('data/processed/genkai-992954/341.jpg').is_file(), 'needs Genkai 341')
    def test_subomu_ends_before_the_continuation_of_sumau(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, split_tier_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [341]))
        ref = page['lineage']
        spec = review_spec(341)
        move, = [m for m in spec['transfers'] if 'recipient_parts' in m]
        for donor, key, count, boxes in [
            (True, '985574766747227410', 3, [271,272,273,275,276,277,278,120,121,180,181,182,183,184,186,187]),
            (False, '510019039375648792', 1, [115,116,117,119]),
        ]:
            cited = [dict(span_start=ref['ocr_regions'][i][0], span_end=ref['ocr_regions'][i][1]) for i in boxes]
            old = dict(id=key, senses=[dict(citations=cited.copy()) for _ in range(count)])
            self.assertTrue(split_tier_transfer(spec, ref, move, old, donor=donor))
            self.assertFalse(split_tier_transfer(spec, ref, dict(move, companions=[]), old, donor=donor))
            old['senses'][-1]['citations'].reverse()
            self.assertFalse(split_tier_transfer(spec, ref, move, old, donor=donor))

    @unittest.skipUnless(Path('data/processed/genkai-992954/338.jpg').is_file(), 'needs Genkai 338')
    def test_suzumushi_columns_and_suzume_egg_citation(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, tier_end_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [338]))
        ref = page['lineage']
        spec = review_spec(338)
        audit = spec['ordered_pairs']['GENKAI:019389']
        pair = [s for s in ref['slots'] if s['headword'] == '鈴蟲']
        self.assertTrue(separate_columns(pair, audit, ref))
        self.assertFalse(separate_columns(pair[::-1], audit, ref))
        changed = copy.deepcopy(audit)
        changed['touching_edges'][1]['xyxy'][0] += 1
        self.assertFalse(separate_columns(pair, changed, ref))
        move, = spec['transfers']
        for key, ids, count in zip(move['keys'], ([264,265,266,267,110,165,167,168],
                                                 [104,105,106,107,108,109]), (2,1), strict=True):
            cited = [dict(span_start=ref['ocr_regions'][i][0], span_end=ref['ocr_regions'][i][1]) for i in ids]
            old = dict(id=spec['checks'][key]['previous_id'], senses=[dict(citations=cited) for _ in range(count)])
            self.assertTrue(tier_end_transfer(spec, ref, move, key, old))
            self.assertFalse(tier_end_transfer(spec, ref, dict(move, box=109), key, old))
            cited.reverse()
            self.assertFalse(tier_end_transfer(spec, ref, move, key, old))

    @unittest.skipUnless(Path('data/processed/genkai-992954/337.jpg').is_file(), 'needs Genkai 337')
    def test_susuki_must_release_both_examples_to_susamu(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, tier_end_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [337]))
        ref = page['lineage']
        spec = review_spec(337)
        move, = spec['transfers']
        for key, ids in zip(move['keys'], ([250,251,254,255,89,90,147,149,148], [83,84,85,86,88]), strict=True):
            cited = [dict(span_start=ref['ocr_regions'][i][0], span_end=ref['ocr_regions'][i][1]) for i in ids]
            old = dict(id=spec['checks'][key]['previous_id'], senses=[dict(citations=cited)])
            self.assertTrue(tier_end_transfer(spec, ref, move, key, old))
            self.assertFalse(tier_end_transfer(spec, ref, dict(move, companions=[]), key, old))
            self.assertFalse(tier_end_transfer(spec, ref, dict(move, tier_end=254), key, old))
            cited.reverse()
            self.assertFalse(tier_end_transfer(spec, ref, move, key, old))

    @unittest.skipUnless(Path('data/processed/genkai-992954/336.jpg').is_file(), 'needs Genkai 336')
    def test_sugoroku_and_suguru_require_their_own_citations(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_homonyms import separate_columns
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, split_tier_transfer, tier_end_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [336]))
        ref = page['lineage']
        spec = review_spec(336)
        select, game = spec['transfers']
        def previous(key, ids):
            cited = [dict(span_start=ref['ocr_regions'][i][0], span_end=ref['ocr_regions'][i][1]) for i in ids]
            return dict(id=key, senses=[dict(citations=cited)])
        for donor, old in [
            (True, previous('1010504961986851825', [171,172,173,174,303,304,305,306,307,308,310,311,312,313,314,315,316,317])),
            (False, previous('930227966434234084', range(229,237))),
        ]:
            self.assertTrue(split_tier_transfer(spec, ref, game, old, donor=donor))
            shortened = dict(game, companions=game['companions'][:-1])
            self.assertFalse(split_tier_transfer(spec, ref, shortened, old, donor=donor))
            old['senses'][0]['citations'].reverse()
            self.assertFalse(split_tier_transfer(spec, ref, game, old, donor=donor))
        for key, ids in zip(select['keys'], ([300,301,302,117,119,176,177,178,179,180], [114,115,120,121]), strict=True):
            old = previous(spec['checks'][key]['previous_id'], ids)
            self.assertTrue(tier_end_transfer(spec, ref, select, key, old))
            self.assertFalse(tier_end_transfer(spec, ref, dict(select, companions=[]), key, old))
        pair = ref['slots'][11:13]
        audit = spec['ordered_pairs']['GENKAI:019278']
        self.assertTrue(separate_columns(pair, audit, ref))
        with patch.dict(audit['touching_edges'][1], quote='泥炭'):
            self.assertFalse(separate_columns(pair, audit, ref))

    @unittest.skipUnless(Path('data/processed/genkai-992954/335.jpg').is_file(), 'needs Genkai 335')
    def test_sugihara_column_belongs_to_the_paper_not_the_verb(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, split_tier_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [335]))
        ref = page['lineage']
        spec = review_spec(335)
        move, = spec['transfers']
        for donor, previous, ids in [
            (True, '51069066132582308', [166,167,169,170,171,61,175,177,176,179,181,182,183,184,
                                         187,189,190,191,193,194,195,197,198,199,200,201,203,202,206,207,208]),
            (False, '811582306456368177', [68,67,69,70,71,72]),
        ]:
            cited = [dict(span_start=ref['ocr_regions'][i][0], span_end=ref['ocr_regions'][i][1]) for i in ids]
            old = dict(id=previous, senses=[dict(citations=cited)])
            def accepts(candidate):
                return split_tier_transfer(spec, ref, candidate, old, donor=donor)
            self.assertTrue(accepts(move))
            self.assertFalse(accepts(dict(move, box=67)))
            self.assertFalse(accepts(dict(move, recipient_part='GENKAI:019223')))
            self.assertFalse(accepts(dict(move, donor_parts=move['donor_parts'][:-1])))
            paper = next(s for s in ref['slots'] if s['index_id']=='GENKAI:019222')
            with patch.dict(paper, hold='uncertain'):
                self.assertFalse(accepts(move))
            cited.reverse()
            self.assertFalse(accepts(move))

    @unittest.skipUnless(Path('data/processed/genkai-992954/333.jpg').is_file(), 'needs Genkai 333')
    def test_nest_tail_requires_both_splits_and_citation_order(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, split_tier_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [333]))
        ref = page['lineage']
        spec = review_spec(333)
        move, = spec['transfers']
        for donor, previous, ids in [
            (True, '871754634253748439', [143,144,145,147,174,175,303,305]),
            (False, '734070361651067800', [160,161,162,163,165,166,167,168,169,170,171,172,173,17,19,20,21,22,24,26,28,29]),
        ]:
            cited = [dict(span_start=ref['ocr_regions'][i][0], span_end=ref['ocr_regions'][i][1]) for i in ids]
            old = dict(id=previous, senses=[dict(citations=cited)])
            def accepts(candidate):
                return split_tier_transfer(spec, ref, candidate, old, donor=donor)
            self.assertTrue(accepts(move))
            self.assertFalse(accepts(dict(move, companions=[])))
            self.assertFalse(accepts(dict(move, recipient_part=move['keys'][1])))
            self.assertFalse(accepts(dict(move, donor_parts=move['donor_parts'][:1])))
            cited.reverse()
            self.assertFalse(accepts(move))

    @unittest.skipUnless(Path('data/processed/genkai-992954/327.jpg').is_file(), 'needs Genkai 327')
    def test_shokumin_requires_the_tail_of_the_second_partition_member(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, split_tail_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [327]))
        ref = page['lineage']
        spec = review_spec(327)
        move, = spec['transfers']
        for donor, previous, ids in [(True,'92554902590414274',[292,151,295]),
                                     (False,'1056005109743057638',[145,146,147,148,149,150])]:
            cited = [dict(span_start=ref['ocr_regions'][i][0], span_end=ref['ocr_regions'][i][1]) for i in ids]
            old = dict(id=previous, senses=[dict(citations=cited)])
            self.assertTrue(split_tail_transfer(spec,ref,move,old,donor=donor))
            self.assertFalse(split_tail_transfer(spec,ref,dict(move,recipient_part=move['keys'][1]),old,donor=donor))
            cited.reverse()
            self.assertFalse(split_tail_transfer(spec,ref,move,old,donor=donor))

    @unittest.skipUnless(Path('data/processed/genkai-992954/324.jpg').is_file(), 'needs Genkai 324')
    def test_kyoto_example_requires_both_tiers_and_original_citation_order(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, tier_end_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [324]))
        ref = page['lineage']
        spec = review_spec(324)
        move, = spec['transfers']
        for key, ids in zip(move['keys'], ([215,216,217,218,69], [66,67,68]), strict=True):
            cited = [dict(span_start=ref['ocr_regions'][i][0], span_end=ref['ocr_regions'][i][1]) for i in ids]
            old = dict(id=spec['checks'][key]['previous_id'], senses=[dict(citations=cited)])
            self.assertTrue(tier_end_transfer(spec, ref, move, key, old))
            self.assertFalse(tier_end_transfer(spec, ref, dict(move, box=68), key, old))
            cited.reverse()
            self.assertFalse(tier_end_transfer(spec, ref, move, key, old))

    @unittest.skipUnless(Path('data/processed/genkai-992954/332.jpg').is_file(), 'needs Genkai 332')
    def test_shirode_requires_both_boxes_and_both_old_shiwo_senses(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec, tier_end_transfer
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [332]))
        ref = page['lineage']
        spec = review_spec(332)
        move, = spec['transfers']
        for key, ids, count in zip(move['keys'], ([166,167,168,169,48,49,244,245,246,248,249,250],
                                                  [47,46,50]), (2,1), strict=True):
            cites = [dict(span_start=ref['ocr_regions'][i][0], span_end=ref['ocr_regions'][i][1]) for i in ids]
            old = dict(id=spec['checks'][key]['previous_id'],
                       senses=[dict(citations=cites[:]) for _ in range(count)])
            self.assertTrue(tier_end_transfer(spec, ref, move, key, old))
            self.assertFalse(tier_end_transfer(spec, ref, dict(move, companions=[]), key, old))
            old['senses'][-1]['citations'].reverse()
            self.assertFalse(tier_end_transfer(spec, ref, move, key, old))

    def test_cross_leaf_split_preserves_opening_entry_and_exact_citation_order(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section

        profile = load_profile('genkai')
        for number, previous, boxes in [
                (207, '413446311643072441', [224,226,227,230,231,232,233,235,236,237,122]),
                (295, '142224877103312540', [331,332,333,341,342,190]),
                (323, '561014737289764752', [70,71,69,72,307,308,309,310,311]),
                (323, '565971098419904347', [358,360,361,150,151]),
                (324, '596842760407898045', [291,292,293,144,226,142,227]),
                (325, '739114268624574907', [262,263,264,265,267,268,269,270,271,58,273,274]),
                (326, '161263895673816689', [56,57,58,312]),
                (328, '523189920701010757', [285,286,287,288,289,142]),
                (329, '511945384476128760', [307,308,309,115,183,182]),
                (371, '531701602601107597', [350,351,352,353,354,128,130,131,206]),
                (444, '1078349803484189642', [106,107,108,109,110,229,231,234])]:
            with self.subTest(page=number, previous=previous):
                if not Path(f"data/processed/genkai-992954/{number}.jpg").is_file():
                    self.skipTest(f"needs Genkai {number}")
                _, (page,) = prepare_section(profile, source_pages(profile, [number]))
                ref = page['lineage']
                spec = json.loads(Path(f'config/extraction/genkai-{number}-partitions.json').read_bytes())
                group = spec['groups'][previous]
                citations = []
                for i in boxes:
                    a, b = ref['ocr_regions'][i][:2]
                    citations.append(dict(span_start=a, span_end=b, quote=ref['ocr'][a:b],
                                          page=number, source_id='992954'))
                old = dict(id=previous, publication_status='provisional', senses=[dict(
                    review_status='provisional', ocr_status='uncorrected', modernization_status='not_created',
                    definition_modern='', citations=citations)])
                keys = [p['index_id'] for p in group['parts']]
                for key in keys:
                    slot, = [s for s in ref['slots'] if s['index_id'] == key]
                    span = dict(source_id='992954', page=number, char_start=slot['start'], char_end=slot['end'],
                                evidence_kind='image_transcription_unreviewed', ocr_ranges=slot['ocr_ranges'])
                    record = dict(raw_text=page['raw_text'][slot['start']:slot['end']], source_segments=[span],
                                  fields=dict(headword=[dict(text=slot['headword'])]))
                    group['previous_sha256'] = digest(canonical(old))
                    with patch('pathlib.Path.read_bytes', return_value=canonical(spec)):
                        self.assertEqual(partition_member(old, record, dict(key=key), page)['parts'], keys)
                    citations.reverse()
                    group['previous_sha256'] = digest(canonical(old))
                    with patch('pathlib.Path.read_bytes', return_value=canonical(spec)):
                        self.assertIsNone(partition_member(old, record, dict(key=key), page))
                    citations.reverse()

    @unittest.skipUnless(Path('data/processed/genkai-992954/244.jpg').is_file(), 'needs Genkai 244')
    def test_two_tier_endings_require_the_original_citations_and_both_tails(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import review_spec
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [244]))
        ref = page['lineage']
        spec = json.loads(Path('config/extraction/genkai-244-partitions.json').read_bytes())
        key = '1129250176892060382'
        group = spec['groups'][key]
        citations = []
        for i in (56, 57, 286, 285):
            a, b = ref['ocr_regions'][i][:2]
            citations.append(dict(span_start=a, span_end=b, quote=ref['ocr'][a:b], page=244, source_id='992954'))
        old = dict(id=key, publication_status='provisional', senses=[dict(review_status='provisional',
            ocr_status='uncorrected', modernization_status='not_created', definition_modern='', citations=citations)])
        review = review_spec(244)

        def check(part):
            slot, = [s for s in ref['slots'] if s['index_id'] == part['index_id']]
            span = dict(source_id='992954', page=244, char_start=slot['start'], char_end=slot['end'],
                        evidence_kind='image_transcription_unreviewed', ocr_ranges=slot['ocr_ranges'])
            record = dict(raw_text=page['raw_text'][slot['start']:slot['end']], source_segments=[span],
                          fields=dict(headword=[dict(text=slot['headword'])]))
            group['previous_sha256'] = digest(canonical(old))
            with patch('pathlib.Path.read_bytes', return_value=canonical(spec)), patch(
                    'kokusho_etl.langextract.genkai_reconciliation.interval_review', return_value=review):
                return partition_member(old, record, dict(key=slot['index_id']), page)

        first, second = group['parts']
        self.assertEqual(check(first)['transfer']['box'], 59)
        self.assertEqual(check(first), check(second))
        citations.reverse()
        self.assertIsNone(check(first))
        citations.reverse()
        group['cross_tier_tails'][1].reverse()
        self.assertIsNone(check(second))

    @unittest.skipUnless(Path('data/processed/genkai-992954/205.jpg').is_file(), 'needs Genkai 205')
    def test_facing_columns_must_be_neighbors_and_end_the_recipient(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import gutter_neighbors, review_spec
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [205]))
        ref = page['lineage']
        spec = review_spec(205)
        self.assertEqual([m['box'] for m in spec['transfers']], [172, 106])
        for move in spec['transfers']:
            self.assertTrue(gutter_neighbors(spec, ref, move))
            anchor = move['gutter_neighbor']
            for changed in (dict(anchor, quote=''), dict(anchor, xyxy=[]), dict(anchor, box=-1)):
                self.assertFalse(gutter_neighbors(spec, ref, dict(move, gutter_neighbor=changed)))
            self.assertFalse(gutter_neighbors(spec, dict(ref, image_sha256=''), move))
            self.assertFalse(gutter_neighbors(spec, ref, dict(move, keys=move['keys'][::-1])))
            # Even an otherwise identical pair cannot span another body column.
            x,y,u,v = anchor['xyxy']
            other = [0,1,2350,y,2360,v]
            self.assertFalse(gutter_neighbors(spec, dict(ref, ocr_regions=ref['ocr_regions']+[other]), move))
            self.assertFalse(gutter_neighbors(spec, dict(ref, excluded=[move['box']]), move))
            self.assertFalse(gutter_neighbors(spec, ref, dict(move, companions=[anchor])))

    @unittest.skipUnless(Path('data/processed/genkai-992954/300.jpg').is_file(), 'needs Genkai 300')
    def test_facing_column_includes_only_its_verified_final_gloss(self):
        from kokusho_etl.langextract.corpus import load_profile, source_pages
        from kokusho_etl.langextract.image_page import prepare_section
        from kokusho_etl.langextract.genkai_reconciliation import gutter_neighbors, review_spec
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [300]))
        ref = page['lineage']
        spec = review_spec(300)
        move, = spec['transfers']
        gloss, = move['companions']
        self.assertEqual([move['box'], gloss['box'], move['gutter_neighbor']['box']], [123,124,251])
        self.assertTrue(gutter_neighbors(spec, ref, move))
        for suffix in ([], [gloss, gloss], [dict(gloss, box=122)], [dict(gloss, quote='')],
                       [dict(gloss, xyxy=[])], [dict(gloss, box=-1)]):
            self.assertFalse(gutter_neighbors(spec, ref, dict(move, companions=suffix)))
        self.assertFalse(gutter_neighbors(spec, dict(ref, excluded=[124]), move))
        changed = copy.deepcopy(ref)
        changed['ocr_regions'][124][2:6] = [2300,1932,2330,2027]
        shifted = dict(gloss, xyxy=changed['ocr_regions'][124][2:])
        self.assertFalse(gutter_neighbors(spec, changed, dict(move, companions=[shifted])))

    def test_kyou_abbreviation_requires_both_independent_ruby_destinations(self):
        spec=json.loads(Path('config/extraction/genkai-201-reconciliation.json').read_bytes())
        move,=spec['transfers']
        def item(key):
            audit=dict(spec['checks'][key],transfer=move,audit_sha256=digest(canonical(spec)))
            return dict(record={},redirect=audit,detail=dict(
                headword_index=dict(entry_id=key),headword=audit['headword']))
        city,minister=map(item,move['keys'])
        minister['overlaps']=[city['redirect']['previous_id']]
        short=dict(record={},detail=dict(headword_index=dict(entry_id='GENKAI:009588'),headword='きやう'))
        def accepts(*pair):
            row=dict(short,disjoint_homonyms=[i['redirect']['previous_id'] for i in (city,minister)])
            return row in disambiguate_partitions([*pair,row],lambda *_:None)
        self.assertTrue(accepts(city,minister))
        self.assertFalse(accepts(city))
        self.assertFalse(accepts(minister))
        self.assertFalse(accepts(city,dict(minister,overlaps=[*minister['overlaps'],'extra'])))
        self.assertFalse(accepts(city,dict(minister,redirect=dict(minister['redirect'],audit_sha256='changed'))))

    def test_homonym_needs_a_separate_verified_destination(self):
        def detail(index,word):
            return dict(headword_index=dict(entry_id=index),headword=word)
        split=dict(detail=detail('2661','いと'),record={},disjoint_homonyms=['old'])
        moved=dict(detail=detail('2660','絲'),redirect=dict(previous_id='old'))
        def check(other):
            errors=[]
            result=disambiguate_partitions([dict(split),*other],lambda *e:errors.append(e))
            return len(result)-len(other),len(errors)
        self.assertEqual(check([moved]),(1,0))
        self.assertEqual(check([]),(0,1))
        self.assertEqual(check([dict(moved,detail=detail('2661','絲'))]),(0,1))
        self.assertEqual(check([dict(moved,detail=detail('2660','いと'))]),(0,1))
        self.assertEqual(check([dict(moved,redirect=dict(previous_id='old',transfer={}))]),(0,1))
        self.assertEqual(check([moved,moved]),(0,1))
        conditional=dict(moved,record={},disjoint_homonyms=['missing'])
        errors=[]
        self.assertFalse(disambiguate_partitions([dict(split),conditional],lambda *e:errors.append(e)))
        self.assertEqual(len(errors),2)


class MarginalReadingTests(unittest.TestCase):
    def test_kuzu_ruby_needs_the_existing_indexed_recipient(self):
        spec = json.loads(Path('config/extraction/genkai-210-reconciliation.json').read_bytes())
        move = spec['transfers'][0]
        left, right = move['keys']
        prior = move['indexed_recipient']
        old = dict(id=prior, headword_index=dict(entry_id=right))
        span = (0, len(move['quote']))
        ref = dict(slots=[dict(index_id=k) for k in (left, right)], ocr_regions=[None]*14,
                   ocr=move['quote'], excluded=[])
        ref['ocr_regions'][move['box']] = [*span, *move['xyxy']]
        body = {(40, 50)}
        self.assertEqual(transferred_box(spec, ref, right, old, body, body | {span}), move)
        self.assertIsNone(transferred_box(spec, ref, right, dict(old, id='other'), body, body | {span}))
        donor = dict(record={}, detail=dict(headword_index=dict(entry_id=left)),
                     redirect=dict(transfer=move, previous_id='old', audit_sha256='same'))
        receiver = dict(record={}, detail=dict(id=prior, headword_index=dict(entry_id=right)),
                        overlaps=['old'], indexed_transfer=dict(transfer=move, previous_id=prior,
                                                                 audit_sha256='same'))
        def check(*items):
            return finalize_transfers(items, lambda *_: None)
        self.assertEqual(check(donor, receiver), [donor, receiver])
        self.assertFalse(check(donor))
        self.assertFalse(check(receiver))
        receiver['detail']['id'] = 'other'
        self.assertFalse(check(donor, receiver))

    def test_indexed_donor_keeps_its_id_and_requires_the_recipient(self):
        spec=json.loads(Path('config/extraction/genkai-167-reconciliation.json').read_bytes())
        move=spec['transfers'][0]
        left,right=move['keys']
        prior=move['indexed_donor']
        old=dict(id=prior,headword_index=dict(entry_id=left))
        ref=dict(slots=[dict(index_id=k) for k in (left,right)],ocr_regions=[None]*42,
                 ocr=move['quote'],excluded=[])
        span=(0,len(ref['ocr']))
        ref['ocr_regions'][move['box']]=[*span,*move['xyxy']]
        body={(40,50)}
        def transfer(row):
            return transferred_box(spec,ref,left,row,body|{span},body)
        self.assertEqual(transfer(old),move)
        self.assertIsNone(transfer(dict(old,id='another')))
        self.assertIsNone(transfer(dict(old,headword_index=dict(entry_id=right))))
        self.assertIsNone(transfer(dict(old,headword_index=dict(entry_id=left,header_binding={}))))
        donor=dict(record={},detail=dict(id=prior,headword_index=dict(entry_id=left)),
                   indexed_transfer=dict(transfer=move,previous_id=prior,audit_sha256='same'))
        receiver=dict(record={},detail=dict(headword_index=dict(entry_id=right)),overlaps=[prior],
                      redirect=dict(transfer=move,previous_id='other',audit_sha256='same'))
        def check(*items):
            return finalize_transfers(items,lambda *_:None)
        self.assertEqual(check(donor,receiver),[donor,receiver])
        self.assertFalse(check(donor))
        self.assertFalse(check(receiver))
        self.assertFalse(check(dict(donor,detail=dict(donor['detail'],id='another')),receiver))

    def test_both_ruby_boxes_must_move_together(self):
        spec=json.loads(Path('config/extraction/genkai-166-reconciliation.json').read_bytes())
        move,=spec['transfers']
        left,right=move['keys']
        other,=move['companions']
        blocks=[move,other]
        ref=dict(slots=[dict(index_id=k) for k in (left,right)],ocr_regions=[None]*59,
                 ocr='',excluded=[56])
        spans=set()
        for fragment in blocks:
            start=len(ref['ocr'])
            ref['ocr']+=fragment['quote']
            end=len(ref['ocr'])
            ref['ocr_regions'][fragment['box']]=[start,end,*fragment['xyxy']]
            spans.add((start,end))
        body={(50,59)}
        self.assertEqual(transferred_box(spec,ref,left,{},body|spans,body),move)
        self.assertEqual(transferred_box(spec,ref,right,{},body,body|spans),move)
        for missing in spans:
            self.assertIsNone(transferred_box(spec,ref,left,{},body|spans-{missing},body))
            self.assertIsNone(transferred_box(spec,ref,right,{},body,body|spans-{missing}))
        ref['excluded'].append(other['box'])
        self.assertIsNone(transferred_box(spec,ref,right,{},body,body|spans))
        ref['excluded'].pop()
        ref['ocr_regions'][other['box']][-1]+=1
        self.assertIsNone(transferred_box(spec,ref,left,{},body|spans,body))

    def test_split_donor_requires_the_exact_indexed_recipient(self):
        spec=json.loads(Path('config/extraction/genkai-162-reconciliation.json').read_bytes())
        move=spec['transfers'][0]
        first,second=move['donor_parts']
        last=move['keys'][1]
        def item(key,**kw):
            return dict(record=dict(key=key),detail=dict(headword_index=dict(entry_id=key)),**kw)
        donor=item(first,redirect=dict(transfer=move,previous_id='a',parts=[first,second],
                                       transfer_sha256='interval',audit_sha256='split'))
        child=item(second)
        recipient=item(last,overlaps=['a'],indexed_transfer=dict(transfer=move,previous_id='b',
                                                                audit_sha256='interval'))
        def check(items):
            return finalize_transfers(items,lambda *_:None)
        all_items=[donor,child,recipient]
        self.assertEqual(check(all_items),all_items)
        self.assertFalse(check([donor,child]))
        self.assertFalse(check([recipient]))
        self.assertFalse(check([donor,child,dict(recipient,overlaps=['a','other'])]))
        donor['redirect']['transfer_sha256']='another review'
        self.assertFalse(check(all_items))

    def test_transfer_to_split_requires_both_records_and_every_child(self):
        spec=json.loads(Path('config/extraction/genkai-142-reconciliation.json').read_bytes())
        move,=spec['transfers']
        donor,first=move['keys']
        last='GENKAI:005391'
        def item(key,**kw):
            return dict(record=dict(key=key),detail=dict(headword_index=dict(entry_id=key)),**kw)
        left=item(donor,redirect=dict(previous_id='a',transfer=move,audit_sha256='interval'))
        right=item(first,overlaps=['a'],redirect=dict(previous_id='b',transfer=move,
            transfer_sha256='interval',audit_sha256='partition',parts=[first,last]))
        tail=item(last)
        reasons=[]
        def check(items):
            return finalize_transfers(items,lambda r,*_:reasons.append(r['key']))
        self.assertEqual(check([left,right,tail]),[left,right,tail])
        self.assertFalse(check([right,tail]))
        self.assertCountEqual(reasons,[first,last])
        right['redirect']['transfer_sha256']='changed'
        self.assertFalse(check([left,right,tail]))

    def setUp(self):
        self.spec=json.loads(Path('config/extraction/genkai-104-reconciliation.json').read_bytes())
        self.move,=self.spec['transfers']
        self.keys=self.move['keys']

    def test_only_the_scanned_box_can_move(self):
        ref=dict(slots=[dict(index_id=k) for k in self.keys],
                 ocr_regions=[None]*292+[[2255,2261,1995,1875,2038,2017]],
                 ocr=' '*2255+'マルイチチン')
        left,right=self.keys
        def move(key,a,b):
            return transferred_box(self.spec,ref,key,{},a,b)
        first={(2217,2224),(2224,2242),(2242,2255)}
        second={(2261,2269),(2269,2271),(2271,2280),(2280,2287)}
        ruby={(2255,2261)}
        self.assertEqual(move(left,first|ruby,first),self.move)
        self.assertEqual(move(right,second,second|ruby),self.move)
        self.assertIsNone(move(left,first|ruby|second,first))
        self.assertIsNone(move(left,first,first|ruby))
        ref['ocr_regions'][292][-1]+=1
        self.assertIsNone(move(right,second,second|ruby))

    def test_no_singleton_or_third_overlap(self):
        items=[dict(record={},detail=dict(headword_index=dict(entry_id=k)),
                    redirect=dict(transfer=self.move,audit_sha256='same',previous_id=self.spec['checks'][k]['previous_id']))
               for k in self.keys]
        items[1]['overlaps']=[items[0]['redirect']['previous_id']]
        hold=lambda *_:None
        self.assertEqual(finalize_transfers(items,hold),items)
        for item in items:
            self.assertEqual(finalize_transfers([item],hold),[])
        items[1]['overlaps'].append('third')
        self.assertEqual(finalize_transfers(items,hold),[])

    def test_transfer_rejects_unreviewed_additional_boxes(self):
        data=json.loads(Path('config/extraction/genkai-105-reconciliation.json').read_bytes())
        move=data['transfers'][0]
        left,right=move['keys']
        ref=dict(slots=[dict(index_id=k) for k in (left,right)],ocr_regions=[None]*65,
                 ocr=' '*394+'シロ'+' '*90+'ヨモスガラ')
        ref['ocr_regions'][53]=[394,395,3528,477,3557,526]
        ref['ocr_regions'][54]=[395,396,3528,864,3557,916]
        ref['ocr_regions'][64]=[486,491,3390,957,3430,1074]
        before={(396,402),(486,491)}
        after={(394,395),(395,396),(396,402)}
        self.assertEqual(transferred_box(data,ref,left,{},before,after),move)
        self.assertIsNone(transferred_box(data,ref,left,{},before,after|{(491,494)}))
        ref['ocr_regions'][54][-1]+=1
        self.assertIsNone(transferred_box(data,ref,left,{},before,after))


class ImagePartitionTests(unittest.TestCase):
    def setUp(self):
        # Two adjacent
        # columns in NDL 992954/102 (left leaf, 0065a).
        section=json.loads(Path('config/extraction/genkai-102-section.json').read_bytes())
        rows=[r for g in section['groups'] for r in g if r['index_id'] in ('GENKAI:002374','GENKAI:002375')]
        text=''.join(r['quote'] for r in rows)
        self.page=dict(id='test',page=102,raw_text=text,lineage=dict(ocr=text,slots=[],image_sha256='test',excluded=[]))
        self.old=dict(id='123',publication_status='provisional',senses=[dict(review_status='provisional',
            ocr_status='uncorrected',modernization_status='not_created',definition_modern='',citations=[])])
        self.group=dict(note='名詞と副詞',parts=[])
        self.records=[]
        a=0
        for r in rows:
            b=a+len(r['quote'])
            field=r['fields']['headword'][0]
            self.group['parts'].append(dict(index_id=r['index_id'],headword=field,quote_sha256=digest(r['quote'].encode())))
            self.old['senses'][0]['citations'].append(dict(span_start=a,span_end=b,quote=text[a:b],page=102,source_id='992954'))
            ranges=[dict(char_start=a,char_end=b)]
            self.page['lineage']['slots'].append(dict(index_id=r['index_id'],headword=field,start=a,end=b,hold='',ocr_ranges=ranges))
            self.records.append(dict(source_entry_key=r['index_id'],raw_text=text[a:b],
                fields=dict(headword=[dict(text=field)]),source_segments=[dict(source_id='992954',page=102,
                char_start=a,char_end=b,evidence_kind='image_transcription_unreviewed',ocr_ranges=ranges)]))
            a=b

    def member(self,record):
        self.group['previous_sha256']=digest(canonical(self.old))
        spec=dict(image_sha256='test',page=102,source_id='992954',status='ai_unreviewed',groups={'123':self.group})
        with patch('pathlib.Path.is_file',return_value=True),patch('pathlib.Path.read_bytes',return_value=canonical(spec)):
            return partition_member(self.old,record,dict(key=record['source_entry_key']),self.page)

    def test_whole_partition_or_hold_both(self):
        items=[]
        for i,record in enumerate(self.records):
            member=self.member(record)
            self.assertIsNotNone(member)
            items.append(dict(record=record,partition=member,detail=dict(id=str(i+1),headword='一同',reading='いちどう',
                part_of_speech=['名','副'][i],headword_index=dict(entry_id=record['source_entry_key']),machine_extraction={})))
        reasons=[]
        hold=lambda r,reason,ids:reasons.append(reason)
        self.assertEqual(finalize_partitions(items[1:],hold),[])
        self.assertEqual(reasons,['incomplete_ocr_partition'])
        final=finalize_partitions(items[::-1],hold)
        self.assertNotIn('redirect',final[0])
        self.assertEqual([t['id'] for t in final[1]['redirect']['targets']],['1','2'])
        self.assertEqual(final[0]['detail']['machine_extraction']['image_correction'],final[1]['redirect'])

    def test_no_partial_or_edited_legacy_entry(self):
        row=self.records[0]
        self.page['lineage']['slots'][1]['hold']='uncertain'
        self.assertIsNone(self.member(row))
        self.page['lineage']['slots'][1]['hold']=''
        self.old['senses'][0]['definition_modern']='protected'
        self.assertIsNone(self.member(row))
        self.old['senses'][0]['definition_modern']=''
        self.old['senses'][0]['citations'].pop()
        self.assertIsNone(self.member(row))

    def test_slot_retry_is_verbatim_and_cannot_include_held_slots(self):
        slot=self.page['lineage']['slots'][0]
        interval=[slot['start'],slot['end']]
        w,=slot_windows(self.page,[interval])
        self.assertEqual(w['text'],self.records[0]['raw_text'])
        self.assertNotIn('fields',w)
        framed,=slot_windows(self.page,[interval],framed=True)
        self.assertNotEqual(framed['id'],w['id'])
        self.assertEqual(framed['text'],w['text'])
        notes,=slot_windows(self.page,[interval],framed=True,notes=True)
        self.assertEqual(len({w['id'],framed['id'],notes['id']}),3)
        self.assertEqual(notes['text'],framed['text'])
        unframed=dict(self.page,raw_text=self.page['raw_text'].replace('【',' '))
        with self.assertRaises(ValueError):slot_windows(unframed,[interval],framed=True)
        for invalid in [[],[interval,interval],[[1,interval[1]]]]:
            with self.assertRaises(ValueError):slot_windows(self.page,invalid)
        slot['hold']='unclear'
        with self.assertRaises(ValueError):slot_windows(self.page,[interval])

    def test_replay_requires_same_prior_conflict_and_current_evidence(self):
        previous=dict(entry_ids=[],errors=[dict(source_entry_key='lx:k',reason='existing_publication_conflict')])
        record=dict(source_entry_key='lx:k',record_sha256='same')
        detail=dict(id='2',machine_extraction=dict(**record,index_binding=dict(entry_id='GENKAI:002374')))
        items=[dict(record=record,detail=detail)]
        current={'2':copy.deepcopy(detail)}
        check_replay(previous,items,current)
        current['2']['machine_extraction']['record_sha256']='different'
        with self.assertRaises(ValueError):check_replay(previous,items,current)

    def test_replay_retains_homonym_blocked_by_its_own_redirect(self):
        from kokusho_etl.langextract.publication import retain_redirect_holds
        error = dict(source_entry_key='いまき', reason='existing_publication_conflict', existing_ids=['old'])
        release = dict(entry_ids=['new'], redirects={'old':'new'}, errors=[error])
        accepted = dict(source_entry_key='今來')
        rows = [dict(source_entry_key='いまき'), accepted]
        self.assertEqual(retain_redirect_holds(release, rows), ([accepted], [error]))
        self.assertEqual(retain_redirect_holds(dict(release, redirects={}), rows), (rows, []))
