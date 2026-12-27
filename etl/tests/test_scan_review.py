import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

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

    def test_merge_is_additive_and_does_not_modify_ledger(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'ledger.json'
            path.write_text('{"old":1}')
            self.assertEqual(with_scan_additions(path, {'new': 2}), {'old': 1, 'new': 2})
            with self.assertRaises(ValueError):
                with_scan_additions(path, {'old': 3})
            self.assertEqual(json.loads(path.read_text()), {'old': 1})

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
