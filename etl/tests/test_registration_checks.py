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
