import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from kokusho_etl.storage import canonical, digest
from scripts.check_dainihon_candidate_owners import selected_ranges
from scripts.check_editorial_registration_http import changed_keys, check, inventory, rpc
from scripts.genkai_transcription_hints import find_sense, scoped_lines
from scripts.reconcile_kagaku_headings import reconcile
from scripts.register_facsimile_review import (
    check_candidate_heading_anchor, load_review, published_heading_overlap, separate_conflicting_fields,
    shared_heading_spans,
)
from scripts.stage_editorial_registration import check_public_search, conflicts, stable_id
from scripts import supplement_facsimile_fields
from scripts.audit_genkai_heading_bindings import heading_candidates
from scripts.supplement_facsimile_fields import supplement


def snapshot(*candidates, hashes=None):
    plan = b'\n'.join(json.dumps(row).encode() for row in candidates)
    rows = [dict(key=r['key'], id=stable_id(r['key']), detail_sha256=(hashes or {}).get(r['key'], 'old'))
            for r in candidates if r['result'] == 'ready']
    return plan, dict(status='verified', plan_sha256=digest(plan), registered=rows)


class RegistrationChecks(unittest.TestCase):
    def setUp(self):
        self.a = dict(key='a', headword='秋', dictionary='genkai', result='ready', senses=[])
        self.b = dict(self.a, key='b', headword='夏')

    def test_dainihon_owner_probe_retains_scope_and_deduplicates_ocr_ranges(self):
        key = '1870620_190_1329_582'
        heading = dict(page=190, start=3, end=9, quote='いろめいしょ')
        draft = dict(page=190, start=9, end=12, quote='色名所')
        candidate = dict(id=key, source_id='1870620', page=190, entry_citations=[heading],
                         citations=[heading, draft, draft],
                         geometry=dict(source_page_sha256='source',
                                       locations=[dict(candidate_ids=[key], citation=heading)]))
        card = dict(key=key, source_id='1870620', page=190, ocr_sha256='source',
                    nearby=[dict(a=9, b=12, quote='色名所'), dict(a=12, b=15, quote='遊所。')])
        self.assertEqual([(r['kind'], r['quote']) for r in selected_ranges([candidate], [card])],
                         [('heading', 'いろめいしょ'), ('draft', '色名所'), ('window', '遊所。')])
        with self.assertRaisesRegex(ValueError, 'Different Dainihon review window'):
            selected_ranges([candidate], [dict(card, ocr_sha256='changed')])

    def test_shared_heading_requires_a_pinned_suffix_and_its_own_marker(self):
        citation = dict(source_id='2538644', page=22, canvas_id='canvas', bbox=[200, 300, 80, 500],
                        span_start=90, span_end=93, quote='京大夫', evidence_kind='ndl_ocr')
        owner = dict(headword='京大夫', machine_extraction=dict(fields=[
            dict(name='headword', values=[dict(citations=[citation])]),
        ]))
        suffix = dict(raw_text='京大夫', page=22, iiif_canvas_id='canvas', image_region=citation['bbox'],
                      char_start=90, char_end=93)
        prefix = dict(raw_text='左', page=22, image_region=[230, 130, 75, 160])
        row = dict(key='kagakushu:2538644_22:red:260:118', source_id='2538644', page=22,
                   marker_point=[260, 118], fields=dict(headword=[dict(source_segments=[prefix, suffix])]),
                   shared_heading=dict(owner_id='31', detail_sha256=digest(canonical(owner))))
        conn = Mock()
        conn.execute.return_value.fetchone.return_value = {'detail': owner}
        self.assertEqual(list(shared_heading_spans(conn, [row])),
                         [(row['key'], '2538644', 22, 200, 300, 280, 800, 90, 93, '京大夫')])
        with self.assertRaisesRegex(ValueError, 'marker'):
            list(shared_heading_spans(conn, [dict(row, marker_point=[261, 118])]))
        with self.assertRaisesRegex(ValueError, 'range'):
            bad = dict(suffix, char_start=89)
            list(shared_heading_spans(conn, [dict(row, fields=dict(headword=[dict(source_segments=[prefix, bad])]))]))
        conn.execute.return_value.fetchone.return_value = {'detail': dict(owner, headword='京大亮')}
        with self.assertRaisesRegex(ValueError, 'owner changed'):
            list(shared_heading_spans(conn, [row]))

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
    def test_genkai_transcription_hint_preserves_ocr_offsets_and_cited_scope(self):
        first = dict(box=1,a=20,b=24,raw_text='原 文、',rect=[120,300,180,450],receipt=True)
        second = dict(box=2,a=24,b=26,raw_text='續ク',rect=[45,20,100,150],receipt=False)
        text, positions = scoped_lines(dict(g={'key':'GENKAI:0'},boxes=[first,second]))
        hint = find_sense('原文、續ク',text,positions)
        self.assertEqual(hint['status'],'unique_ocr_match')
        self.assertEqual([(p['box'],p['start'],p['end'],p['ocr']) for p in hint['parts']],
                         [(1,0,4,'原 文、'),(2,0,2,'續ク')])
        self.assertEqual(find_sense('續ク',text,positions)['status'],'outside_cited_lines')
        self.assertEqual(find_sense('原文',text+text,positions+positions)['status'],'ambiguous')
        broken_text, broken_positions = scoped_lines(dict(g={'key':'GENKAI:0'},boxes=[
            first,dict(second,a=25,b=27)]))
        self.assertEqual(find_sense('原文、續ク',broken_text,broken_positions)['status'],'absent')

    def test_candidate_anchor_accepts_ocr_correction_and_rejects_another_heading(self):
        anchor = dict(page=349, bbox=[3842, 1425, 39, 93], start=20, end=23, quote='はい-')
        reading = dict(page=349, image_region=[3842, 1425, 39, 93], raw_text='はい',
                       ocr_ranges=[dict(char_start=20,char_end=23,raw_text='はい-')])
        row = dict(key='1870700_349_3842_1425', source_id='1870700', page=349,
                   candidate_heading_anchor=anchor,
                   fields={'reading': [dict(text='はい',source_segments=[reading])]})
        check_candidate_heading_anchor(row)
        for changed in (dict(reading, image_region=[3706, 1374, 75, 208]),
                        dict(reading, ocr_ranges=[dict(char_start=20,char_end=23,raw_text='ほい-')]),
                        dict(reading, page=350)):
            with self.subTest(citation=changed), self.assertRaisesRegex(ValueError, 'misses the candidate'):
                check_candidate_heading_anchor(dict(row,fields={'reading': [dict(source_segments=[changed])]}))

    def test_conflicting_definition_does_not_block_an_independently_cited_heading(self):
        anchor = dict(page=349, bbox=[3842, 1425, 39, 93], start=20, end=23, quote='はい-')
        reading = dict(page=349, image_region=anchor['bbox'], raw_text='はい',
                       ocr_ranges=[dict(char_start=20, char_end=23, raw_text='はい-')])
        heading = dict(page=349, image_region=[3842, 1550, 39, 100])
        row = dict(key='1870700_349_3842_1425', source_id='1870700', page=349,
                   candidate_heading_anchor=anchor, continuations=[dict(page=350)],
                   fields=dict(headword=[dict(source_segments=[heading])],
                               reading=[dict(source_segments=[reading])],
                               definition=[dict(source_segments=[dict(page=350)])]))
        def overlap(field):
            return dict(overlap_evidence=[dict(key=row['key'], evidence=dict(field=field))])
        partial = separate_conflicting_fields(row, overlap('definition'))
        self.assertEqual(set(partial['fields']), {'headword', 'reading'})
        self.assertEqual(partial['pending_fields'], {'definition': 'source_overlap'})
        self.assertEqual(partial['continuations'], [])
        self.assertIn('definition', row['fields'])
        self.assertIsNone(separate_conflicting_fields(row, overlap('reading')))
        self.assertIsNone(separate_conflicting_fields(row, overlap('headword')))
        self.assertIsNone(separate_conflicting_fields(row, dict(overlap('definition'), duplicate=[row['key']])))

    def test_facsimile_field_supplement_preserves_existing_heading_and_citations(self):
        heading = dict(name='headword',values=[dict(text='月',citations=[dict(id='1',quote='月')])])
        meaning = dict(name='definition',values=[dict(text='月光。',citations=[dict(id='1',quote='月光。')])])
        before = dict(id='12', extraction_id='scan-key', headword='月', reading=None, part_of_speech=None,
                      original_text='月', artifact_id='earlier', forms=[dict(text='月',type='headword')], senses=[],
                      machine_extraction=dict(engine='editorial-registration', raw_text='月', fields=[heading],
                                              citations=[dict(id='1',quote='月')],
                                              editorial_receipt=dict(receipt='earlier',pending_fields={
                                                  'definition':'要照合','reading':'傍訓未確定'})))
        definition = dict(id='1', definition_original='月光。')
        draft = dict(detail=dict(before,senses=[definition],artifact_id='new',machine_extraction=dict(
            fields=[heading,meaning],editorial_receipt=dict(receipt='new',pending_fields={'reading':'傍訓未確定'}))),
            record=dict(fields=dict(headword=[],definition=[])))
        actual = supplement(before,draft)
        detail = actual['detail']
        self.assertEqual(detail['id'], before['id'])
        self.assertEqual(detail['artifact_id'], before['artifact_id'])
        self.assertEqual(detail['forms'], before['forms'])
        self.assertEqual(detail['senses'], [definition])
        self.assertEqual(detail['machine_extraction']['citations'],
                         [dict(id='1',quote='月'),dict(id='2',quote='月光。')])
        self.assertEqual(detail['machine_extraction']['editorial_receipt']['pending_fields'],
                         {'reading':'傍訓未確定'})
        self.assertEqual(before['machine_extraction']['editorial_receipt']['pending_fields'],
                         {'definition':'要照合','reading':'傍訓未確定'})
        with self.assertRaisesRegex(ValueError,'confirmed field'):
            supplement(detail,draft)
        with self.assertRaisesRegex(ValueError,'replace existing senses'):
            supplement(dict(before,senses=[dict(id='1',definition_original='既存。')]),draft)

    def test_legacy_dainihon_definition_can_be_reviewed_without_a_pending_flag(self):
        heading = dict(name='headword', values=[dict(text='月', citations=[dict(source_id='1870620')])])
        meaning = dict(name='definition', values=[dict(text='月光。', citations=[])])
        old = dict(id='12', extraction_id='scan-key', headword='月', forms=[], senses=[], original_text='月',
                   machine_extraction=dict(engine='editorial-registration', definition_status='not_extracted',
                       raw_text='月', fields=[heading], citations=[],
                       editorial_receipt=dict(receipt_sha256='prior', pending_fields={'reading':'傍訓未確定'})))
        definition = dict(id='1', definition_original='月光。')
        draft = dict(detail=dict(old, senses=[definition], machine_extraction=dict(fields=[heading, meaning],
                         editorial_receipt=dict(pending_fields={'reading':'傍訓未確定'}))),
                     record=dict(fields=dict(definition=[])))
        detail = supplement(old, draft)['detail']
        self.assertEqual(detail['senses'], [definition])
        self.assertEqual(detail['machine_extraction']['editorial_receipt']['pending_fields'], {'reading':'傍訓未確定'})
        heading['values'][0]['citations'][0]['source_id'] = '2538644'
        with self.assertRaisesRegex(ValueError, 'lacks a pending field'):
            supplement(old, draft)
        proof = draft['detail']['machine_extraction']['editorial_receipt']
        proof['prior_definition_receipt'] = 'prior'
        self.assertEqual(supplement(old, draft)['detail']['senses'], [definition])
        proof['prior_definition_receipt'] = 'stale'
        with self.assertRaisesRegex(ValueError, 'Prior definition receipt changed'):
            supplement(old, draft)

    def test_iroha_reading_supplement_requires_the_published_heading_receipt(self):
        heading = dict(name='headword', values=[dict(text='紙錢', citations=[dict(source_id='3438233')])])
        reading = dict(name='reading', values=[dict(text='カミセニ', citations=[dict(quote='カミセニ')])])
        prior = 'a' * 64
        old = dict(id='12', extraction_id='iroha-test', headword='紙錢', reading=None,
                   forms=[], senses=[], original_text='紙錢',
                   machine_extraction=dict(engine='editorial-registration', raw_text='紙錢',
                       fields=[heading], citations=[], editorial_receipt=dict(receipt_sha256=prior)))
        stamp = dict(prior_reading_receipt=prior)
        draft = dict(detail=dict(old, reading='カミセニ', machine_extraction=dict(
                         fields=[heading, reading], editorial_receipt=stamp)),
                     record=dict(fields={'reading': []}))
        detail = supplement(old, draft)['detail']
        self.assertEqual(detail['reading'], 'カミセニ')
        self.assertEqual(detail['machine_extraction']['fields'][0], heading)
        self.assertEqual(detail['machine_extraction']['editorial_receipt'], dict(receipt_sha256=prior))
        with self.assertRaisesRegex(ValueError, 'Existing reading differs|lacks a pending field'):
            supplement(dict(old, reading='カミセン'), draft)
        stamp['prior_reading_receipt'] = 'b' * 64
        with self.assertRaisesRegex(ValueError, 'Prior reading receipt changed'):
            supplement(old, draft)
        stamp['prior_reading_receipt'] = prior
        heading['values'][0]['citations'][0]['source_id'] = '2538644'
        with self.assertRaisesRegex(ValueError, 'Prior reading receipt changed'):
            supplement(old, draft)

    def test_iroha_annotation_supplements_preserve_reading_and_reject_replacement(self):
        heading = dict(name='headword', values=[dict(text='風雲', citations=[dict(source_id='3438234')])])
        annotation = dict(name='annotations', values=[dict(text='天部', citations=[dict(quote='天部')])])
        prior = 'a' * 64
        extraction = dict(engine='editorial-registration', raw_text='風雲', fields=[heading],
                          citations=[], editorial_receipt=dict(receipt_sha256=prior))
        old = dict(id='12', extraction_id='iroha-test-annotation', headword='風雲', reading=None,
                   forms=[], senses=[], original_text='風雲', machine_extraction=extraction)
        receipt = dict(prior_annotation_receipt=prior)
        machine = dict(fields=[heading, annotation], editorial_receipt=receipt)
        draft = dict(detail=dict(old, machine_extraction=machine), record=dict(fields={'annotations': []}))
        updated = supplement(old, draft)['detail']
        self.assertEqual(updated['machine_extraction']['fields'], [heading, annotation])
        self.assertEqual(updated['machine_extraction']['field_supplements'][0]['fields'], ['annotations'])
        self.assertIsNone(updated['reading'])
        self.assertEqual(updated['senses'], [])

        receipt['prior_annotation_receipt'] = 'b' * 64
        with self.assertRaisesRegex(ValueError, 'Prior annotations receipt changed'):
            supplement(old, draft)
        receipt['prior_annotation_receipt'] = prior
        machine['fields'] = [heading, dict(annotation, values=[dict(text='別注')])]
        with self.assertRaisesRegex(ValueError, 'changed a confirmed field'):
            supplement(updated, draft)

    def test_committed_supplement_retries_anonymous_check_without_rewriting(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            result = dict(entries=1, approval_sha256='identity', proof='preview')
            (output/'preview.json').write_bytes(canonical(result))
            receipt = output/'public-input.json'
            receipt.write_bytes(b'expected details')
            receipt_hash = digest(receipt.read_bytes())
            verification = dict(status='passed', receipt_sha256={str(receipt.resolve()): receipt_hash})
            conn = Mock()
            conn.info.host = '127.0.0.1'
            conn.info.dbname = 'kokusho'
            conn.execute.return_value.fetchone.return_value = dict(
                artifact_id='preview', detail=dict(result, public_input_sha256=receipt_hash))
            run = lambda: supplement_facsimile_fields.publish(conn, [], [], 'identity', output, 'preview')
            with patch.object(supplement_facsimile_fields, 'verify_public', side_effect=[
                    TimeoutError, dict(verification, seconds=0.2), dict(verification, seconds=0.1)
            ]) as check:
                with self.assertRaises(TimeoutError):
                    run()
                self.assertFalse((output/'published.json').exists())
                self.assertEqual(run()['anonymous']['seconds'], 0.2)
                self.assertEqual(run()['anonymous']['seconds'], 0.1)
                receipt.write_bytes(b'changed details')
                with self.assertRaisesRegex(ValueError, 'differs from the committed supplement'):
                    run()
                self.assertEqual(check.call_count, 3)
            self.assertEqual(conn.rollback.call_count, 4)
            conn.commit.assert_not_called()
            self.assertTrue(all(call.args[0].startswith(('SELECT', 'SET LOCAL'))
                                for call in conn.execute.call_args_list))

    def test_publish_approved_reuses_the_preview_proof_and_resumes(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            conn, rows, drafts = Mock(), [dict(key='anchor')], [dict(id='7')]
            approved = dict(approval_sha256='identity', proof='pinned')
            result = dict(approved, status='published_exact')

            def publish(db, selected, prepared, identity, destination, proof=None):
                if proof is not None:
                    self.assertEqual(proof, 'pinned')
                    return result
                conn.rollback()
                (output/'preview.json').write_bytes(canonical(approved))
                return approved

            run = lambda identity: supplement_facsimile_fields.publish_approved(conn, rows, drafts, identity, output)
            with patch.object(supplement_facsimile_fields, 'publish', side_effect=publish) as apply:
                self.assertEqual(run('identity'), result)
                self.assertEqual(run('identity'), result)
                with self.assertRaisesRegex(ValueError, 'Preview belongs to a different field supplement'):
                    run('changed')
                self.assertEqual(apply.call_count, 3)
                for call in apply.call_args_list:
                    self.assertIs(call.args[1], rows)
                    self.assertIs(call.args[2], drafts)
                conn.rollback.assert_called_once()

    def test_already_published_definition_does_not_hide_other_pending_fields(self):
        fields = [dict(name='headword'), dict(name='definition')]
        old = dict(id='7', extraction_id='anchor', headword='例', senses=[{'id': '1'}],
                   machine_extraction=dict(fields=fields))
        complete = supplement_facsimile_fields.completed_definition
        self.assertTrue(complete(old, {'detail': old}))
        self.assertFalse(complete(dict(old, senses=[]), {'detail': old}))
        self.assertFalse(complete(dict(old, headword='列'), {'detail': old}))
        more = dict(old, machine_extraction=dict(fields=[*fields, dict(name='reading')]))
        self.assertFalse(complete(old, {'detail': more}))

    def test_genkai_heading_audit_flags_an_unfilled_printed_homonym_on_the_same_page(self):
        noun = dict(key='noun', id='1', page=579, heading='芽出', reading='めだし', pos='名',
                    senses=0, printed=[], receipt=None)
        proof = dict(quote='芽出', page=579, source_id='992954', bbox=[10, 10, 20, 30])
        adjective = dict(noun, key='adjective', id='2', heading='めだし', pos='形・二',
                         senses=1, printed=[proof], receipt='approval')
        found, = heading_candidates([noun, adjective])
        self.assertEqual(found['published']['key'], 'adjective')
        self.assertEqual(found['pending']['key'], 'noun')
        self.assertTrue(found['same_reading'])
        self.assertEqual(list(heading_candidates([dict(noun, page=580), adjective])), [])
        self.assertEqual(list(heading_candidates([noun, dict(noun, key='other'), adjective])), [])
        self.assertEqual(list(heading_candidates([noun, dict(adjective, printed=[dict(proof, quote='めだし')])])), [])

    def test_red_mark_matches_a_published_heading_cut_out_of_an_ocr_line(self):
        source_id = '2538644'
        canvas_id = 'canvas/41'
        quote = dict(start=491, end=495, quote='説草祭文', bbox=[1290, 1839, 201, 817])
        frame = dict(page=41, canvas=canvas_id, image_sha256='scan', ocr_sha256='ocr', points=[
            dict(id='41:1410:1834', status='未登録のOCR見出し候補',
                 point=dict(x=1410, y=1834, ocr=quote)),
        ])
        heading = dict(source_id=source_id, page=41, canvas_id=canvas_id,
                       bbox=[1300, 1840, 230, 430], evidence_kind='image_transcription_unreviewed',
                       ocr_ranges=[dict(char_start=491, char_end=493, raw_text='説草')])
        entry = dict(id='1', key='kagakushu:2538644_41:red:1410:1834', head='說草', reading=None,
                     image_sha256='scan', engine='editorial-registration', headword_citations=[heading])
        triage = json.dumps(frame)
        result, = reconcile(triage, json.dumps(entry))
        self.assertEqual((result['status'],result['headword']), ('published','說草'))
        for mismatched in (dict(entry,key='different-mark'), dict(entry,image_sha256='different-scan')):
            result, = reconcile(triage, json.dumps(mismatched))
            self.assertEqual(result['status'], 'pending')

    def test_red_mark_matches_a_verified_legacy_heading(self):
        heading = dict(source_id='2538644', page=21, canvas_id='canvas/21',
                       bbox=[1300, 1840, 230, 430], quote='大納言', evidence_kind='ndl_ocr')
        point = dict(x=1410, y=1834, ocr=dict(start=10, end=13, quote='大納言', bbox=heading['bbox']))
        frame = dict(page=21, canvas='canvas/21', image_sha256='scan', ocr_sha256='ocr', points=[
            dict(id='21:1410:1834', status='未登録のOCR見出し候補', point=point)])
        attestation = dict(page=21, image_sha256='scan', marker_point=[1410, 1834], marker_citation=heading)
        entry = dict(id='1', key='legacy-key', head='大納言', reading=None, engine='NDL-coordinate',
                     headword_citations=[heading], attestation_reviews=[attestation])

        matched, = reconcile(json.dumps(frame), json.dumps(entry))
        self.assertEqual((matched['status'], matched['id']), ('published', '1'))
        for change in (dict(entry, headword_citations=[dict(heading, bbox=[1300, 1845, 230, 430])]),
                       dict(entry, attestation_reviews=[dict(attestation, image_sha256='another-scan')])):
            result, = reconcile(json.dumps(frame), json.dumps(change))
            self.assertEqual(result['status'], 'pending')

    def test_continuation_marker_requires_the_complete_ordered_heading_evidence(self):
        suffix = dict(source_id='2538644', page=49, canvas_id='canvas/49', bbox=[1677, 740, 235, 411],
                      quote='蘇味', evidence_kind='ndl_ocr')
        prefix = dict(suffix, quote='生', bbox=[2100, 4463, 204, 163])
        point = dict(x=1854, y=786, ocr=dict(start=279, end=281, quote='蘇味', bbox=suffix['bbox']))
        frame = dict(page=49, canvas='canvas/49', image_sha256='scan', ocr_sha256='ocr', points=[
            dict(id='49:1854:786', status='未登録のOCR見出し候補', point=point)])
        attestation = dict(page=49, image_sha256='scan', marker_point=[1854, 786], marker_citation=suffix,
                           heading_citations=[prefix, suffix])
        entry = dict(id='1', key='legacy-key', head='生蘇味', reading=None, engine='editorial-registration',
                     headword_citations=[prefix, suffix], attestation_reviews=[attestation])
        matched, = reconcile(json.dumps(frame), json.dumps(entry))
        self.assertEqual((matched['status'], matched['headword']), ('published', '生蘇味'))
        for wrong in ([suffix], [suffix, prefix], [dict(prefix, quote='熟'), suffix]):
            altered = dict(entry, attestation_reviews=[dict(attestation, heading_citations=wrong)])
            result, = reconcile(json.dumps(frame), json.dumps(altered))
            self.assertEqual(result['status'], 'pending')

    def test_facsimile_heading_continues_on_the_next_page(self):
        source_id = '2538644'
        with TemporaryDirectory() as work:
            root = Path(work)
            images = []
            for page in (18, 19):
                filename = f'{page}.jpg'
                contents = filename.encode()
                (root / filename).write_bytes(contents)
                images.append(dict(source_id=source_id, page=page, file=filename,
                                   canvas=str(page), size=[100, 100], sha256=digest(contents)))
            segments = [dict(source_id=source_id, page=image['page'], iiif_canvas_id=image['canvas'],
                             image_region=[10, 20, 12, 16], raw_text=word)
                        for image, word in zip(images, '柳營', strict=True)]
            row = dict(key='willow', source_id=source_id, page=18, image_sha256=images[0]['sha256'],
                       inspected=True, note='原画像で改ページを確認。', crop_bounds=[0, 0, 50, 50],
                       continuations=[dict(page=19, image_sha256=images[1]['sha256'],
                                           crop_file='19.jpg', crop_sha256=images[1]['sha256'],
                                           crop_bounds=[0, 0, 50, 50])],
                       fields={'headword': [dict(text='柳營', source_segments=segments)]})
            receipt = root / 'review.json'

            def load(**kwargs):
                receipt.write_text(json.dumps(dict(images=images, entries=[row])))
                return load_review(receipt, **kwargs)[1]

            self.assertEqual(load(), [row])
            self.assertTrue(published_heading_overlap(row, 19, [15, 22, 2, 2]))
            self.assertFalse(published_heading_overlap(row, 20, [15, 22, 2, 2]))
            row['fields']['headword'][0] = dict(text='營柳', source_segments=segments[::-1])
            with self.assertRaisesRegex(ValueError, 'page order'):
                load()
            row['fields']['headword'][0] = dict(text='柳', source_segments=segments[:1])
            row['fields']['variants'] = [dict(text='柳營', source_segments=segments)]
            self.assertEqual(load(), [row])
            row['fields']['variants'][0] = dict(text='營柳', source_segments=segments[::-1])
            with self.assertRaisesRegex(ValueError, 'page order'):
                load()
            row['fields']['variants'][0] = dict(text='柳營', source_segments=segments)
            row['fields']['definition'] = [dict(text='營', source_segments=segments[1:])]
            row['prior_definition_receipt'] = 'a'*64
            with self.assertRaisesRegex(ValueError, 'Invalid prior definition receipt'):
                load()
            self.assertEqual(load(supplement=True), [row])

    def test_setsuyo_facsimile_receipt_is_available_to_field_supplements(self):
        source_id = '3439535'
        with TemporaryDirectory() as directory:
            root = Path(directory)
            scan = root / '72.jpg'
            scan.write_bytes(b'fixed source')
            image = dict(source_id=source_id, page=72, file=scan.name, canvas='72',
                         size=[100, 100], sha256=digest(scan.read_bytes()))
            heading = dict(source_id=source_id, page=72, iiif_canvas_id='72',
                           image_region=[10, 10, 20, 30], raw_text='山門')
            reading = dict(heading, image_region=[32, 10, 10, 30], raw_text='サンモン',
                           char_start=0, char_end=4, ocr_ranges=[])
            row = dict(key='3439535_72_marker', source_id=source_id, page=72, image_sha256=image['sha256'],
                       inspected=True, note='原画像で傍訓を照合。', crop_bounds=[0, 0, 50, 50],
                       fields=dict(headword=[dict(text='山門', source_segments=[heading])],
                                   reading=[dict(text='サンモン', source_segments=[reading])]))
            receipt = root / 'review.json'
            receipt.write_bytes(canonical(dict(images=[image], entries=[row])))

            with self.assertRaisesRegex(ValueError, 'Image differs'):
                load_review(receipt)
            self.assertEqual(load_review(receipt, supplement=True)[1], [row])
            scan.write_bytes(b'changed source')
            with self.assertRaisesRegex(ValueError, 'Image differs'):
                load_review(receipt, supplement=True)

    @patch('scripts.verify_original_review.reviewed_entries')
    def test_shared_anonymous_probes_require_every_approval_and_sense(self, reviewed):
        from scripts.verify_original_review import verify_batches

        entries = {
            str(i): dict(id=str(i), extraction_id=str(i), forms=[dict(text='梅')],
                         senses=[dict(id=str(i + 10), definition_original='同じ原語義。')])
            for i in (1, 2)
        }
        reviewed.side_effect = lambda path: (path, [('1870727', entries[path])])

        def response(method, **body):
            if method == 'get_entry':
                return entries[body['entry_id']]
            if method == 'search_entries':
                return [dict(id=i) for i in entries]
            return [dict(id=i, sense_id=entry['senses'][0]['id']) for i, entry in entries.items()]

        call = Mock(side_effect=response)
        report = verify_batches(['1','2'], call)
        self.assertEqual((report['entries'], report['searches']), (2, 2))
        self.assertEqual([b['details'][0]['entry']['id'] for b in report['batches']], ['1','2'])
        self.assertEqual(call.call_count, 4)

        def wrong_sense(method, **body):
            if method == 'search_senses':
                return [dict(id='1', sense_id='11'), dict(id='2', sense_id='11')]
            return response(method, **body)

        with self.assertRaisesRegex(ValueError, 'original senses are missing'):
            verify_batches(['1','2'], wrong_sense)

    def test_anonymous_sense_lookup_uses_a_bounded_query_for_the_same_sense_id(self):
        from scripts.verify_published_search import sense_search_term, verification_query

        definition = '語義\n' + '曆' * 605
        entry = dict(id='11', headword='言葉', forms=[],
                     senses=[dict(id='7', definition_original=definition)])
        _, probes = verification_query([('1870727', entry)])
        self.assertEqual(probes[-1]['term'], '語義 ' + '曆' * 509)
        self.assertEqual(probes[-1]['sense_id'], '7')
        self.assertTrue(probes[-1]['bounded'])
        self.assertEqual(entry['senses'][0]['definition_original'], definition)
        self.assertEqual(sense_search_term('　'.join(['本文'] * 17)), ' '.join(['本文'] * 16))
        self.assertEqual(sense_search_term('短い語義。'), '短い語義。')

    def test_candidate_link_requires_all_original_characters_within_the_same_source(self):
        from scripts.link_reviewed_candidates import covers_candidate

        source = '863016'
        key = '863016_12_20_25'
        candidate = dict(source_id=source, extraction_id=key, machine_headword='言葉',
                         machine_reading='ことば', citations=[dict(page=12, start=20, end=24, quote='言葉本文')])
        heading = dict(source_id=source, page=12, evidence_kind='ndl_ocr', span_start=20,
                       span_end=22, quote='言葉')
        definition = dict(source_id=source, page=12, evidence_kind='image_transcription_unreviewed',
                          quote='本分', ocr_ranges=[dict(char_start=22, char_end=24, raw_text='本文')])
        detail = dict(extraction_id=key, headword='言葉', reading='ことば',
                      machine_extraction=dict(fields=[dict(values=[dict(citations=[heading])])]),
                      senses=[dict(citations=[definition])])

        self.assertTrue(covers_candidate(candidate, detail))
        self.assertFalse(covers_candidate(dict(candidate, source_id='1870620'), detail))
        self.assertFalse(covers_candidate(dict(candidate, machine_reading='ことのは'), detail))
        self.assertFalse(covers_candidate(dict(candidate, citations=[]), detail))
        self.assertFalse(covers_candidate(candidate, dict(detail, senses=[])))
        conflicting = dict(heading, span_start=22, span_end=24, quote='文書')
        self.assertFalse(covers_candidate(candidate, dict(detail, senses=[dict(citations=[definition, conflicting])])))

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

    def test_fresh_replay_signature_is_bound_to_exact_active_response_bytes(self):
        import gzip
        from scripts.check_editorial_chain import detail_signature, verify_details

        def line(identifier, detail):
            return json.dumps(dict(id=identifier, actual=detail)).encode() + b'\n'

        active = line('18', self.detail)
        alias = line('11', self.alias)
        replayed = {digest(active): detail_signature(active)}
        with patch('scripts.check_editorial_chain.detail_signature', wraps=detail_signature) as signed:
            verified = verify_details(gzip.compress(active + alias), self.candidates, self.rows,
                                      self.release, {}, replayed_active=replayed)
            self.assertEqual(len(verified), 2)
            signed.assert_called_once_with(alias)
        corrupted = line('18', dict(self.detail, headword='葉'))
        with self.assertRaisesRegex(ValueError, 'detail differs'):
            verify_details(gzip.compress(corrupted + alias), self.candidates, self.rows,
                           self.release, {}, replayed_active=replayed)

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
            conn.execute.side_effect = [[dict(id='992954'),dict(id='3439535')], Mock(fetchall=lambda: matches)]
            with self.assertRaisesRegex(ValueError, 'missing or ambiguous'):
                check_source_pages(conn, [dict(indexed_reference=dict(index_id='one'))])

    def test_variant_mismatch_identifies_the_row(self):
        from scripts.stage_editorial_registration import check_source_pages
        conn = Mock()
        conn.execute.side_effect = [[dict(id='992954'),dict(id='3439535')],
                                    Mock(fetchone=lambda: dict(key='bad'))]
        with self.assertRaisesRegex(ValueError, 'bad'):
            check_source_pages(conn, [dict(key='good',headword='梅',draft_headword='梅'),
                                      dict(key='bad',headword='梅',draft_headword='竹')])
        self.assertEqual(conn.execute.call_count, 2)

    def test_source_check_fetches_heading_and_archived_citation_pages(self):
        from scripts.stage_editorial_registration import check_source_pages

        def source(page):
            return dict(source_id='992954', page=page, raw_text='本文',
                        source_url=f'source/{page}', canvas_id=f'canvas/{page}')

        def segment(page, quote='本文'):
            return dict(source_id='992954', page=page, raw_text=quote, char_start=0, char_end=2,
                        source_url=f'source/{page}', iiif_canvas_id=f'canvas/{page}')

        conn = Mock()
        conn.execute.side_effect = [[dict(id='992954'), dict(id='3439535')],
                                    [source(1), source(2), source(3)]]
        ready = [dict(key='entry', dictionary='genkai', senses=[dict(source_segments=[segment(2)])],
                      scan_transcription_heading=[segment(1)],
                      indexed_tail_split=dict(source_segments=[], previous_ocr=[segment(3, '別文')]))]
        with self.assertRaisesRegex(ValueError, 'different legacy OCR: entry'):
            check_source_pages(conn, ready)
        self.assertEqual(conn.execute.call_args.args[1], (['992954'] * 3, [1, 2, 3]))
