import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from scripts import scan_review as review
from scripts.prepare_editorial_registration import with_scan_additions


class ScanReviewTests(TestCase):
    def test_source_index_ignores_touching_and_same_index(self):
        spans = {('992954', 10): [(7, 10, '1', '春', 'a'), (9, 15, '2', '夏', 'b'),
                                 (10, 13, '3', '秋', None), (12, 17, '4', '冬', None)]}
        self.assertEqual(review.prior_hits(spans, '992954', 'b', [(10, 10, 12)]), {'3': '秋'})
        self.assertEqual(review.prior_hits(spans, '992954', 'b', [(11, 10, 12)]), {})

    def test_marker_overlap_includes_threshold_and_unknown_location(self):
        spans = {('3439535', 5): [(12, 12, '1', '甲', None), (13, 8, '2', '乙', None),
                                 (None, 70, '3', '丙', None)]}
        self.assertEqual(review.prior_hits(spans, '3439535', 'k', [(5, 0, 0)]), {'1': '甲', '3': '丙'})

    def test_transcription_retains_original_slice_and_source(self):
        row = dict(key='A', page=10, reading='はな', headword='花', receipt_sha256='receipt')
        line = dict(page=10, box=0, ocr='花ハナ', role='H', quote='花', xyxy=[0, 0, 20, 20], slice=[0, 1])
        definition = dict(line, role='1', quote='ハナ。', xyxy=[0, 20, 20, 60], slice=[1, 3])
        pages = {10: dict(raw_text='花ハナ', line_regions=[[0, 3, 0, 0, 20, 60]])}
        images = {'992954/10': dict(w=20, h=60, sha='scan')}
        with patch.object(review.reg, 'genkai_scan_fields') as validate:
            def convert(part):
                return review.transcribe(row, dict(note='校訂', parts=[line, part]), pages, images)
            pin = convert(definition)
            self.assertEqual(pin['image_sha256'], {'10': 'scan'})
            self.assertEqual(pin['senses'][0][0]['ocr_slice'], [1, 3])
            self.assertEqual(pin['senses'][0][0]['ocr'], '花ハナ')
            for change in [dict(slice=[0, 2]), dict(xyxy=[0, 0, 21, 60]), dict(role='2'),
                           dict(quote=''), dict(ocr='別項')]:
                with self.assertRaises(ValueError):
                    convert(definition | change)
            validate.assert_called_once()

    def test_compile_review_loads_a_continuation_missing_from_the_old_receipt(self):
        from PIL import Image

        row = dict(key='A', dictionary='genkai', page=10, reading='はな', headword='花', receipt_sha256='receipt')
        next_page = review.reg.next_spread(row['page'])
        pages = [dict(page=n, raw_text=quote, line_regions=[[0, len(quote), 0, 0, 20, 30]])
                 for n, quote in [(10, '花'), (next_page, '咲ク。')]]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for page in pages:
                Image.new('RGB', (20, 30), 'white').save(root / f"{page['page']}.jpg")
            sha = {p['page']: review.digest((root / f"{p['page']}.jpg").read_bytes()) for p in pages}

            def heading_record(rows, images, sources, setsuyo):
                review.register_image(images, '992954', 10, root / '10.jpg', sha[10], sources[10])
                return [dict(key='A', pid='992954', page=10, receipt='receipt')]

            def part(n, role, quote):
                return dict(page=n, box=0, role=role, ocr=quote, quote=quote, xyxy=[0, 0, 20, 30], sha=sha[n])

            heading = part(10, 'H', '花')
            continuation = part(next_page, '1', '咲ク。')
            with (patch.object(review, 'GENKAI', root), patch.object(review, 'read_plan', return_value=('pin', [row])),
                  patch.object(review, 'load_profile'), patch.object(review, 'source_pages', return_value=pages),
                  patch.object(review, 'source_records', side_effect=heading_record),
                  patch.object(review.reg, 'genkai_scan_fields')):
                def compile_parts(parts):
                    return review.compile_review(dict(version=1, plan='pin', decisions=[dict(
                        key='A', receipt='receipt', sha=sha[10], action='transcribe', inspected=True, note='改ページ',
                        parts=parts)]))

                pin = compile_parts([heading, continuation])[review.FILES['992954'].name]['A']
                self.assertEqual(pin['image_sha256'], {str(n): value for n, value in sha.items()})
                self.assertEqual(pin['senses'][0][0]['page'], next_page)
                with self.assertRaisesRegex(ValueError, 'Image changed'):
                    compile_parts([heading, dict(continuation, sha='incorrect')])
                with self.assertRaisesRegex(ValueError, 'Incorrect source page'):
                    compile_parts([heading, dict(continuation, page=next_page + 1)])

    def test_merge_is_additive_and_does_not_modify_ledger(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'ledger.json'
            path.write_text('{"old":1}')
            self.assertEqual(with_scan_additions(path, {'new': 2}), {'old': 1, 'new': 2})
            with self.assertRaises(ValueError):
                with_scan_additions(path, {'old': 3})
            self.assertEqual(json.loads(path.read_text()), {'old': 1})

    @patch.object(review.reg, 'setsuyo_adjudicated_marker')
    @patch.object(review.reg, 'load_rgb_scan')
    def test_abbreviation_and_exemplar_reach_source_validation(self, load, validate):
        load.return_value = Mock(size=(500, 800))
        load.return_value.crop.return_value.tobytes.return_value = b'scan'
        row = dict(headword=None, review_status='保留', page=98, receipt_sha256='receipt')
        proof = dict(printed='―少輔', prefix='兵部', exemplar=dict(quote='兵部', xyxy=[0, 1, 70, 250]))
        draft = dict(action='headword', word='兵部少輔', frame=[0, 0, 180, 700],
                     heading=[15, 330, 145, 640], note='原字と省略', abbreviation=proof)
        item = dict(marker=[20, 335, 35, 25])
        pin = review.adjudicate(row, draft, item, {}, Path('98.jpg'), 'source')
        self.assertEqual(pin['abbreviation'], proof)
        validate.assert_called_once_with(pin, Path('98.jpg'), row, {}, 'source', item['marker'])
        with self.assertRaises(ValueError):
            review.adjudicate(row, dict(draft, abbreviation=[]), item, {}, Path('98.jpg'), 'source')

    @patch.object(review, 'read_plan', return_value=('pin', []))
    def test_no_unverified_version_or_duplicate_decisions(self, read):
        for plan, decisions in [('other', [{'key': 'a'}]), ('pin', []), ('pin', [{'key': 'a'}]*2)]:
            with self.assertRaises(ValueError):
                review.compile_review(dict(version=2, plan=plan, decisions=decisions))


class ThumbnailTests(TestCase):
    def test_frame_contains_focus_and_retains_source_coordinates(self):
        from scripts.scan_review_tiles import crop
        for box in [[0, 0, 24, 28], [712, 1354, 786, 1980], [100, 250, 1600, 980]]:
            x, y, w, h = crop(dict(focus=box))
            self.assertLessEqual(x, box[0])
            self.assertLessEqual(y, box[1])
            self.assertGreaterEqual(x + w, box[2])
            self.assertGreaterEqual(y + h, box[3])

    def test_cached_tiles_do_not_decide_and_are_bound_to_source(self):
        from scripts.scan_review_tiles import render
        with TemporaryDirectory() as directory, patch('scripts.scan_review_tiles.compile_renderer'), \
                patch('scripts.scan_review_tiles.subprocess.run') as run:
            root = Path(directory)
            image = dict(path='source.jpg', w=1000, h=800, sha='a')
            images = {'992954/5': image}
            items = [dict(pid='992954', page=5, focus=[1, 2, 40, 61], key=k) for k in ['a', 'b']]
            self.assertEqual(render(items, images, root, 'metal'), 1)
            self.assertEqual(items[0]['tile'], items[1]['tile'])
            (root / items[0]['tile'][0]).write_bytes(b'cached')
            self.assertEqual(render(items, images, root, 'cpu'), 0)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(render(items, images, root, 'compare'), 1)
            image['sha'] = 'b'
            self.assertEqual(render(items, images, root, 'metal'), 1)
            self.assertNotIn('inspected', items[0])


class VisualOCRTests(TestCase):
    def test_exact_text_preserves_punctuation_and_variant_characters(self):
        from scripts.scan_ocr import assess, differences
        self.assertEqual(assess('國語。', ['read', '国語。', '国語。']), 'conflict')
        self.assertEqual(assess('國語。', ['read', '國語', '國語。']), 'uncertain')
        self.assertEqual(assess('國語。', ['read', '國語。', '國語。']), 'equal')
        self.assertEqual(assess('花', ['read', '花', '花']), 'short')
        self.assertEqual(assess('花〓', ['read', '花〓', '花〓']), 'gap')
        self.assertEqual(assess('花火', ['read', '', '花火']), 'missing')
        self.assertEqual(assess('花火', ['quality']), 'quality')
        self.assertEqual(differences('𠮷野山。', '𠮷野山'), [[3, 4, 3, 3]])

    def test_suppression_requires_matching_index_and_validation(self):
        from scripts.scan_ocr import annotate, can_fold
        checked = dict(indexed=110, false_indexed=0)
        self.assertFalse(can_fold({'even': checked}))
        self.assertFalse(can_fold({'even': checked, 'odd': dict(checked, false_indexed=1)}))
        self.assertTrue(can_fold({'even': checked, 'odd': checked}))
        row = dict(pid='992954', key='x', reading='はな', title='花')
        refs = {'x': [('a', 'はな', 10, 1), ('b', '花火', 10, 2)]}
        result = {'a': ['read', 'はな', 'はな'], 'b': ['read', '花火', '花火']}
        annotate([row], refs, result, fold=True)
        self.assertEqual([c['status'] for c in row['checks']], ['indexed', 'equal'])
        self.assertNotIn('inspected', row)
        annotate([row], refs, result, fold=False)
        self.assertEqual([c['status'] for c in row['checks']], ['equal', 'equal'])
        row['unlocated'] = True
        annotate([row], refs, result, fold=True)
        self.assertEqual(row['priority'], 'missing')
        self.assertNotIn('indexed', [c['status'] for c in row['checks']])

    def test_visual_cache_uses_image_and_rectangle_not_expected_text(self):
        from scripts.scan_ocr import inputs
        item = dict(pid='863016', key='a', page=15, ocr_lines=[[0, 1, 2, 3, '山']])
        image = dict(path='file', sha='v1', h=10, w=10)
        def identity(row, scan):
            return inputs([row], {'863016/15': scan})[1]['a'][0][0]
        key = identity(item, image)
        self.assertEqual(key, identity(dict(item, ocr_lines=[[0, 1, 2, 3, '海']]), image))
        self.assertNotEqual(key, identity(item, dict(image, sha='v2')))
        self.assertNotEqual(key, identity(dict(item, ocr_lines=[[0, 1, 2, 4, '山']]), image))

    def test_missing_ocr_and_false_agreement_remain_accounted_for(self):
        from scripts.scan_ocr import annotate, evaluate
        gold = {'a': {('あめ', 'あま', 71, True)}, 'b': {('甲', '乙', 1, False), ('甲', '丁', 1, False)}}
        report = evaluate(gold, {'a': ['read', 'あめ', 'あめ']})
        self.assertEqual(report['odd']['false_indexed'], 1)
        self.assertEqual(report['excluded']['ambiguous'], 1)
        marker = dict(pid='3439535', key='marker')
        counts = annotate([marker], {'marker': []}, {}, True)
        self.assertEqual(marker['priority'], 'missing')
        self.assertEqual(counts['3439535']['no_ocr'], 1)


class AutomaticReviewTests(TestCase):
    def test_unidic_pairs_surface_with_its_own_reading(self):
        from scripts.scan_unidic import evidence, project
        data = [['1', '例', 'レイ', '名詞-普通名詞-一般'],
                [dict(editions=['qkana'], variants=[['', '', '例', 'レイ', '例', 'レイ', 'レイ'],
                                                     ['', '', '例', 'レイ', '別', 'ベツ', 'ベツ']])]]
        lex = project([json.dumps(data)], {'例'})
        self.assertTrue(evidence(dict(title='例', reading='れい'), lex)['paired'])
        self.assertFalse(evidence(dict(title='例', reading='べつ'), lex)['paired'])
        self.assertIsNone(evidence(dict(title='他', reading='れい'), lex))

    def test_historical_kana_and_old_forms_are_not_silently_replaced(self):
        from scripts.scan_unidic import match, evidence
        self.assertEqual(match('りよしゆく', 'リョシュク'), 'size')
        self.assertEqual(match('わう', 'オウ'), 'surface')
        self.assertIsNone(evidence(dict(title='黃', reading='き'), {'黄': []}))
        lex = {'橋': [['a', '橋', '名詞-普通名詞-一般', 'ハシ', '', '', ['qkana']],
                     ['b', '橋', '名詞-固有名詞', 'ハシ', '', '', ['novel']]]}
        self.assertFalse(evidence(dict(title='橋', reading='はし'), lex)['unambiguous'])

    def test_noun_label_and_body_need_separate_evidence(self):
        from scripts.scan_auto import propose_genkai
        def check(text):
            return dict(readings=[dict(text=text)])
        lines = [[20, 10, 80, 137, 'はな'], [30, 140, 66, 200, '〓'], [22, 202, 76, 370, '草ノ名。']]
        images = {'992954/7': dict(sha='sha', lines=lines)}
        row = dict(page=7, reason='literal_body_or_sense_boundary', overlaps={}, boxes=[[7,0],[7,1],[7,2]],
                   checks=list(map(check, ['はな', '(名)', '草ノ名。'])), title='', reading='はな', excerpt='草ノ名。')
        verified = dict(examples=50, odd=25, even=25)
        parts, edits, holds = propose_genkai(row, images, verified)
        self.assertFalse(holds)
        self.assertEqual(parts[1]['quote'], '（名）')
        self.assertEqual(edits['1']['before'], '〓')
        for changes in [dict(overlaps={'9':'旧項目'}), dict(excerpt='現代語の説明'),
                        dict(title='花'), dict(reason='editorial_hold'), dict(unlocated=True)]:
            self.assertTrue(propose_genkai(row | changes, images, verified)[2])
        self.assertTrue(propose_genkai(row, images, dict(verified, errors=1))[2])

    def test_marker_votes_cannot_exclude_uncertain_headword(self):
        from scripts.scan_auto import resolve
        row = dict(pid='3439535', key='m', page=66, receipt='r', marker=[230,200,30,20],
                   title='', overlaps={}, note='小字だが字形未確定')
        images = {'3439535/66':dict(w=500,h=980,sha='sha')}
        score = dict(selected=100,errors=0,scores={'m':.01})
        self.assertEqual(resolve(row, images, {}, score)[0]['action'], 'hold')
        row['note'] = '片仮名注記で独立見出し扱いしない。'
        decision = resolve(row, images, {}, score)[0]
        self.assertEqual(decision['action'], 'non_headword')
        self.assertNotIn('inspected', decision)
        self.assertEqual(resolve(row, images, {}, dict(score,errors=1))[0]['action'], 'hold')


class ScanTransactionTests(TestCase):
    def test_only_listed_changes_are_checked(self):
        from scripts.scan_transaction import changed_lines
        before = dict(key='changed', result='editorial_hold', dictionary='genkai')
        after = dict(before, result='ready')
        batch = dict(decisions=[dict(key='changed', action='transcribe')])
        def raw(row):
            return (json.dumps(row)+'\n').encode()
        common = raw(dict(key='same', result='ready'))
        self.assertEqual(changed_lines(common+raw(before), common+raw(after), batch), raw(after))
        for wrong in (before, dict(after, key='other'), dict(after, dictionary='setsuyo')):
            with self.assertRaises(ValueError):
                changed_lines(raw(before), raw(wrong), batch)
        with self.assertRaises(ValueError):
            changed_lines(common+raw(before),raw(after),batch)

    def test_reject_unexpected_legacy_update(self):
        from scripts.scan_transaction import verify_scope
        prior = dict(registered=[dict(id='1', key='prior')])
        batch = dict(decisions=[dict(key='changed', action='transcribe')])
        report = dict(status='applied', registered=[dict(id='2', key='changed')], retained=prior['registered'],
                      conflicts={}, withdrawn=[], enriched=[], redirects={}, indexed_tail_archives={})
        verify_scope(report, prior, batch)
        for update in [dict(retained=[]), dict(withdrawn=[1]), dict(registered=[]), dict(conflicts={'a':['b']})]:
            with self.assertRaises(ValueError):
                verify_scope(report | update, prior, batch)

    @patch('scripts.scan_review.subprocess.run')
    def test_all_holds_do_not_open_writer(self, run):
        review.rehearse(1, dict(auto=dict(ready=0)))
        run.assert_not_called()
