import json
from io import BytesIO
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from kokusho_etl.storage import digest
from scripts.check_editorial_registration_http import changed_keys, check, inventory, rpc
from scripts.stage_editorial_registration import check_public_search, conflicts, stable_id


def snapshot(*candidates, hashes=None):
    plan = b'\n'.join(json.dumps(row).encode() for row in candidates)
    rows = [dict(key=r['key'], id=stable_id(r['key']), detail_sha256=(hashes or {}).get(r['key'], 'old'))
            for r in candidates if r['result'] == 'ready']
    return plan, dict(status='verified', plan_sha256=digest(plan), registered=rows)


class RegistrationChecks(unittest.TestCase):
    def setUp(self):
        self.a = dict(key='a', headword='秋', dictionary='genkai', result='ready', senses=[])
        self.b = dict(self.a, key='b', headword='夏')

    def test_default_checks_every_heading_and_incremental_checks_changed_digest(self):
        old = snapshot(self.a, self.b)
        new = snapshot(self.a, self.b, hashes={'b': 'new'})
        call = Mock(return_value=[dict(id=stable_id('a')), dict(id=stable_id('b'))])
        self.assertEqual(check(call, *new)['queries'], 2)
        call.reset_mock()
        report = check(call, *new, since=old)
        self.assertEqual((report['scope'], report['total_entries'], report['found_entries']), ('changes', 2, 1))
        self.assertEqual(call.call_count, 1)
        self.assertEqual(call.call_args.kwargs['q'], '夏')
        call.reset_mock()
        self.assertEqual(check(call, *new, since=new)['queries'], 0)
        call.assert_not_called()

    def test_missing_new_result_fails(self):
        report = check(Mock(return_value=[]), *snapshot(self.a), since=snapshot(dict(self.a, result='editorial_hold')))
        self.assertEqual(report['status'], 'missing_search_results')
        self.assertEqual(report['found_entries'], 0)

    def test_changed_split_rechecks_other_members(self):
        for field in ('legacy_ocr_partition', 'indexed_tail_split'):
            pair = [dict(row, **{field: dict(previous_id='1')}) for row in (self.a, self.b)]
            new = snapshot(*pair, hashes={'b': 'new'})
            self.assertEqual(changed_keys(*inventory(*new), new[1], snapshot(*pair)), {'a', 'b'})

    def test_withdrawals_and_new_exclusions_must_be_hidden(self):
        row = dict(self.a, dictionary='setsuyo')
        for result in ('registration_hold', 'excluded_non_headword'):
            new = snapshot(dict(row, result=result))
            with self.assertRaisesRegex(ValueError, 'remains visible'):
                check(Mock(return_value={'id': stable_id('a')}), *new, since=snapshot(row))

    def test_bad_baseline_and_unexplained_removal_fail_before_search(self):
        old = snapshot(self.a)
        for invalid in [(old[0], dict(old[1], plan_sha256='wrong')), snapshot(self.b),
                        (old[0], dict(old[1], status='preview'))]:
            with self.assertRaises(ValueError):
                check(Mock(), *old, since=invalid)
        with self.assertRaisesRegex(ValueError, 'removal'):
            check(Mock(), *snapshot(dict(self.a, result='editorial_hold')), since=old)

    @patch('scripts.stage_editorial_registration.verify_search')
    def test_anonymous_details_checked_in_order_across_batch_boundary(self, verify):
        items = [dict(detail=dict(id=str(i), machine_extraction={'citations': [{'source_id': 'other'}]}))
                 for i in range(257)]
        conn = Mock()
        conn.execute.side_effect = [None, items[:256], items[256:], None]
        check_public_search(conn, items)
        self.assertEqual(conn.execute.call_count, 4)
        conn.execute.side_effect = [None, items[:256], items[:1], None]
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            check_public_search(conn, items)
        conn.execute.assert_called_with('RESET ROLE')

    def test_empty_batch_has_no_conflict_scan(self):
        conn = Mock()
        self.assertEqual(conflicts(conn, []), {})
        conn.execute.assert_not_called()

    @patch('scripts.check_editorial_registration_http.sleep')
    @patch('scripts.check_editorial_registration_http.urlopen')
    def test_search_timeout_retries_are_bounded(self, fetch, sleep):
        def failure(message):
            return HTTPError('http://localhost', 500, 'error', {}, BytesIO(message))

        timeout = b'canceling statement due to statement timeout'
        fetch.side_effect = [failure(timeout), BytesIO(b'[]')]
        self.assertEqual(rpc(3000, 'search_entries', q='夏'), [])
        sleep.assert_called_once()
        fetch.reset_mock()
        fetch.side_effect = [failure(timeout) for _ in range(3)]
        with self.assertRaisesRegex(RuntimeError, 'statement timeout'):
            rpc(3000, 'search_senses', q='夏')
        self.assertEqual(fetch.call_count, 3)
        fetch.side_effect = [failure(b'invalid query')]
        with self.assertRaisesRegex(RuntimeError, 'invalid query'):
            rpc(3000, 'search_entries', q='夏')


