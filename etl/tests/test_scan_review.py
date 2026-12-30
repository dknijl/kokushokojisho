import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import select
import shutil
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from scripts import cleanup_scan_images as cleanup
from scripts import scan_delta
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

    def test_setsuyo_re_review_replaces_only_the_confirmed_hold(self):
        from scripts import prepare_editorial_registration as registration

        previous = dict(key='hold', page=77, dictionary='setsuyo', receipt='receipt.json',
                        receipt_sha256='sha', receipt_ordinal=3, review_status='保留',
                        result='registration_hold')
        addition = dict(previous, result='ready')
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'holds.json'
            original = {'hold': {'detail_sha256': 'earlier'}, 'other': {'detail_sha256': 'untouched'}}
            path.write_text(json.dumps(original))
            with patch.object(registration, 'SETSUYO_REGISTRATION_HOLDS', path):
                result = registration.setsuyo_remaining_registration_holds({'hold': original['hold']})
                self.assertEqual(result, {'other': original['other']})
                with self.assertRaisesRegex(ValueError, 'hold changed'):
                    registration.setsuyo_remaining_registration_holds({'hold': {'detail_sha256': 'stale'}})
            self.assertEqual(json.loads(path.read_text()), original)
        self.assertEqual(list(scan_delta.merge(
            [previous], {'hold': addition}, [{'key': 'hold', 'action': 'headword'}])), [addition])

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