class DictionaryRegistrationChecks(unittest.TestCase):
    def test_duplicate_or_missing_extraction_identity_fails_closed(self):
        from scripts.check_coordinate_import import selected_rows
        conn = Mock()
        row = dict(pid='863016', detail=dict(extraction_id='a'))
        for keys, rows in [([], []), (['a'], []), (['a', 'a'], [row]), (['a', 'b'], [row, row])]:
            conn.execute.return_value.fetchall.return_value = rows
            with self.assertRaises(ValueError):
                selected_rows(conn, keys)

    @patch('scripts.check_coordinate_import.rpc')
    def test_homographs_share_search_and_lookup_but_verify_each_detail(self, rpc):
        from scripts.check_coordinate_import import verify_group
        entries = {k: dict(id=k, headword='花') for k in ('1', '2')}
        first = [entries['1']] + [dict(id='other')] * 49
        rpc.side_effect = [*entries.values(), first, [entries['2']],
                           dict(candidates=[dict(entry_id='1', headword='花')], truncated=True)]
        self.assertEqual(verify_group((('863016', '花'), entries)), [('2', '花')])
        self.assertEqual(rpc.call_args_list[3].kwargs['page_offset'], 50)
        self.assertEqual(rpc.call_count, 5)

    @patch('scripts.check_coordinate_import.rpc')
    @patch('scripts.check_coordinate_import.connect')
    def test_krm_checks_source_key_and_display_heading(self, connect, rpc):
        from scripts.check_coordinate_import import check
        detail = dict(id='1', extraction_id='krm:F00001', headword='人', transcription=dict(entry_id='F00001'))
        conn = connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchall.return_value = [dict(pid='2586891', detail=detail)]
        rpc.side_effect = [detail, [detail], dict(candidates=[dict(entry_id='1', headword='人')])]
        self.assertEqual(check(['krm:F00001'])['verified_entries'], 1)
        self.assertEqual(rpc.call_args_list[1].kwargs['q'], 'F00001')
        self.assertEqual(rpc.call_args_list[2].kwargs['q'], 'F00001')

    def test_snapshot_forms_keep_original_order_and_length_filter(self):
        from kokusho_etl.publishing import snapshot_forms
        detail = dict(id='7', headword='花', reading='はな', forms=[
            dict(text='花', type='headword', evidence={'source': 'secondary'}),
            dict(text='長' * 33, type='variant'), dict(text='', type='variant')])
        rows = list(snapshot_forms([detail]))
        self.assertEqual([r[:3] for r in rows], [(7, '花', 'headword'), (7, 'はな', 'reading'), (7, '花', 'headword')])
        self.assertEqual(rows[0][-1].obj, {})
        self.assertEqual(rows[-1][-1].obj, {'source': 'secondary'})


class EditorialEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.detail = dict(id='18', headword='花')
        self.alias = dict(self.detail, previous_entry_id='11')
        self.rows = [dict(id='18', key='a', detail_sha256=digest(json.dumps(
            self.detail, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode()))]
        self.candidates = {'a': dict(legacy_ocr_merge=dict(previous_id='11'))}
        self.release = dict(checked_legacy_archives=1, checked_indexed_tail_splits=0,
                            redirects={'11': '18'}, indexed_tail_archives={})

    def verify(self, rows, previous=None):
        import gzip
        from scripts.check_editorial_chain import verify_details
        raw = gzip.compress(b''.join(json.dumps(dict(id=k, actual=v)).encode() + b'\n' for k, v in rows))
        return verify_details(raw, self.candidates, self.rows, self.release, previous or {})

    def test_reuse_does_not_hide_changed_receipt_or_redirect(self):
        rows = [('18', self.detail), ('11', self.alias)]
        previous = self.verify(rows)
        self.assertEqual(self.verify(rows[::-1], previous), previous)
        for wrong in [rows[:1], rows + rows[:1], [('18', self.detail), ('11', dict(self.alias, id='19'))],
                      [('18', self.detail), ('11', dict(self.alias, headword='葉'))]]:
            with self.assertRaises(ValueError):
                self.verify(wrong, previous)
        self.rows[0]['detail_sha256'] = 'wrong'
        with self.assertRaises(ValueError):
            self.verify(rows, previous)

    def test_search_delta_must_cover_exclusions_and_follow_previous_plan(self):
        from scripts.check_editorial_chain import check_search
        candidates = {'a': dict(result='ready'), 'b': dict(result='excluded_non_headword')}
        report = dict(status='passed', anonymous=True, scope='changes', plan_sha256='now',
                      previous_plan_sha256='then', total_entries=1, expected_entries=1, found_entries=1,
                      failures=[], queries=1, checked_withdrawals=0, checked_excluded_non_headwords=1)
        args = dict(plan_sha256='now'), 'then', candidates, self.rows, set(candidates)
        self.assertEqual(check_search(report, *args), 1)
        for change in [dict(previous_plan_sha256='other'), dict(checked_excluded_non_headwords=0),
                       dict(queries=0), dict(scope='full'), dict(failures=[1])]:
            with self.assertRaises(ValueError):
                check_search(report | change, *args)

    def test_replay_rejects_missing_records_and_resets_role(self):
        from scripts.stage_editorial_registration import verify_replayed_search
        conn = Mock()
        conn.execute.side_effect = [None, [], None]
        with self.assertRaisesRegex(ValueError, 'Missing or changed'):
            verify_replayed_search(conn, self.rows)
        conn.execute.assert_called_with('RESET ROLE')

    def test_preview_application_replay_disagreement(self):
        from scripts.check_editorial_chain import release_checks
        preview = dict(status='preview', conflicts={}, registered=self.rows)
        applied = dict(preview, status='applied', unregistered_checks={}, checked_legacy_archives=0,
                       checked_indexed_tail_splits=0)
        replay = dict(applied, status='verified')
        release_checks(preview, applied, replay)
        with self.assertRaises(ValueError):
            release_checks(dict(preview, registered=[]), applied, replay)
        with self.assertRaises(ValueError):
            release_checks(preview, applied, dict(replay, checked_legacy_archives=1))

    def test_application_after_registration_rehearsal(self):
        from scripts.check_editorial_chain import release_checks
        retained = [dict(id='12', key='earlier', detail_sha256='unchanged')]
        baseline = dict(status='verified', plan_sha256='previous', conflicts={},
                        registered=retained, excluded_non_headwords=3)
        applied = dict(status='applied', plan_sha256='next', conflicts={},
                       registered=self.rows, retained=retained, excluded_non_headwords=4,
                       redirects={}, enriched=[], withdrawn=[], indexed_tail_archives={})
        rehearsal = dict(status='rolled_back', plan_sha256='next', baseline='previous',
                         scope='anonymous SQL in isolation transaction', written=1,
                         verified=1, excluded=1, queries=1)
        for trial in (rehearsal, dict(rehearsal, registered=self.rows)):
            release_checks(trial, applied, dict(applied, status='verified'), baseline)
        for wrong in (dict(rehearsal, baseline='other'), dict(rehearsal, plan_sha256='other'),
                      dict(rehearsal, verified=0), dict(rehearsal, excluded=0),
                      dict(rehearsal, registered=[])):
            with self.assertRaises(ValueError):
                release_checks(wrong, applied, dict(applied, status='verified'), baseline)
        for wrong in (dict(applied, retained=[]), dict(applied, redirects={'11': '18'})):
            with self.assertRaises(ValueError):
                release_checks(rehearsal, wrong, dict(wrong, status='verified'), baseline)

    @patch('scripts.verify_editorial_release.run')
    def test_live_verification_rejects_future_baseline(self, run):
        from scripts.verify_editorial_release import verify
        with self.assertRaises(ValueError):
            verify(None, 100, 101, None, 1)
        run.assert_not_called()


class IncrementalPerformanceChecks(unittest.TestCase):
    def test_plan_cache_reuses_only_unchanged_rows(self):
        cache = {}
        a = dict(key='a', result='ready', headword='松')
        b = dict(key='b', result='ready', headword='梅')
        old, _ = inventory(*snapshot(a, b), line_cache=cache)
        current, _ = inventory(*snapshot(dict(b, headword='竹'), a), line_cache=cache)
        self.assertIs(old['a'], current['a'])
        self.assertEqual(current['b']['headword'], '竹')
        self.assertEqual(len(cache), 2)
        with self.assertRaises(ValueError):
            inventory(*snapshot(a, a), line_cache=cache)

    def test_resume_rejects_missing_or_changed_evidence(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from scripts.check_editorial_chain import resume_steps
        with TemporaryDirectory() as directory:
            root = Path(directory)
            names = [f'codex-registration-{kind}-v1.json' for kind in
                     ('replayed', 'applied', 'preview', 'http', 'frontend', 'reference-search')]
            names += ['codex-registration-plan-v1.jsonl', 'codex-registration-detail-responses-v1.jsonl.gz']
            for name in names:
                (root/name).write_bytes(b'{"status":"preview"}')
            step = dict(version=1, scope='full', sha256={n:digest((root/n).read_bytes()) for n in names})
            prior = root/'codex-verified-chain-v1.json'

            def save():
                prior.write_text(json.dumps(dict(status='passed',scope='saved evidence only',steps=[step])))
                return digest(prior.read_bytes())

            sha = save()
            self.assertEqual(resume_steps(root, 1, 2, sha), [step])
            with self.assertRaisesRegex(ValueError, 'digest'):
                resume_steps(root, 1, 2, 'stale')
            (root/names[-1]).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Changed evidence'):
                resume_steps(root, 1, 2, sha)
            del step['sha256'][names[-1]]
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                resume_steps(root, 1, 2, save())

    def test_active_capture_still_fetches_predecessors_and_redirects(self):
        from scripts.export_editorial_registration_details import anonymous_details
        conn = Mock()
        conn.execute.return_value = [dict(id='3',actual=dict(id='3')),
                                     dict(id='4',actual=dict(id='1',previous_entry_id='4'))]
        candidates = {'x':dict(indexed_tail_split=dict(previous_id='3')),
                      'y':dict(legacy_ocr_merge=dict(previous_id='4'))}
        entries = [dict(id='2'),dict(id='1')]
        active = {'1':dict(id='1'), '2':dict(id='2')}
        rows = list(anonymous_details(conn,candidates,entries,active=active))
        self.assertEqual([r['id'] for r in rows], ['2','1','3','4'])
        self.assertEqual(conn.execute.call_args.args[1], (['3','4'],))
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            list(anonymous_details(conn,candidates,entries,active={}))
        active['2']['previous_entry_id'] = '1'
        with self.assertRaisesRegex(ValueError, 'Wrong anonymous'):
            list(anonymous_details(conn,candidates,entries,active=active))

    def test_reference_checks_reject_nonunique_or_missing_targets(self):
        from scripts.stage_editorial_registration import check_source_pages
        for matches in ([], [dict(key='one'),dict(key='one')]):
            conn = Mock()
            conn.execute.side_effect = [[dict(id='992954'),dict(id='3439535')], [], Mock(fetchall=lambda: matches)]
            with self.assertRaisesRegex(ValueError, 'missing or ambiguous'):
                check_source_pages(conn, [dict(indexed_reference=dict(index_id='one'))])

    def test_variant_mismatch_identifies_the_row(self):
        from scripts.stage_editorial_registration import check_source_pages
        conn = Mock()
        conn.execute.side_effect = [[dict(id='992954'),dict(id='3439535')], [],
                                    Mock(fetchone=lambda: dict(key='bad'))]
        with self.assertRaisesRegex(ValueError, 'bad'):
            check_source_pages(conn, [dict(key='good',headword='梅',draft_headword='梅'),
                                      dict(key='bad',headword='梅',draft_headword='竹')])
        self.assertEqual(conn.execute.call_count, 3)