@skipUnless(shutil.which('rg'), 'requires ripgrep for editorial evidence lookup')
class ScanCleanupTests(TestCase):
    def test_preserves_evidence_and_checks_download_before_deleting(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            folder = root / 'data/processed/genkai-992954'
            folder.mkdir(parents=True)
            batches = root / 'data/raw/batches'
            batches.mkdir(parents=True)
            batch = b'{"source":{"provider":"ndl","rights":"PDM","external_id":"992954"}}'
            batch_id = sha256(batch).hexdigest()
            (batches / f'{batch_id}.json').write_bytes(batch)
            old = time.time() - 8 * 86400
            cutoff = old + 86400
            urls = {}
            receipts = {}
            bodies = {}
            for page in range(1, 10):
                image = folder / f'{page}.jpg'
                body = b'\xff\xd8\xff' + bytes([page]) + b'\xff\xd9'
                image.write_bytes(body)
                if page != 9:
                    os.utime(image, (old, old))
                urls[page] = f'https://dl.ndl.go.jp/api/iiif/992954/R{page:07d}/full/full/0/default.jpg'
                bodies[urls[page]] = body
                receipts[page] = dict(url=urls[page], sha256=sha256(body).hexdigest(), batch_id=batch_id,
                                      ocr_sha256='a' * 64, canvas=f'https://dl.ndl.go.jp/api/iiif/992954/canvas/{page}')
                if page != 8:
                    image.with_suffix('.iiif.json').write_text(json.dumps(receipts[page]))

            (folder / '4.jpg.keep').touch()
            (folder / '7.jpg').write_bytes(b'XXXXXX')
            os.utime(folder / '7.jpg', (old, old))
            evidence = root / '.runtime/dictionary-editorial-test/accepted.jsonl.gz'
            evidence.parent.mkdir(parents=True)
            evidence.write_bytes(gzip.compress(json.dumps(dict(image_sha256=receipts[2]['sha256'])).encode()))
            (evidence.parent / 'approved.json').write_text(json.dumps(dict(image='data/processed/genkai-992954/3.jpg')))

            def get(url):
                if url == urls[5]:
                    raise OSError('network unavailable')
                if url == urls[6]:
                    return bodies[urls[4]], {}
                return bodies[url], {}

            client = Mock()
            client.get.side_effect = get
            with patch.object(cleanup, 'scan_client', return_value=client):
                preview = cleanup.clean_originals(root, cutoff, apply=False)
                self.assertEqual((preview['files'], preview['referenced']), (4, 2))
                self.assertEqual(len(list(folder.glob('*.jpg'))), 9)
                client.get.assert_not_called()
                report = cleanup.clean_originals(root, cutoff, apply=True)
                self.assertEqual(report, dict(files=1, bytes=6, referenced=2, unavailable=2))

            self.assertEqual({p.name for p in folder.glob('*.jpg')}, {f'{n}.jpg' for n in range(2, 10)})
            self.assertEqual(json.loads((folder / '1.iiif.json').read_bytes()), receipts[1])
            with (patch.object(cleanup, 'ROOT', root), patch.object(cleanup, 'scan_client', return_value=client),
                  patch('builtins.print')):
                cleanup.restore_originals([folder / '1.jpg'])
            self.assertEqual((folder / '1.jpg').read_bytes(), bodies[urls[1]])
            with (patch.object(cleanup, 'ROOT', root), patch.object(cleanup, 'scan_client') as remote,
                  patch('builtins.print') as reported):
                cleanup.restore_originals([folder / '1.jpg', folder / '1.jpg'])
                reported.assert_called_once_with((folder / '1.jpg').relative_to(root), flush=True)
                with self.assertRaisesRegex(ValueError, 'Cached scan differs from its receipt'):
                    cleanup.restore_originals([folder / '7.jpg'])
                remote.assert_not_called()
                self.assertEqual((folder / '7.jpg').read_bytes(), b'XXXXXX')

            previous = root / 'previous-review'
            previous.mkdir()
            (previous / 'copy.jpg').write_bytes(bodies[urls[1]])
            approval = previous / 'approved.json'
            approval.write_text(json.dumps({'images':[{'file':'copy.jpg', 'sha256':receipts[1]['sha256']}]}))
            (folder / '1.jpg').unlink()
            with (patch.object(cleanup, 'ROOT', root), patch.object(cleanup, 'scan_client') as remote,
                  patch('builtins.print')):
                cleanup.restore_originals([folder / '1.jpg'], [approval])
                remote.assert_not_called()
            self.assertEqual((folder / '1.jpg').read_bytes(), bodies[urls[1]])

            digest = receipts[1]['sha256']
            archive = root / 'blobs'
            original = archive / digest[:2] / digest
            original.parent.mkdir(parents=True)
            original.write_bytes(bodies[urls[1]])
            (previous / 'copy.jpg').write_bytes(bodies[urls[4]])
            (folder / '1.jpg').unlink()
            with (patch.object(cleanup, 'ROOT', root), patch.object(cleanup, 'scan_client') as remote,
                  patch('builtins.print')):
                cleanup.restore_originals([folder / '1.jpg'], [approval], [archive])
                remote.assert_not_called()
            self.assertEqual((folder / '1.jpg').read_bytes(), bodies[urls[1]])

            from urllib.error import URLError

            (folder / '1.jpg').unlink()
            transient = Mock()
            transient.get.side_effect = [URLError(ConnectionResetError()), (bodies[urls[1]], {})]
            with (patch.object(cleanup, 'ROOT', root), patch.object(cleanup, 'scan_client', return_value=transient),
                  patch('builtins.print')):
                cleanup.restore_originals([folder / '1.jpg'])
            self.assertEqual(transient.get.call_count, 2)
            self.assertEqual((folder / '1.jpg').read_bytes(), bodies[urls[1]])

            (folder / '1.jpg').unlink()
            (folder / '5.jpg').unlink()
            with (patch.object(cleanup, 'ROOT', root), patch.object(cleanup, 'scan_client', return_value=client),
                  patch('builtins.print') as reported, self.assertRaisesRegex(OSError, 'network unavailable')):
                cleanup.restore_originals([folder / '5.jpg', folder / '1.jpg'], blob_stores=[archive])
            reported.assert_called_once_with((folder / '1.jpg').relative_to(root), flush=True)
            self.assertEqual((folder / '1.jpg').read_bytes(), bodies[urls[1]])
            self.assertFalse((folder / '5.jpg').exists())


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


class WholeQueueProofTests(TestCase):
    @skipUnless(hasattr(select, 'kqueue'), 'local vnode monitoring is required')
    def test_recreated_input_invalidates_the_full_queue_proof(self):
        from scripts import editorial_review_queue as queue

        with TemporaryDirectory() as directory:
            folder = Path(directory)
            snapshot = folder/'snapshot.jsonl'
            pages = folder/'pages.jsonl'
            plan = folder/'plan.jsonl'
            output = folder/'scan-packets.jsonl'
            for path in (snapshot, pages, plan, output):
                path.write_bytes(b'old\n')
            args = SimpleNamespace(snapshot=snapshot, source_pages=pages, editorial_plan=plan,
                jirin_review=[], facsimile_review=[], section_review=None, rescan_review=None,
                published_senses=None)
            checksum = sha256(output.read_bytes()).hexdigest()
            reports = []

            def requests():
                request = json.dumps(dict(proof_sha256=reports[0]['proof_sha256']))
                yield request
                original = plan.stat()
                replacement = folder/'replacement.jsonl'
                replacement.write_bytes(b'new\n')
                os.utime(replacement, ns=(original.st_atime_ns, original.st_mtime_ns))
                replacement.replace(plan)
                yield request

            summary = dict(scan_packets=1, packets_sha256=checksum)
            with patch.object(queue, 'write_review', return_value=(summary, [(output, checksum)])) as build:
                queue.serve_review(args, requests(), reports.append)
            self.assertEqual([row['status'] for row in reports], ['sealed','passed','stale'])
            build.assert_called_once_with(args)

    def test_public_sense_reuses_exact_original_ranges_and_keeps_other_editions(self):
        from scripts import editorial_review_queue as queue
        from scripts.editorial_public_senses import index_public_senses

        with TemporaryDirectory() as directory:
            root = Path(directory)
            sources = {('992954',1):dict(text='葉（秋）深い山',url='genkai',canvas='ga',sha256='ga'),
                       ('863016',1):dict(text='深山。山の奥。',url='jirin',canvas='ji',sha256='ji')}
            proof = root/'senses.jsonl'
            sense = dict(source_id='992954',page=1,start=4,end=7,raw='深い山',printed='深い山',
                         entry_id='1',sense_id='2',headword='深山',reading='シンザン',definition='深い山')
            proof.write_text(json.dumps(sense,ensure_ascii=False)+'\n')
            snapshot = root/'queue.jsonl'
            origin = dict(source_id='992954',page=1,id='origin',url='genkai',category='region',
                          headword='',reading='',body='深い山',citations=[dict(page=1,start=4,end=7)])
            neighboring = dict(origin,id='neighbor',body='）深い山',citations=[dict(page=1,start=3,end=7)])
            comparison = dict(source_id='863016',page=1,id='other',url='jirin',category='headword',
                              headword='深山',reading='しんざん',body='山の奥。',citations=[
                                  dict(page=1,start=0,end=2,quote='深山')])
            snapshot.write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n'
                                        for row in (origin,neighboring,comparison)))
            references = []
            packets, counts = queue.build(snapshot,sources,set(),set(),
                public_senses=index_public_senses(proof,sources),public_references=references)
            self.assertEqual(counts['992954','covered_by_public_sense'],1)
            self.assertEqual(counts['863016','with_public_comparisons'],1)
            self.assertEqual([t['id'] for tasks in packets.values() for t in tasks],['neighbor','other'])
            self.assertEqual([r['kind'] for r in references],['same_source','comparison'])
            self.assertEqual(references[0]['senses'][0]['definition'],'深い山')
