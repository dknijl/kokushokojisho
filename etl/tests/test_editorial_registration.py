import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from kokusho_etl.storage import canonical, digest
from scripts.prepare_editorial_registration import (
    SETSUYO_NON_HEADWORD, follow_genkai_receipts, genkai_inflected_reference, genkai_named_reference,
    genkai_next_reference, genkai_partition_page_marks, genkai_previous_reference, genkai_relocated_definition,
    genkai_reviewed_glyph, genkai_scan_fields, genkai_senses, genkai_senses_and_quotations,
    image_genkai_fields, newest_setsuyo, review_region, setsuyo_adjudicated_marker, setsuyo_bound_citation,
    setsuyo_heading_bounds, setsuyo_image_statement,
    setsuyo_marked_image_heading, setsuyo_non_headword_note, setsuyo_reviewed_ocr_span, visible_crop_bounds,
)
from scripts.stage_setsuyo_baseline_annotation import add_annotation, check_unmarked_columns
from scripts.stage_editorial_registration import (
    comparable_genkai_legacy_text, contains_legacy_source, genkai_archived_inflections, genkai_citation_frame_update, genkai_definition_only_archive,
    genkai_image_note_update, genkai_indexed_peer, genkai_peer_has_corrected_source, genkai_peer_ruby_matches,
    genkai_partition_order, genkai_quote_update, genkai_sense_source_matches,
    genkai_sense_transfers,
    indexed_tail_lookup_forms_match,
    indexed_tail_transfer, legacy_citations_match, make_item, prepare_legacy_partitions,
    reassigned_indexed_senses,
    separate_indexed_page_marks,
    setsuyo_note_update, setsuyo_reading_update,
    stable_id, verified_legacy_forms,
)


class EditorialRegistrationTests(unittest.TestCase):
    def test_genkai_corrected_neighbour_can_own_an_exact_variant_citation(self):
        source = dict(page=306, source_id='992954', source_url='page-306')
        span = dict(char_start=1950, char_end=1953, raw_text='夏枯草')
        relative = dict(source, ocr_ranges=[span])
        old = dict(source, span_start=1950, span_end=1953, quote='夏枯草')
        receipt = dict(corrected_legacy_ocr=dict(previous_id='old-neighbour'))
        extracted = dict(editorial_receipt=receipt, fields=[dict(name='variants', values=[dict(citations=[relative])])])
        entry = dict(senses=[], machine_extraction=extracted)
        peer = dict(corrected_legacy_previous_id='old-neighbour')
        self.assertTrue(genkai_peer_has_corrected_source(entry, peer, [old]))
        self.assertFalse(genkai_peer_has_corrected_source(entry, peer, [dict(old, span_start=1951)]))
        extracted['fields'][0]['name'] = 'citations'
        self.assertFalse(genkai_peer_has_corrected_source(entry, peer, [old]))

    def test_genkai_partition_neighbour_must_own_the_exact_cited_source(self):
        key = 'GENKAI:019230'
        coords = dict(page=335, source_id='992954', source_url='page-335')
        span = dict(char_start=1750, char_end=1754, raw_text='薄ク織ル')
        peer = dict(index_id=key, partition_legacy_previous_id='owner')
        citation = dict(coords, span_start=1750, span_end=1754, quote='薄ク織ル')
        detail = dict(senses=[dict(citations=[dict(coords, ocr_ranges=[span])])],
                      machine_extraction=dict(image_correction=dict(previous_id='owner', parts=[key])))
        self.assertTrue(genkai_peer_has_corrected_source(detail, peer, [citation]))
        self.assertFalse(genkai_peer_has_corrected_source(detail, peer, [dict(citation, page=336)]))
        detail['machine_extraction']['image_correction']['parts'] = []
        self.assertFalse(genkai_peer_has_corrected_source(detail, peer, [citation]))

    def test_genkai_partition_neighbour_covers_old_line_split_into_heading_and_sense(self):
        key = 'GENKAI:009653'
        origin = dict(page=202, source_id='992954', source_url='page-202')
        heading = dict(origin, ocr_ranges=[dict(char_start=10, char_end=11, raw_text='脚')])
        sense = dict(origin, ocr_ranges=[dict(char_start=11, char_end=15, raw_text='脚アル器')])
        peer = dict(index_id=key, partition_legacy_previous_id='owner')
        old = dict(origin, span_start=10, span_end=15, quote='脚脚アル器')
        detail = dict(senses=[dict(citations=[sense])], machine_extraction=dict(
            image_correction=dict(previous_id='owner', parts=[key]),
            editorial_receipt=dict(scan_transcription_heading=[heading])))
        self.assertTrue(genkai_peer_has_corrected_source(detail, peer, [old]))
        self.assertFalse(genkai_peer_has_corrected_source(detail, peer, [dict(old, quote='脚足アル器')]))
        sense['ocr_ranges'] = [dict(char_start=12, char_end=15, raw_text='アル器')]
        self.assertFalse(genkai_peer_has_corrected_source(detail, peer, [old]))

    def test_genkai_partition_orders_and_checks_shared_citations(self):
        key = 'GENKAI:019230'
        groups = {'donor': {'GENKAI:019231': {}}, 'owner': {key: {}}}
        index = {key: {'id': '5'}}
        peer = dict(index_id=key, id='5', partition_legacy_previous_id='owner')
        partitions = {'donor': {'archived_peer': {'indexed_peer': peer}}, 'owner': {}}
        held = {key: ['donor', 'owner']}
        self.assertEqual(genkai_partition_order(groups, partitions, held, index), ['owner', 'donor'])
        self.assertEqual(held[key], ['owner'])
        held = {key: ['donor', 'other', 'owner']}
        with self.assertRaisesRegex(ValueError, 'unaccounted overlaps'):
            genkai_partition_order(groups, partitions, held, index)
        self.assertEqual(held[key], ['donor', 'other', 'owner'])

    def test_genkai_partition_waits_for_both_neighbouring_partitions(self):
        first, second = 'GENKAI:010069', 'GENKAI:010091'
        groups = {'donor': {'GENKAI:010089': {}}, 'first': {first: {}}, 'second': {second: {}}}
        index = {first: {'id': '5'}, second: {'id': '7'}}
        partitions = {'donor': {'archived_peers': [
            {'indexed_peer': dict(index_id=first, id='5', partition_legacy_previous_id='first')},
            {'indexed_peer': dict(index_id=second, id='7', partition_legacy_previous_id='second')},
        ]}, 'first': {}, 'second': {}}
        held = {first: ['donor', 'first'], second: ['donor', 'second']}
        order = genkai_partition_order(groups, partitions, held, index)
        self.assertEqual(set(order[:-1]), {'first', 'second'})
        self.assertEqual(order[-1], 'donor')
        self.assertEqual(held, {first: ['first'], second: ['second']})

        held = {first: ['donor', 'first'], second: ['second']}
        with self.assertRaisesRegex(ValueError, 'unaccounted overlaps'):
            genkai_partition_order(groups, partitions, held, index)

    @patch('scripts.prepare_editorial_registration.genkai_scan_fields')
    @patch('scripts.prepare_editorial_registration.genkai_reviewed_legacy_source')
    def test_genkai_partition_verifies_multi_page_marks_in_legacy_order(self, source, review):
        first, second = 'GENKAI:000001', 'GENKAI:000002'
        pages = {284: {}, 285: {}}
        scans = Path('/scans')
        fields = {'image_sha256': {284: 'first-image'}}
        transcriptions = {first: {'review': 'first'}, second: {'review': 'second'}}
        reviews = {second: {'index_id': second}}
        second_fields = {'image_sha256': {285: 'second-image'}}
        review.return_value = second_fields
        first_proof = {'old_boxes': [[284, 356]]}
        second_proof = {'old_boxes': [[285, 189]], 'reviewed_by': second}
        spans = [{'page': 284, 'raw_text': '325'}, {'page': 285, 'raw_text': '二'}]
        source.side_effect = lambda proof, *_: [spans[proof['old_boxes'][0][0] - 284]]
        mark = {'image_reviews': [first_proof, second_proof], 'old_source_sha256': digest(canonical(spans))}
        group = {'members': {first: {}, second: {}}}
        self.assertEqual(genkai_partition_page_marks(mark, first, group, fields, reviews, transcriptions, pages, scans),
                         spans)
        review.assert_called_once_with(transcriptions[second], reviews[second], pages, scans)
        source.assert_any_call(first_proof, transcriptions[first], fields, pages)
        source.assert_any_call(second_proof, transcriptions[second], second_fields, pages)
        with self.assertRaisesRegex(ValueError, 'order or source changed'):
            genkai_partition_page_marks(dict(mark, image_reviews=[second_proof, first_proof]),
                                       first, group, fields, reviews, transcriptions, pages, scans)
        with self.assertRaisesRegex(ValueError, 'unrelated image review'):
            genkai_partition_page_marks(mark, first, {'members': {first: {}}},
                                       fields, reviews, transcriptions, pages, scans)

    def test_genkai_image_note_amendment_changes_only_the_audited_note(self):
        key = 'GENKAI:001744'
        prior = dict(key=key, dictionary='genkai', image_note='右丁から左丁', scan_transcription_heading=[{'page': 94}])
        entry = dict(extraction_id=key, senses=[{'definition_original': '品高キコト。'}],
                     machine_extraction=dict(record_sha256=digest(canonical(prior)), run_id='prior-run',
                                             editorial_receipt=dict(image_note=prior['image_note']),
                                             citations=[{'page': 94, 'bbox': [4210, 1300, 48, 147]}]))
        amendment = dict(previous_note=prior['image_note'], corrected_note='右丁の上段から中段',
                         previous_detail_sha256=digest(canonical(entry)))
        row = dict(prior, image_note=amendment['corrected_note'], image_note_amendment=amendment)

        updated = genkai_image_note_update(row, entry)
        self.assertEqual(updated['senses'], entry['senses'])
        self.assertEqual(updated['machine_extraction']['citations'], entry['machine_extraction']['citations'])
        self.assertEqual(updated['machine_extraction']['run_id'], 'prior-run')
        self.assertEqual(updated['machine_extraction']['editorial_receipt']['image_note'], row['image_note'])
        self.assertIsNone(genkai_image_note_update(row, updated))
        with self.assertRaisesRegex(ValueError, 'different prior detail'):
            genkai_image_note_update(dict(row, scan_transcription_heading=[{'page': 95}]), entry)

    def test_baseline_setsuyo_annotation_preserves_existing_source_and_identity(self):
        prior = dict(id='1', bbox=[3521,267,208,477], quote='六親', source_id='3439535', page=8)
        marker = [3596,484,36,24]
        entry = dict(id='2', extraction_id='3439535_8_3614_496', headword='六親', senses=[], forms=[],
                     machine_extraction=dict(engine='NDL-coordinate', red_mark=marker, citations=[prior],
                                             fields=[dict(name='headword', values=[dict(text='六親', citations=[prior])])]))
        pin = dict(id='2', extraction_id=entry['extraction_id'], headword='六親', marker=marker,
                   heading=dict(xyxy=[3520,479,3732,718]), excluded_child_markers=[dict(key='source')],
                   prior_headword_citation=prior, prior_detail_sha256=digest(canonical(entry)), text='父母兄弟妻子')
        sources = [dict(source_id='3439535', page=8, volume='本文', source_url='scan', iiif_canvas_id='canvas',
                        char_start=0, char_end=len(text), raw_text=text, image_region=box,
                        evidence_kind='image_transcription_unreviewed', ocr_ranges=[])
                   for text,box in [('父母兄弟',[3606,730,138,420]),('妻子',[3467,724,133,200])]]
        updated = add_annotation(entry, pin, sources, 'checked-scan')
        previous = entry['machine_extraction']
        evidence = updated['machine_extraction']
        self.assertEqual(evidence['citations'][0], prior)
        self.assertEqual(evidence['fields'][0], previous['fields'][0])
        self.assertEqual([c['id'] for c in evidence['citations']], ['1','2','3'])
        self.assertEqual([c['quote'] for c in evidence['fields'][-1]['values'][0]['citations']], ['父母兄弟','妻子'])
        self.assertEqual({k:v for k,v in entry.items() if k!='machine_extraction'},
                         {k:v for k,v in updated.items() if k!='machine_extraction'})
        with self.assertRaisesRegex(ValueError, 'differs from the note proof'):
            add_annotation(dict(entry, headword='六道'), pin, sources, 'checked-scan')

    def test_setsuyo_unmarked_note_cannot_cover_another_entry_marker(self):
        parts = [dict(xyxy=[2812, 1543, 2914, 1739])]
        check_unmarked_columns(parts, [[2832, 1736, 48, 24]])
        with self.assertRaisesRegex(ValueError, 'registered or held marker'):
            check_unmarked_columns(parts, [[2832, 1706, 48, 24]])

    def test_setsuyo_unmarked_note_matches_legacy_coordinate_identity(self):
        marker = [2892, 1276, 56, 28]
        prior = dict(id='1', quote='治部', page=22, bbox=[2828, 1277, 198, 286])
        entry = dict(id='2', extraction_id='3439535_22_2920_1290', headword='治部',
                     machine_extraction=dict(engine='NDL-coordinate', citations=[prior], fields=[]))
        pin = dict(id=entry['id'], extraction_id=entry['extraction_id'], headword=entry['headword'],
                   marker=marker, heading=dict(xyxy=[2837, 1273, 3004, 1546]), excluded_child_markers=[],
                   prior_headword_citation=prior, prior_detail_sha256=digest(canonical(entry)), text='――卿')
        source = dict(source_id='3439535', page=22, volume='本文', source_url='scan', iiif_canvas_id='canvas',
                      char_start=0, char_end=3, raw_text='――卿', image_region=[2932,1544,99,205],
                      evidence_kind='image_transcription_unreviewed', ocr_ranges=[])
        updated = add_annotation(entry, pin, [source], 'checked-scan')
        self.assertEqual(updated['machine_extraction']['citations'][0], prior)
        self.assertEqual(updated['machine_extraction']['citations'][1]['quote'], '――卿')
        with self.assertRaisesRegex(ValueError, 'differs from the note proof'):
            add_annotation(entry, dict(pin, marker=[2894,1276,56,28]), [source], 'checked-scan')

    def test_setsuyo_continuation_uses_the_heading_identity_and_preserves_both_note_groups(self):
        prior = dict(id='1', quote='五音', page=71, bbox=[460, 2174, 181, 303])
        entry = dict(id='2', extraction_id='3439535_71_528_2198', headword='五音',
                     machine_extraction=dict(engine='NDL-coordinate', citations=[prior], fields=[]))
        pin = dict(id=entry['id'], extraction_id=entry['extraction_id'], headword='五音',
                   marker=[500, 2184, 56, 28], heading=dict(xyxy=[460, 2174, 646, 2479]),
                   excluded_child_markers=[dict(key='first'), dict(key='second')],
                   prior_headword_citation=prior, prior_detail_sha256=digest(canonical(entry)),
                   text='宮土\n唇', group_lengths=[1, 1])
        sources = [dict(source_id='3439535', page=72, volume='本文', source_url='scan', iiif_canvas_id='canvas',
                    char_start=0, char_end=len(text), raw_text=text, image_region=box,
                    evidence_kind='image_transcription_unreviewed', ocr_ranges=[])
                   for text, box in [('宮土', [3925, 506, 150, 177]), ('唇', [3795, 600, 55, 90])]]
        updated = add_annotation(entry, pin, sources, 'checked-scan')['machine_extraction']
        self.assertEqual(updated['citations'][0], prior)
        self.assertEqual([c['page'] for c in updated['citations']], [71, 72, 72])
        self.assertEqual([(v['text'], len(v['citations'])) for v in updated['fields'][0]['values']],
                         [('宮土', 1), ('唇', 1)])

    def test_genkai_quote_amendment_keeps_index_identity_and_source_bounds(self):
        key = 'GENKAI:017107'
        source = dict(source_id='992954', page=307, volume='本文', source_url='scan', iiif_canvas_id='canvas',
                      char_start=0, char_end=5, raw_text='みぢんま。', image_region=[100, 20, 40, 44],
                      evidence_kind='image_transcription_unreviewed', ocr_ranges=[dict(box=1, raw_text='みちんま。')])
        previous = dict(key=key, dictionary='genkai', reading='しほがま', headword='鹽竈', receipt='dot',
                        receipt_sha256='digest', receipt_ordinal=0, image_sha256={307:'scan-hash'},
                        scan_transcription_heading=[source],
                        senses=[dict(text=source['raw_text'], source_segments=[source])])
        base = dict(id='1', extraction_id=key, headword='鹽竈', reading='しほがま', forms=[], senses=[])
        old = make_item(previous, base, 'earlier')['detail']
        revised = dict(source, raw_text='みぢんこ。')
        current = dict(previous, senses=[dict(text=revised['raw_text'], source_segments=[revised])])
        pin = dict(field='senses', value=0, part=0, previous_quote=source['raw_text'],
                   corrected_quote=revised['raw_text'], corrected_row_sha256=digest(canonical(current)),
                   previous_row_sha256=digest(canonical(previous)), previous_detail_sha256=digest(canonical(old)),
                   note='同版の活字と照合。')
        row = dict(current, quote_amendment=pin)
        item = genkai_quote_update(row, old, 'new')
        detail = item['detail']
        self.assertEqual(item['previous_detail'], old)
        self.assertEqual(detail['id'], old['id'])
        self.assertEqual(detail['senses'][0]['definition_original'], 'みぢんこ。')
        self.assertEqual(detail['senses'][0]['citations'][0]['bbox'], source['image_region'])
        self.assertEqual(detail['senses'][0]['citations'][0]['ocr_ranges'], source['ocr_ranges'])
        self.assertIsNone(genkai_quote_update(row, detail, 'later'))
        wrong = dict(row, senses=[dict(text=revised['raw_text'],
                     source_segments=[dict(revised, image_region=[100, 21, 40, 44])])])
        with self.assertRaisesRegex(ValueError, 'source proof'):
            genkai_quote_update(wrong, old, 'new')

    def test_genkai_citation_frame_amendment_preserves_legacy_evidence_and_modern_sense(self):
        key = 'GENKAI:024637'
        heading = dict(source_id='992954', page=412, volume='本文', source_url='scan', iiif_canvas_id='canvas',
                       char_start=0, char_end=2, raw_text='務勤', image_region=[100, 20, 40, 44],
                       evidence_kind='image_transcription_unreviewed', ocr_ranges=[dict(box=1, raw_text='務勤')])
        citation = dict(heading, raw_text='役目。', char_end=3, image_region=[100, 65, 40, 35],
                        ocr_ranges=[dict(box=2, raw_text='役目。')])
        before = dict(key=key, dictionary='genkai', reading='つとめ', headword='務勤', receipt='dot',
                      receipt_sha256='digest', receipt_ordinal=0, image_sha256={'412':'scan-hash'},
                      scan_transcription_heading=[heading], senses=[dict(text='役目。', source_segments=[citation])])
        base = dict(id='1', extraction_id=key, headword='務勤', reading='つとめ', forms=[], senses=[])
        detail = make_item(before, base, 'earlier')['detail']
        detail['senses'][0]['definition_modern'] = '役割。'
        evidence = detail['machine_extraction']
        archive = dict(name='citations', values=[dict(text='役目。', citations=evidence['citations'])])
        evidence['fields'].append(archive)
        evidence['editorial_receipt']['corrected_legacy_ocr'] = dict(previous_id='2')
        proof = dict(note='活字と句点を囲み直した。', image_sha256=before['image_sha256'],
                     previous_detail_sha256=digest(canonical(detail)),
                     corrections=[dict(field='senses', value=0, part=0, box=2, page=412, quote='役目。',
                                       old_xyxy=[100, 65, 140, 100], new_xyxy=[100, 65, 140, 105])])
        target = dict(before, senses=[dict(text='役目。', source_segments=[dict(
                      citation, image_region=[100, 65, 40, 40])])], citation_frame_amendment=proof)
        after = genkai_citation_frame_update(target, detail)
        self.assertEqual(after['senses'][0]['definition_modern'], '役割。')
        new_evidence = after['machine_extraction']
        self.assertEqual(new_evidence['fields'][-1], archive)
        self.assertEqual(new_evidence['editorial_receipt']['corrected_legacy_ocr'], dict(previous_id='2'))
        for copies in (after['senses'][0]['citations'], new_evidence['citations'],
                       new_evidence['fields'][0]['values'][0]['citations']):
            self.assertEqual(copies[0]['bbox'], [100, 65, 40, 40])
        self.assertEqual(evidence['citations'][0]['bbox'], [100, 65, 40, 35])
        self.assertIsNone(genkai_citation_frame_update(target, after))
        with self.assertRaisesRegex(ValueError, 'different prior detail'):
            genkai_citation_frame_update(dict(target, reading='つとむ'), detail)

    def test_indexed_page_mark_stays_in_archive_between_two_active_ranges(self):
        span = dict(source_id='992954', page=133, source_url='scan', iiif_canvas_id='canvas',
                    char_start=10, char_end=11, raw_text='き', image_region=[677, 1281, 42, 70])
        mark = dict(source_id='992954', page=133, source_url='scan', canvas_id='canvas',
                    span_start=10, span_end=11, quote='き', bbox=[677, 1281, 42, 70])
        left = dict(mark, span_start=9, span_end=10, quote='二')
        right = dict(mark, span_start=11, span_end=13, quote='條ヲ')
        self.assertEqual(separate_indexed_page_marks([left, mark, right], [span], 'old'),
                         ([left, right], [mark]))
        with self.assertRaisesRegex(ValueError, 'lost its original page marks'):
            separate_indexed_page_marks([left, dict(mark, quote='別'), right], [span], 'old')

    def test_indexed_sense_moves_only_to_its_verified_original_definition(self):
        old_senses = [dict(id='2', definition_original='陰曆、十月ノ異稱。')]
        following = {'GENKAI:005079': dict(senses=[
            dict(text='（一）十二律ノ一、其條ヲ見ヨ。'), dict(text='（二）陰曆、十月ノ異稱。')])}
        assignment = {'2': dict(index_id='GENKAI:005079', position=2)}
        self.assertEqual(reassigned_indexed_senses(old_senses, following, assignment, 'old'), 1)
        assignment['2']['position'] = 1
        with self.assertRaisesRegex(ValueError, 'differs from the reviewed destination'):
            reassigned_indexed_senses(old_senses, following, assignment, 'old')
        assignment['2']['position'] = 3
        with self.assertRaisesRegex(ValueError, 'no unique destination'):
            reassigned_indexed_senses(old_senses, following, assignment, 'old')

    def test_indexed_tail_transfer_requires_the_destination_and_exact_citation(self):
        pins = {
            'old': {'outgoing_to': 'receiver'},
            'receiver': {'incoming_ocr': {'previous_id': 'old', 'from_indexed_tail': True}},
        }
        span = dict(source_id='992954', page=627, source_url='scan', iiif_canvas_id='canvas',
                    char_start=10, char_end=12, raw_text='を', image_region=[1, 2, 3, 4])
        citation = dict(source_id='992954', page=627, source_url='scan', canvas_id='canvas',
                        span_start=10, span_end=12, quote='を', bbox=[1, 2, 3, 4])
        groups = {'receiver': {'child': {'indexed_tail_split': {'incoming_ocr': [span]}}}}
        indexed_tail_transfer(pins, groups, 'old', [citation])
        with self.assertRaisesRegex(ValueError, 'no verified destination'):
            indexed_tail_transfer(pins, {}, 'old', [citation])
        with self.assertRaisesRegex(ValueError, 'differs from its original citations'):
            indexed_tail_transfer(pins, groups, 'old', [dict(citation, bbox=[1, 3, 3, 4])])

    def test_indexed_correction_retains_every_lookup_row_and_accepts_only_pinned_variants(self):
        key = 'GENKAI:039044'
        prior = dict(surface='遠見', form_type='headword', conjugation=None, provenance={'import_id': 'old'})
        variant = dict(surface='遠望', form_type='variant', conjugation=None,
                       provenance=dict(import_id='release', source_key=key, derivation=None))
        pin = dict(previous_index_id=key, retained=dict(variants=[[dict(quote='遠望')]]))
        self.assertTrue(indexed_tail_lookup_forms_match([variant, prior], [prior], pin, 'release'))
        self.assertFalse(indexed_tail_lookup_forms_match([variant], [prior], pin, 'release'))
        self.assertFalse(indexed_tail_lookup_forms_match([prior], [prior], pin, 'release'))
        self.assertFalse(indexed_tail_lookup_forms_match(
            [prior, dict(variant, surface='遠景')], [prior], pin, 'release'))
        self.assertFalse(indexed_tail_lookup_forms_match(
            [prior, dict(variant, provenance={'import_id': 'wrong'})], [prior], pin, 'release'))

    def test_next_reference_uses_the_adjacent_heading_after_the_last_source_column(self):
        row = dict(index_id='GENKAI:039158', page=628)
        following = dict(key='GENKAI:039159', page=628, reading='をこぜ')
        last = dict(page=628, raw_text='次條ヲ見ヨ。', image_region=[3565, 1262, 72, 215])
        anchor = dict(page=628, raw_text='をこぜ', image_region=[3506, 1230, 55, 125])
        fields = dict(reference_target_heading=[anchor],
                      senses=[dict(text='魚ノ名、今、をこぜトイフ、次條ヲ見ヨ。', source_segments=[last])])
        result = genkai_next_reference(row, fields, following, following['key'])
        self.assertEqual((result['index_id'], result['relation']), (following['key'], '次條ヲ見ヨ'))
        with self.assertRaisesRegex(ValueError, 'following-entry'):
            genkai_next_reference(row, fields, following, 'GENKAI:039160')
        fields['reference_target_heading'] = [dict(anchor, image_region=[3634, 1230, 55, 125])]
        with self.assertRaisesRegex(ValueError, 'following-entry'):
            genkai_next_reference(row, fields, following, following['key'])
        fields['reference_target_heading'] = [dict(anchor, image_region=[3565, 1500, 55, 125])]
        self.assertEqual(genkai_next_reference(row, fields, following, following['key']), result)
        fields['reference_target_heading'] = [dict(anchor, image_region=[3565, 2110, 55, 125])]
        with self.assertRaisesRegex(ValueError, 'following-entry'):
            genkai_next_reference(row, fields, following, following['key'])

    def test_next_reference_accepts_headings_at_the_top_of_the_same_band(self):
        row = dict(index_id='GENKAI:001920', page=96)
        following = dict(key='GENKAI:001921', page=96, reading='いく')
        source = dict(page=96, image_region=[3186, 2082, 45, 120])
        anchor = dict(page=96, raw_text='いく', image_region=[3127, 2099, 37, 100])
        last = dict(page=96, image_region=[3188, 2611, 53, 256])
        fields = dict(reference_target_heading=[anchor], scan_transcription_heading=[source],
                      senses=[dict(text='次條ノ語ニ同ジ。', source_segments=[last])])
        self.assertEqual(genkai_next_reference(row, fields, following, following['key'])['index_id'],
                         following['key'])
        fields['reference_target_heading'] = [dict(anchor, image_region=[3127, 479, 37, 100])]
        with self.assertRaisesRegex(ValueError, 'following-entry'):
            genkai_next_reference(row, fields, following, following['key'])

    def test_inflected_reference_uses_the_printed_graph_as_well_as_the_rule(self):
        source = dict(key='GENKAI:001248', headwords=['浴'], part_of_speech='他動・規・一')
        entries = [
            dict(key='GENKAI:000958', reading='あぶす', headwords=['あぶす'], part_of_speech='他動・規・一'),
            dict(key='GENKAI:000959', reading='あぶす', headwords=['浴'], part_of_speech='他動・規・一'),
            dict(key='GENKAI:000960', reading='あぶす', headwords=['浴'], part_of_speech='他動・規・二'),
        ]
        fields = dict(scan_transcription_heading=[dict(raw_text='浴')], senses=[dict(text='あぶす（規、一）ニ同ジ。')])
        targets = {'あぶす': entries}
        self.assertEqual(genkai_inflected_reference(source, fields, targets)['index_id'], 'GENKAI:000959')
        fields['senses'] = [dict(text='あぶす（規、二）ニ同ジ。')]
        self.assertEqual(genkai_inflected_reference(source, fields, targets)['index_id'], 'GENKAI:000960')
        fields['senses'] = [dict(text='あぶす（規、三）ニ同ジ。')]
        with self.assertRaisesRegex(ValueError, 'does not select one'):
            genkai_inflected_reference(source, fields, targets)

    def test_reference_ruby_selects_one_of_two_index_entries_with_the_same_graph(self):
        targets = {'目代': [
            dict(key='GENKAI:035643', reading='めしろ', part_of_speech='名'),
            dict(key='GENKAI:035858', reading='もくだい', part_of_speech='名'),
        ]}
        senses = [dict(text='目代ノ條ヲ見ヨ。')]
        source = 'GENKAI:035652'
        self.assertIsNone(genkai_named_reference(source, senses, targets, literal_review=True))
        self.assertEqual(genkai_named_reference(source, senses, targets, literal_review=True,
                                               printed_reading='もくだい'),
                         dict(index_id='GENKAI:035858', word='目代', part_of_speech=None,
                              relation='ノ條ヲ見ヨ', catalog_word='もくだい'))
        self.assertIsNone(genkai_named_reference(source, senses, targets, literal_review=True,
                                                printed_reading='めだい'))
        variants = {'郎等': [dict(key='GENKAI:037525', reading='らうどう', part_of_speech='名')]}
        original = [dict(text='郞等ニ同ジ。')]
        self.assertIsNone(genkai_named_reference(source, original, variants, literal_review=True))
        self.assertEqual(genkai_named_reference(source, original, variants, literal_review=True,
                                               printed_reading='らうどう')['index_id'], 'GENKAI:037525')

    @patch('scripts.prepare_editorial_registration.setsuyo_independent_frame')
    def test_setsuyo_abbreviations_preserve_the_ditto_mark_and_exemplar(self, bound_frame):
        frame = [10, 10, 120, 150]
        bound_frame.return_value = (dict(xyxy=frame, rgb_sha256='pixels'), frame)
        page = dict(page=8, source_id='3439535', raw_text='', source_url='scan', iiif_canvas_id='canvas')
        marker = [35, 62, 10, 13]
        decision = dict(key='marker', page=8, headword='天耳通', review_status='draft')
        decision.update(dictionary='setsuyo', receipt='receipt.json', receipt_sha256='prior', receipt_ordinal=0)
        pin = dict(prior_headword_draft='天耳通', prior_status='draft', marker_bbox=marker, outcome='headword',
                   headword='天耳通', note='同じ欄の天眼通の末字を繰り返す', headword_xyxy=[14, 60, 62, 140],
                   abbreviation=dict(printed='天耳―', suffix='通',
                                     exemplar=dict(quote='天眼通', xyxy=[68, 10, 118, 70])))
        result = setsuyo_adjudicated_marker(pin, Path('/scan'), decision, page, 'image', marker)
        self.assertEqual(result['headword'], '天耳通')
        self.assertEqual(result['headword_citation']['raw_text'], '天耳―')
        self.assertEqual(result['abbreviation_exemplar']['raw_text'], '天眼通')
        self.assertEqual(result['abbreviation_exemplar']['image_region'], [68, 10, 50, 60])
        item = make_item(result, None, 'plan')
        self.assertEqual(item['detail']['original_text'], '天耳―')
        self.assertEqual(item['detail']['machine_extraction']['fields'][0]['values'][0]['text'], '天耳―')
        self.assertEqual(item['record']['fields']['headword'][0]['text'], '天耳通')
        pin['abbreviation']['exemplar']['xyxy'] = [14, 55, 62, 70]
        with self.assertRaisesRegex(ValueError, 'lost the original mark or its exemplar'):
            setsuyo_adjudicated_marker(pin, Path('/scan'), decision, page, 'image', marker)

    @patch('scripts.prepare_editorial_registration.setsuyo_independent_frame')
    def test_setsuyo_prefix_abbreviation_requires_a_printed_mark_and_exemplar(self, bound_frame):
        frame = [10, 10, 120, 150]
        bound_frame.return_value = (dict(xyxy=frame, rgb_sha256='pixels'), frame)
        page = dict(page=22, source_id='3439535', raw_text='', source_url='scan', iiif_canvas_id='canvas')
        marker = [35, 62, 10, 13]
        decision = dict(key='marker', page=22, headword=None, review_status='hold',
                        dictionary='setsuyo', receipt='receipt.json', receipt_sha256='prior', receipt_ordinal=0)
        proof = dict(printed='――大夫', prefix='治部', exemplar=dict(quote='治部', xyxy=[68, 10, 118, 59]))
        pin = dict(prior_headword_draft=None, prior_status='hold', marker_bbox=marker, outcome='headword',
                   headword='治部大夫', note='上方の治部に続く官名', headword_xyxy=[14, 60, 62, 140],
                   abbreviation=proof)
        row = setsuyo_adjudicated_marker(pin, Path('/scan'), decision, page, 'image', marker)
        item = make_item(row, None, 'plan')
        self.assertEqual(item['detail']['original_text'], '――大夫')
        self.assertEqual(item['record']['fields']['headword'][0]['text'], '治部大夫')
        self.assertEqual(row['abbreviation_exemplar']['image_region'], [68, 10, 50, 49])
        one_mark = setsuyo_adjudicated_marker(dict(pin, abbreviation=dict(proof, printed='―大夫')),
                                              Path('/scan'), decision, page, 'image', marker)
        self.assertEqual(one_mark['headword_citation']['raw_text'], '―大夫')
        for change in (dict(printed='大夫'), dict(prefix='中務'), dict(suffix='治')):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'lost the original mark or its exemplar'):
                setsuyo_adjudicated_marker(dict(pin, abbreviation=dict(proof, **change)),
                                           Path('/scan'), decision, page, 'image', marker)

    def test_relative_reference_requires_the_preceding_index_entry_in_the_same_printed_band(self):
        row = dict(index_id='GENKAI:038249', page=616)
        previous = dict(key='GENKAI:038248', page=616, reading='れんみやう')
        anchor = dict(page=616, raw_text=previous['reading'], image_region=[3106, 387, 57, 157])
        fields = dict(
            reference_target_heading=[anchor],
            scan_transcription_heading=[dict(page=616, image_region=[3037, 384, 61, 158])],
            senses=[dict(text='前條ノ語ニ同ジ。',source_segments=[dict(image_region=[3039,600,61,380])])],
        )
        self.assertEqual(genkai_previous_reference(row, fields, previous, previous['key']), dict(
            index_id=previous['key'], word=previous['reading'], part_of_speech=None, relation='前條ノ語ニ同ジ'))
        with self.assertRaisesRegex(ValueError, 'preceding-entry'):
            genkai_previous_reference(row, fields, previous, 'GENKAI:038247')
        other_band = dict(fields, reference_target_heading=[dict(anchor, image_region=[3106, 1300, 57, 157])])
        with self.assertRaisesRegex(ValueError, 'preceding-entry'):
            genkai_previous_reference(row, other_band, previous, previous['key'])
        extended = dict(fields, reference_target_heading=[dict(anchor, image_region=[3276,390,57,157])])
        with self.assertRaisesRegex(ValueError, 'preceding-entry'):
            genkai_previous_reference(row, extended, previous, previous['key'])
        extended['reference_target_tail'] = [dict(page=616, image_region=[3106,660,57,157])]
        self.assertEqual(genkai_previous_reference(row, extended, previous, previous['key'])['index_id'], previous['key'])

    def test_setsuyo_note_update_preserves_reading_and_distinguishes_glosses(self):
        row = dict(dictionary='setsuyo', key='marker', headword='銚子')
        old = dict(id=stable_id('marker'), extraction_id='marker', headword='銚子', reading='テウシ',
                   forms=[dict(text='銚子', type='headword'), dict(text='テウシ', type='reading')], senses=[],
                   machine_extraction=dict(definition_status='not_extracted', editorial_receipt=dict(receipt='prior'),
                                           fields=[dict(name='reading', values=[dict(text='テウシ')])],
                                           citations=[dict(id='1', quote='銚子'), dict(id='2', quote='テウシ')]))
        citation = dict(source_id='3439535', page=74, volume='本文', raw_text='酒器',
                        source_url='https://dl.ndl.go.jp/pid/3439535/1/74', iiif_canvas_id=None,
                        char_start=0, char_end=2, image_region=[65, 140, 84, 41], ocr_ranges=[],
                        evidence_kind='image_transcription_unreviewed')
        for kind in ('definition', 'annotations'):
            pin = dict(registration_sha256=digest(canonical(row)), previous_detail_sha256=digest(canonical(old)),
                       kind=kind, text='酒器', note_xyxy=[65, 140, 149, 181], page=74)
            prepared = dict(row, note_supplement=dict(audit=pin, citation=citation))
            earlier, item = setsuyo_note_update(prepared, old, pin)
            detail = item['detail']
            self.assertEqual(earlier, old)
            self.assertEqual(detail['reading'], old['reading'])
            self.assertEqual(detail['machine_extraction']['citations'][:2], old['machine_extraction']['citations'])
            self.assertEqual(detail['machine_extraction']['fields'][-1]['name'], kind)
            self.assertEqual([s['definition_original'] for s in detail['senses']],
                             ['酒器'] if kind == 'definition' else [])
            self.assertEqual(setsuyo_note_update(prepared, detail, pin), (old, None))
            with self.assertRaisesRegex(ValueError, 'prior detail changed'):
                setsuyo_note_update(prepared, dict(old, reading='チョウシ'), pin)

    def test_setsuyo_note_can_cite_a_list_divided_across_columns(self):
        row = dict(dictionary='setsuyo', key='marker', headword='六塵')
        old = dict(id=stable_id('marker'), extraction_id='marker', headword='六塵', senses=[],
                   machine_extraction=dict(definition_status='not_extracted', editorial_receipt={},
                                           fields=[], citations=[dict(id='1', quote='六塵')]))
        parts = [dict(text='色聲香味', xyxy=[80, 200, 130, 340]),
                 dict(text='觸法', xyxy=[20, 20, 65, 110])]
        pin = dict(registration_sha256=digest(canonical(row)), previous_detail_sha256=digest(canonical(old)),
                   kind='annotations', text='色聲香味觸法', note_parts=parts, page=8)
        citations = [dict(source_id='3439535', page=8, volume='本文', raw_text=part['text'],
                          source_url='scan', iiif_canvas_id='canvas', char_start=0, char_end=len(part['text']),
                          image_region=[x, y, r - x, b - y], ocr_ranges=[],
                          evidence_kind='image_transcription_unreviewed')
                     for part in parts for x, y, r, b in [part['xyxy']]]
        prepared = dict(row, note_supplement=dict(audit=pin, citations=citations))
        _, item = setsuyo_note_update(prepared, old, pin)
        detail = item['detail']
        self.assertEqual([c['quote'] for c in detail['machine_extraction']['citations']],
                         ['六塵', '色聲香味', '觸法'])
        self.assertEqual([c['id'] for c in detail['machine_extraction']['citations']], ['1', '2', '3'])
        self.assertEqual(setsuyo_note_update(prepared, detail, pin), (old, None))
        citations.reverse()
        with self.assertRaisesRegex(ValueError, 'does not belong'):
            setsuyo_note_update(prepared, old, pin)

    def test_setsuyo_reading_update_keeps_prior_fields_and_rejects_a_stale_source(self):
        row = dict(dictionary='setsuyo', key='marker', headword='禾')
        registration = digest(canonical(row))
        old = dict(id=stable_id('marker'), extraction_id='marker', headword='禾', reading=None,
                   forms=[dict(text='禾', type='headword')], senses=[],
                   machine_extraction=dict(record_sha256=registration,
                                           editorial_receipt=dict(receipt='earlier'),
                                           fields=[dict(name='headword', values=[dict(text='禾')])],
                                           citations=[dict(id='1', quote='禾')]))
        pin = dict(registration_sha256=registration, previous_detail_sha256=digest(canonical(old)), page=5,
                   reading=dict(quote='イネ', xyxy=[65, 35, 86, 110]))
        citation = dict(source_id='3439535', page=5, volume='本文', raw_text='イネ',
                        source_url='https://dl.ndl.go.jp/pid/3439535/1/5', iiif_canvas_id=None,
                        char_start=0, char_end=2, image_region=[65, 35, 21, 75], ocr_ranges=[],
                        evidence_kind='image_transcription_unreviewed')
        row['reading_supplement'] = dict(audit=pin, citation=citation)
        updated = setsuyo_reading_update(row, old, pin)['detail']
        self.assertEqual(updated['reading'], 'イネ')
        self.assertEqual(updated['id'], old['id'])
        self.assertEqual(updated['senses'], old['senses'])
        self.assertEqual(updated['machine_extraction']['citations'][0], old['machine_extraction']['citations'][0])
        self.assertIsNone(setsuyo_reading_update(row, updated, pin))
        with self.assertRaisesRegex(ValueError, 'prior detail changed'):
            setsuyo_reading_update(row, dict(old, reading='イネ'), pin)

    @patch('scripts.prepare_editorial_registration.setsuyo_independent_frame')
    def test_setsuyo_vertical_iteration_keeps_the_printed_mark_and_search_form(self, frame):
        bounds = [10, 10, 90, 120]
        frame.return_value = (dict(xyxy=bounds, rgb_sha256='pixels'), bounds)
        page = dict(page=86, source_id='3439535', raw_text='', source_url='scan', iiif_canvas_id='canvas')
        marker = [35, 22, 12, 16]
        decision = dict(dictionary='setsuyo', key='marker', page=86, headword='夢々', review_status='draft',
                        receipt='receipt', receipt_sha256='source', receipt_ordinal=1)
        pin = dict(prior_headword_draft='夢々', prior_status='draft', marker_bbox=marker,
                   outcome='headword', headword='夢々', printed_iteration='夢〻',
                   note='縦の反復符号を確認', headword_xyxy=[14, 20, 58, 93])
        row = setsuyo_adjudicated_marker(pin, Path('/scan'), decision, page, 'image', marker)
        item = make_item(row, None, 'plan')
        self.assertEqual(item['detail']['headword'], '夢々')
        self.assertEqual(item['detail']['original_text'], '夢〻')
        fields = item['record']['fields']
        self.assertEqual(fields['headword'][0]['text'], '夢々')
        self.assertEqual(fields['variants'][0]['text'], '夢夢')
        self.assertEqual(fields['variants'][0]['source_segments'][0]['raw_text'], '夢〻')
        with self.assertRaisesRegex(ValueError, 'iteration mark does not match'):
            setsuyo_adjudicated_marker(dict(pin, printed_iteration='悠〻'), Path('/scan'),
                                       decision, page, 'image', marker)

    @patch('scripts.prepare_editorial_registration.setsuyo_independent_frame')
    def test_setsuyo_adjudication_keeps_reading_in_its_verified_box(self, bound_frame):
        frame = [10, 10, 90, 120]
        bound_frame.return_value = (dict(xyxy=frame, rgb_sha256='pixels'), frame)
        page = dict(page=7, source_id='3439535', raw_text='熱', source_url='scan', iiif_canvas_id='canvas')
        marker = [35, 22, 12, 16]
        decision = dict(key='marker', page=7, headword='怒', review_status='draft')
        reading = dict(quote='イカル', xyxy=[65, 35, 86, 110])
        pin = dict(prior_headword_draft='怒', prior_status='draft', marker_bbox=marker, outcome='headword',
                   headword='怒', note='朱点の直下と右傍訓を照合', reading=reading, headword_xyxy=[14, 20, 58, 73])
        result = setsuyo_adjudicated_marker(pin, Path('/scan'), decision, page, 'image', marker)
        self.assertEqual(result['headword_citation']['raw_text'], '怒')
        self.assertEqual(result['headword_citation']['image_region'], [14, 20, 44, 53])
        self.assertEqual(result['reading_citation']['raw_text'], 'イカル')
        self.assertEqual(result['reading_citation']['image_region'], [65, 35, 21, 75])
        self.assertEqual(result['reading_citation']['ocr_ranges'], [])
        reading['xyxy'][2] = 91
        with self.assertRaisesRegex(ValueError, 'outside its verified source frame'):
            setsuyo_adjudicated_marker(pin, Path('/scan'), decision, page, 'image', marker)
        reading['xyxy'][2] = 86
        with self.assertRaisesRegex(ValueError, 'Setsuyo headword is outside'):
            setsuyo_adjudicated_marker(dict(pin, headword_xyxy=[14, 25, 58, 73]), Path('/scan'),
                                       decision, page, 'image', marker)

    def test_genkai_legacy_comparison_only_removes_line_breaks_when_pinned(self):
        raw = '白キ生\r\n絹ノ服。ユマキ。'
        self.assertEqual(comparable_genkai_legacy_text(raw, True), '白キ生絹ノ服。ユマキ。')
        self.assertEqual(comparable_genkai_legacy_text(raw, False), raw)
        self.assertEqual(comparable_genkai_legacy_text('白キ 生\n絹ノ服。', True), '白キ 生絹ノ服。')

    def test_genkai_correction_rejects_a_legacy_citation_from_the_neighbouring_entry(self):
        span = dict(source_id='992954', page=97, char_start=71, char_end=72,
                    raw_text='朝', source_url='page', iiif_canvas_id='canvas', image_region=[4, 5, 6, 7])
        cite = dict(source_id='992954', page=97, span_start=71, span_end=72,
                    quote='朝', source_url='page', canvas_id='canvas', bbox=[4, 5, 6, 7])
        self.assertTrue(legacy_citations_match([span], [cite]))
        self.assertFalse(legacy_citations_match([span], [cite, dict(cite, span_start=72, span_end=78)]))
        self.assertFalse(legacy_citations_match([span], [dict(cite, bbox=[5, 5, 6, 7])]))
        self.assertFalse(legacy_citations_match([span], [dict(cite, quote='牲')]))

    def test_genkai_definition_only_archive_matches_reading_text_and_exact_ocr_range(self):
        text = 'あるくニ同ジ。'
        span = dict(source_id='992954', page=91, char_start=625, char_end=632, raw_text=text)
        evidence = dict(source_id='992954', page=91, ocr_ranges=[dict(char_start=625, char_end=632, raw_text=text)])
        row = dict(senses=[dict(text=text, source_segments=[evidence])])
        old = dict(headword='ありく', reading='ありく', senses=[dict(definition_original=text)])
        detail = dict(headword='歩', reading='ありく')
        self.assertTrue(genkai_definition_only_archive(row, old, detail, [span]))
        self.assertFalse(genkai_definition_only_archive(row, old, detail, [dict(span, char_start=626)]))
        self.assertFalse(genkai_definition_only_archive(row, dict(old, reading='あしく'), detail, [span]))
        self.assertFalse(genkai_definition_only_archive(row, old, detail, []))

    def test_genkai_clipped_legacy_definition_must_end_at_the_same_original_position(self):
        text = '相應フベキ狀ナリ。釣合ヒタリ。'
        tail = '釣合ヒタリ。'
        box = '狀ナリ。釣合ヒタリ。'
        span = dict(source_id='992954', page=522, char_start=3073, char_end=3079, raw_text=tail)
        evidence = dict(source_id='992954', page=522, raw_text=box,
                        ocr_ranges=[dict(char_start=3069, char_end=3079, raw_text=box)])
        row = dict(senses=[dict(text=text, source_segments=[evidence])])
        old = dict(headword='ふさはし', reading='ふさはし', senses=[dict(definition_original=tail)])
        detail = dict(headword='相應', reading='ふさはし')
        self.assertTrue(genkai_definition_only_archive(row, old, detail, [span], clipped=True))
        self.assertFalse(genkai_definition_only_archive(row, old, detail, [span]))
        self.assertFalse(genkai_definition_only_archive(row, old, detail, [dict(span, char_end=3080)], clipped=True))
        self.assertFalse(genkai_definition_only_archive(row, old, detail, [dict(span, page=523)], clipped=True))

    def test_genkai_definition_prefix_cites_the_start_of_consecutive_printed_fragments(self):
        first = dict(source_id='992954', page=97, char_start=20, char_end=23, raw_text='聲。サ')
        prefix = dict(source_id='992954', page=97, char_start=4, char_end=6, raw_text='ア。')
        full_next = dict(source_id='992954', page=97, char_start=4, char_end=11, raw_text='ア。ドリヤ。')
        segments = [dict(span, ocr_ranges=[span]) for span in (first, full_next)]
        row = dict(scan_transcription_heading=[dict(raw_text='いさ')],
                   senses=[dict(text='聲。サア。ドリヤ。', source_segments=segments)])
        old = dict(headword='いさ', reading='いさ', senses=[dict(definition_original='聲。サア。')])
        detail = dict(headword='いざ', reading='いざ')
        self.assertTrue(genkai_definition_only_archive(row, old, detail, [first, prefix], prefix=True))
        self.assertFalse(genkai_definition_only_archive(row, old, detail, [first, prefix]))
        self.assertFalse(genkai_definition_only_archive(row, old, detail, [prefix, first], prefix=True))
        self.assertFalse(genkai_definition_only_archive(
            row, old, detail, [first, dict(prefix, char_start=5)], prefix=True))
        self.assertFalse(genkai_definition_only_archive(
            dict(row, scan_transcription_heading=[dict(raw_text='いそ')]),
            old, detail, [first, prefix], prefix=True))

    def test_genkai_corrected_definition_prefix_keeps_the_exact_legacy_ocr_span(self):
        ocr, printed = '見エス所', '見エヌ所'
        span = dict(source_id='992954', page=120, char_start=20, char_end=24, raw_text=ocr)
        box = dict(span, char_end=27, raw_text=ocr + '、云フ')
        segment = dict(box, raw_text=printed + '、云フ', ocr_ranges=[box])
        row = dict(senses=[dict(text=segment['raw_text'], source_segments=[segment])])
        old = dict(headword='うしろめたし', reading='うしろめたし', senses=[dict(definition_original=ocr)])
        detail = dict(reading='うしろめたし')
        self.assertTrue(genkai_definition_only_archive(
            row, old, detail, [span], clipped=True, corrected_prefix=printed))
        self.assertFalse(genkai_definition_only_archive(
            row, old, detail, [dict(span, char_start=21)], clipped=True, corrected_prefix=printed))
        self.assertFalse(genkai_definition_only_archive(
            row, old, detail, [span], clipped=True, corrected_prefix='見エル所'))
        self.assertFalse(genkai_definition_only_archive(
            row, old, detail, [span], corrected_prefix=printed))

    def test_genkai_old_senses_follow_their_independent_printed_definitions_and_example(self):
        def proof(start, text):
            return dict(source_id='992954', page=125, char_start=start, char_end=start + len(text),
                        raw_text=text, image_region=[4, 5, 6, 7], source_url='page', iiif_canvas_id='canvas')

        def bound(start, raw, printed):
            return dict(text=printed, source_segments=[dict(proof(start, printed), ocr_ranges=[proof(start, raw)])])

        def prior(span, modern):
            return dict(definition_original=span['raw_text'], definition_modern=modern, citations=[dict(
                source_id='992954', page=125, span_start=span['char_start'], span_end=span['char_end'],
                quote=span['raw_text'], source_url='page', canvas_id='canvas', bbox=[4, 5, 6, 7])])

        second, third = proof(33, '映ル。'), proof(50, '變ハル。「色-」')
        transfers = [dict(position=2, old_source_sha256=digest(canonical([second]))),
                     dict(position=3, context_position=1, old_source_sha256=digest(canonical([third])))]
        evidence = dict(audit=dict(sense_transfers=transfers), sense_sources=[[second], [third]],
                        source_segments=[second, third])
        row = dict(key='example', corrected_legacy_ocr=evidence, senses=[bound(10, '移ル。', '移ル。'),
            bound(30, '(二)映ル。', '（二）映ル。'), bound(50, '變ハル。', '變ハル。')],
            printed_context=[bound(54, '「色-」', '「色―」')])
        old = dict(headword='うつろふ', reading='うつろふ', original_text='移ル。(二)映ル。變ハル。「色-」',
                   senses=[prior(second, '映る。'), prior(third, '変わる。')])
        detail = dict(reading='うつろふ', senses=[dict(id=i) for i in range(1, 4)])
        self.assertEqual(genkai_sense_transfers(row, old, detail), list(zip(detail['senses'][1:], old['senses'])))
        with self.assertRaisesRegex(ValueError, 'different original evidence'):
            genkai_sense_transfers(dict(row, printed_context=[bound(64, '「色-」', '「色―」')]), old, detail)
        with self.assertRaisesRegex(ValueError, 'different original evidence'):
            genkai_sense_transfers(row, dict(old, senses=old['senses'][::-1]), detail)
        transfers[1]['position'] = 2
        with self.assertRaisesRegex(ValueError, 'Invalid Genkai legacy sense destinations'):
            genkai_sense_transfers(row, old, detail)

    def test_genkai_transferred_sense_allows_a_verified_internal_stop_and_a_cited_variant(self):
        def span(start, text):
            return dict(source_id='992954', page=141, char_start=start, char_end=start + len(text), raw_text=text)

        def part(start, text, printed):
            source = span(start, text)
            return dict(source, raw_text=printed, ocr_ranges=[source])

        def citation(source):
            return dict(source_id=source['source_id'], page=source['page'], span_start=source['char_start'],
                        span_end=source['char_end'], quote=source['raw_text'])

        a, b = '早カラズ。速カナ', 'ラズノロシ。後ル。'
        literal = '（一）' + a + 'ラズ。ノロシ。後ル。'
        definition = dict(text=literal, source_segments=[
            part(10, '(一)' + a, '（一）' + a), part(40, b, 'ラズ。ノロシ。後ル。')])
        prior = [citation(span(13, a)), citation(span(40, b))]
        period = len(a + 'ラズ')
        self.assertTrue(genkai_sense_source_matches(definition, {}, prior, a + b, period_at=period))
        self.assertFalse(genkai_sense_source_matches(definition, {}, prior, a + b, period_at=period - 1))
        self.assertFalse(genkai_sense_source_matches(definition, {}, prior, a + b))

        second = dict(text='（二）鈍シ。', source_segments=[part(60, '(二)鈍シ。', '（二）鈍シ。')])
        variant = dict(text='遲鈍', source_segments=[part(66, '遲鈍', '遲鈍')])
        prior = [citation(span(63, '鈍シ。')), citation(span(66, '遲鈍'))]
        self.assertTrue(genkai_sense_source_matches(second, variant, prior, '鈍シ。遲鈍'))
        self.assertFalse(genkai_sense_source_matches(second, variant, prior[:1], '鈍シ。遲鈍'))

    def test_genkai_old_ruby_is_anchored_to_its_cited_neighbour(self):
        anchor = dict(source_id='992954', source_url='page', page=138, bbox=[4086, 1576, 58, 447],
                      quote='タスクルコト。救フコト。加勢。助勢。')
        detail = dict(machine_extraction=dict(fields=[dict(name='definition', values=[dict(citations=[anchor])])]))
        ruby = dict(field='definition', value=0, citation=0, anchor='助勢', printed='スケゼイ')
        old = dict(anchor, bbox=[4128, 1916, 40, 96], quote='スケゼイ')
        self.assertTrue(genkai_peer_ruby_matches(detail, old, ruby))
        self.assertFalse(genkai_peer_ruby_matches(detail, old, dict(ruby, anchor='応援')))
        self.assertFalse(genkai_peer_ruby_matches(detail, dict(old, page=139), ruby))
        self.assertFalse(genkai_peer_ruby_matches(detail, dict(old, bbox=[3995, 1916, 40, 96]), ruby))

    def test_genkai_old_sense_can_cite_the_complete_first_fragment_of_a_longer_definition(self):
        def bound(start, raw, printed):
            return dict(source_id='992954', page=148, raw_text=printed,
                        ocr_ranges=[dict(char_start=start, char_end=start + len(raw), raw_text=raw)])

        start = 164
        raw, printed = '心ニ忘レズ。', '（二）心ニ忘レズ。'
        sense = dict(text=printed + '識ス。', source_segments=[bound(start - 3, '(二)' + raw, printed),
                     bound(180, '詞ス。', '識ス。')])
        prior = [dict(source_id='992954', page=148, span_start=start, span_end=start + len(raw), quote=raw)]
        self.assertTrue(genkai_sense_source_matches(sense, {}, prior, raw, prefix_parts=1))
        self.assertFalse(genkai_sense_source_matches(sense, {}, prior, raw))
        self.assertFalse(genkai_sense_source_matches(sense, {}, prior, raw, prefix_parts=2))
        self.assertFalse(genkai_sense_source_matches(sense, dict(text='記憶'), prior, raw, prefix_parts=1))
        self.assertFalse(genkai_sense_source_matches(sense, {}, [dict(prior[0], page=149)], raw, prefix_parts=1))

    def test_genkai_legacy_sense_keeps_the_literal_old_tail_with_one_verified_glyph(self):
        raw = '能クス。働ク〓ヲ得。'
        def piece(start, text, printed):
            return dict(source_id='992954', page=173, raw_text=printed,
                        ocr_ranges=[dict(char_start=start, char_end=start + len(text), raw_text=text)])

        tail = piece(1227, raw, '能クス。働クヿヲ得。')
        first = piece(1225, '(三)', '（三）')
        row = dict(text=first['raw_text'] + tail['raw_text'], source_segments=[first, tail])
        cites = [dict(source_id='992954', page=173, span_start=1227, span_end=1227 + len(raw), quote=raw)]
        i = raw.index('〓')
        self.assertTrue(genkai_sense_source_matches(row, {}, cites, raw, suffix_parts=1, corrected_glyph_at=i))
        self.assertFalse(genkai_sense_source_matches(row, {}, cites, raw, suffix_parts=1))
        self.assertFalse(genkai_sense_source_matches(row, {}, cites, raw, suffix_parts=1, corrected_glyph_at=i-1))
        self.assertFalse(genkai_sense_source_matches(row, {}, cites, raw, prefix_parts=1, suffix_parts=1))
        raw = 'エイヤツト。ウヤウ。'
        printed = 'エイヤツト。ヤウヤウ。'
        row = dict(text=printed, source_segments=[piece(929, raw, printed)])
        cites = [dict(source_id='992954', page=173, span_start=929, span_end=929 + len(raw), quote=raw)]
        self.assertTrue(genkai_sense_source_matches(row, {}, cites, raw, restored_glyph_at=len('エイヤツト。')))
        self.assertFalse(genkai_sense_source_matches(row, {}, cites, raw, restored_glyph_at=len('エイヤツト。ヤ')))

    def test_genkai_archived_inflections_match_the_printed_table_and_the_old_citation(self):
        printed, ocr = 'いそ・ぐ・グ・ゲ・ガ・ギ・ゲ', 'いそぐ·ク·ゲ·ガ·ギ'
        reading = 'いそぐ'
        citation = dict(start=10, end=10 + len(ocr), bbox=[1, 2, 3, 4], page=99,
                        quote=ocr, page_id='992954_99')
        segment = dict(raw_text=printed, source_id='992954', page=99, image_region=citation['bbox'],
                       ocr_ranges=[dict(char_start=citation['start'], char_end=citation['end'], raw_text=ocr)])
        row = dict(key='GENKAI:002175', reading=reading, scan_transcription_heading=[segment])
        conjugation = 'ガ行四段活用・原辞書の活用表'
        forms = [dict(text='いそ' + suffix, type='inflected', conjugation=conjugation,
                      evidence=dict(stem='いそ', surface='いそ' + suffix, printed_ending=ending,
                                    citations=[citation])) for suffix, ending in zip('げがぎ', 'ゲガギ')]
        pin = dict(definition_only=True, retained_paradigm=dict(
            quote=ocr, printed_quote=printed, conjugation=conjugation))
        self.assertEqual(genkai_archived_inflections(row, dict(forms=forms), pin), forms)
        old = dict(headword=reading, reading=reading, artifact_id='ocr:99', forms=forms)
        lookup = [dict(surface=reading, form_type=kind, conjugation=None,
                       provenance=dict(artifact_id='ocr:99')) for kind in ('headword', 'reading')]
        lookup.extend(dict(surface=f['text'], form_type='inflected', conjugation=conjugation,
                           provenance=f['evidence']) for f in forms)
        audit = dict(pin, method='image_verified_same_printed_entry')
        self.assertTrue(verified_legacy_forms(old, lookup, dict(forms=forms), audit))
        self.assertFalse(verified_legacy_forms(old, lookup[:-1], dict(forms=forms), audit))
        with self.assertRaisesRegex(ValueError, 'no longer matches the original'):
            genkai_archived_inflections(dict(row, reading='いぞぐ'), dict(forms=forms), pin)
        with self.assertRaisesRegex(ValueError, 'disagree with the printed table'):
            genkai_archived_inflections(row, dict(forms=forms[:-1]), pin)

    def test_coordinate_archive_requires_the_original_entry_key_in_each_lookup(self):
        old = dict(headword='なににも', reading='なににも', artifact_id='ocr:262',
                   extraction_id='1870700_262_3566_2316', forms=[])
        provenance = dict(artifact_id=old['artifact_id'], entry_key=old['extraction_id'])
        lookup = [dict(surface=old[kind], form_type=kind, conjugation=None, provenance=provenance)
                  for kind in ('headword', 'reading')]
        audit = dict(previous_entry_key=old['extraction_id'])
        self.assertTrue(verified_legacy_forms(old, lookup, {}, audit))
        self.assertFalse(verified_legacy_forms(old, lookup, {}, {}))
        self.assertFalse(verified_legacy_forms(old, lookup, {}, dict(previous_entry_key='another-entry')))
        lookup[1] = dict(lookup[1], provenance=dict(provenance, entry_key='another-entry'))
        self.assertFalse(verified_legacy_forms(old, lookup, {}, audit))

    def test_genkai_archived_inflections_keep_the_form_indexed_before_joined_ocr_endings_were_read(self):
        printed, ocr = 'うしろめた・し・キ・ケレ・ク・ク', 'うしろめたし·キケレ·ク·ク'
        citation = dict(start=10, end=10 + len(ocr), bbox=[1, 2, 3, 4], page=120,
                        quote=ocr, page_id='992954_120')
        segment = dict(raw_text=printed, source_id='992954', page=120, image_region=citation['bbox'],
                       ocr_ranges=[dict(char_start=citation['start'], char_end=citation['end'], raw_text=ocr)])
        row = dict(key='GENKAI:003733', reading='うしろめたし', scan_transcription_heading=[segment])
        conjugation = 'ク活用・原辞書の活用表'
        forms = [dict(text='うしろめたく', type='inflected', conjugation=conjugation,
                      evidence=dict(stem='うしろめた', surface='うしろめたく', printed_ending='ク',
                                    citations=[citation]))]
        paradigm = dict(quote=ocr, printed_quote=printed, conjugation=conjugation)
        pin = dict(definition_only=True, retained_paradigm=dict(paradigm, joined_unindexed_endings=['キ', 'ケレ']))
        self.assertEqual(genkai_archived_inflections(row, dict(forms=forms), pin), forms)
        with self.assertRaisesRegex(ValueError, 'corresponding joined OCR endings'):
            genkai_archived_inflections(row, dict(forms=forms),
                dict(pin, retained_paradigm=dict(paradigm, joined_unindexed_endings=['ケレ', 'キ'])))
        with self.assertRaisesRegex(ValueError, 'disagree with the printed table'):
            genkai_archived_inflections(row, dict(forms=forms), dict(pin, retained_paradigm=paradigm))

    def test_genkai_inflections_retained_before_a_damaged_ocr_tail(self):
        printed, ocr = 'うちと・く・クル・クレ・ケ・ケ・ケヨ', 'うちと·く·クル·クレ·ケッケ·ケ日'
        citation = dict(start=10, end=10 + len(ocr), bbox=[1, 2, 3, 4], page=123,
                        quote=ocr, page_id='992954_123')
        segment = dict(raw_text=printed, source_id='992954', page=123, image_region=citation['bbox'],
                       ocr_ranges=[dict(char_start=citation['start'], char_end=citation['end'], raw_text=ocr)])
        row = dict(key='GENKAI:003922', reading='うちとく', scan_transcription_heading=[segment])
        conjugation = 'カ行下二段活用・原辞書の活用表'
        forms = [dict(text=surface, type='inflected', conjugation=conjugation, evidence=dict(
            stem='うちと', surface=surface, printed_ending=ending, citations=[citation]))
            for surface, ending in [('うちとくる', 'クル'), ('うちとくれ', 'クレ')]]
        paradigm = dict(quote=ocr, printed_quote=printed, conjugation=conjugation,
                        unindexed_ocr_tail=['ケッケ', 'ケ日'])
        pin = dict(definition_only=True, retained_paradigm=paradigm)
        self.assertEqual(genkai_archived_inflections(row, dict(forms=forms), pin), forms)
        with self.assertRaisesRegex(ValueError, 'different damaged OCR tail'):
            genkai_archived_inflections(row, dict(forms=forms), dict(pin, retained_paradigm=dict(
                paradigm, unindexed_ocr_tail=['クレ', 'ケッケ', 'ケ日'])))
        with self.assertRaisesRegex(ValueError, 'disagree with the printed table'):
            genkai_archived_inflections(row, dict(forms=forms[:-1]), pin)

    def test_genkai_inflections_retain_only_the_old_forms_between_misread_endings(self):
        printed, ocr = 'つた・ふ・フ・ヘ・ハ・ヒ・ヘ', 'つた·ふ·ラ·ヘ·ム·ヒ·ヘ'
        citation = dict(start=10, end=10 + len(ocr), bbox=[1, 2, 3, 4], page=411,
                        quote=ocr, page_id='992954_411')
        segment = dict(raw_text=printed, source_id='992954', page=411, image_region=citation['bbox'],
                       ocr_ranges=[dict(char_start=citation['start'], char_end=citation['end'], raw_text=ocr)])
        row = dict(key='GENKAI:024524', reading='つたふ', scan_transcription_heading=[segment])
        conjugation = 'ハ行四段活用・原辞書の活用表'
        forms = [dict(text=surface, type='inflected', conjugation=conjugation, evidence=dict(
            stem='つた', surface=surface, printed_ending=ending, citations=[citation]))
            for surface, ending in [('つたへ', 'ヘ'), ('つたひ', 'ヒ')]]
        paradigm = dict(quote=ocr, printed_quote=printed, conjugation=conjugation,
                        unindexed_ocr_positions=[1, 3])
        pin = dict(definition_only=True, retained_paradigm=paradigm)
        self.assertEqual(genkai_archived_inflections(row, dict(forms=forms), pin), forms)
        with self.assertRaisesRegex(ValueError, 'different damaged OCR endings'):
            genkai_archived_inflections(row, dict(forms=forms),
                dict(pin, retained_paradigm=dict(paradigm, unindexed_ocr_positions=[1, 4])))
        with self.assertRaisesRegex(ValueError, 'disagree with the printed table'):
            genkai_archived_inflections(row, dict(forms=forms[:-1]), pin)

    def test_genkai_partition_requires_identical_citations_in_repeated_ocr_senses(self):
        old_id = '17'
        first = dict(definition_modern=None, ocr_status='uncorrected', citations=[{'quote': '炙'}])
        other = dict(first, citations=[{'quote': '零落'}])
        old = dict(senses=[first, other], examples=[], forms=[])
        conn = Mock()
        conn.execute.return_value.fetchone.return_value = {'detail': old}
        keys = ['GENKAI:001023', 'GENKAI:001024']
        pin = dict(previous_sha256=digest(canonical(old)), parts=keys,
                   members=dict.fromkeys(keys), repeated_sense_citations=2)
        rows = [(dict(key=key, legacy_ocr_partition={'previous_id': old_id}), None) for key in keys]
        held = {key: [old_id] for key in keys}
        with self.assertRaisesRegex(ValueError, 'partition source changed'):
            prepare_legacy_partitions(conn, rows, held, {}, {}, {old_id: pin}, {})

    def test_genkai_partition_rejects_page_marks_that_overlap_an_entry(self):
        old_id, key = '17', 'GENKAI:012275'
        span = dict(page=236, char_start=2101, char_end=2105, raw_text='ご(名)')
        citation = dict(page=236, span_start=2101, span_end=2105, quote='ご(名)')
        old = dict(senses=[dict(definition_modern=None, ocr_status='uncorrected', citations=[citation])],
                   examples=[], forms=[])
        conn = Mock()
        conn.execute.return_value.fetchone.return_value = {'detail': old}
        source = dict(old_source_sha256=digest(canonical([span])))
        pin = dict(previous_sha256=digest(canonical(old)), parts=[key], members={key: source},
                   archived_page_marks=source)
        row = dict(key=key, legacy_ocr_partition=dict(previous_id=old_id, source_segments=[span],
                                                      archived_page_marks=[span]))
        with self.assertRaisesRegex(ValueError, 'archived page mark conflicts'):
            prepare_legacy_partitions(conn, [(row, None)], {key: [old_id]}, {}, {}, {old_id: pin}, {})

    def test_genkai_indexed_peer_must_cover_the_archived_tail(self):
        source = dict(source_id='992954', page=98, bbox=[41, 20, 20, 95])
        lead, tail = dict(source, bbox=[76, 40, 10, 20]), dict(source, bbox=[40, 64, 22, 18])
        detail = dict(id='17', headword_index=dict(entry_id='GENKAI:002049'),
                      senses=[dict(citations=[source])])
        conn = Mock()
        conn.execute.return_value.fetchone.return_value = dict(detail=detail)
        pinned = dict(id='17', index_id='GENKAI:002049', citation_count=1,
                      citations_sha256=digest(canonical([tail])), detail_sha256=digest(canonical(detail)))
        self.assertEqual(genkai_indexed_peer(conn, dict(indexed_peer=pinned), [lead, tail]), (detail, [lead]))
        wrong = dict(tail, bbox=[76, 64, 22, 18])
        pinned['citations_sha256'] = digest(canonical([wrong]))
        with self.assertRaisesRegex(ValueError, 'does not cover the old citation'):
            genkai_indexed_peer(conn, dict(indexed_peer=pinned), [lead, wrong])

    def test_genkai_corrected_peer_must_cover_the_interleaved_source(self):
        context = dict(page=203, source_id='992954', source_url='scan')
        middle = dict(context, span_start=175, span_end=178, quote='長短ア')
        legacy = [dict(context, quote='衆人'), middle, dict(context, quote='凶歲')]
        source = dict(context, ocr_ranges=[dict(char_start=175, char_end=178, raw_text='長短ア')])
        peer = dict(id='2', headword_index=dict(entry_id='GENKAI:009708'), senses=[dict(citations=[source])],
                    machine_extraction=dict(editorial_receipt=dict(corrected_legacy_ocr=dict(previous_id='3'))))
        pin = dict(id='2', index_id='GENKAI:009708', corrected_legacy_previous_id='3', citation_count=1,
                   citation_positions=[1], citations_sha256=digest(canonical([middle])))
        self.assertEqual(genkai_indexed_peer(None, dict(indexed_peer=pin), legacy, peer),
                         (peer, [legacy[0], legacy[2]]))
        with self.assertRaisesRegex(ValueError, 'does not cover the old citation'):
            genkai_indexed_peer(None, dict(indexed_peer=dict(pin, corrected_legacy_previous_id='4')), legacy, peer)
        with self.assertRaisesRegex(ValueError, 'Indexed Genkai neighbour has changed'):
            genkai_indexed_peer(None, dict(indexed_peer=dict(pin, citation_positions=[2])), legacy, peer)

    def test_literal_genkai_senses_keep_intervals_across_scan_boundary(self):
        first = 'あかす(他動)明(一)アキラカ'
        second = 'ニナス。(二)顯ハス。'
        parts = [
            {'page': 71, 'raw_text': first, 'char_start': 20, 'char_end': 20 + len(first)},
            {'page': 72, 'raw_text': second, 'char_start': 0, 'char_end': len(second)},
        ]
        index = {'reading': 'あかす', 'heading': '明'}
        senses = genkai_senses('（一）アキラカニナス。（二）顯ハス。', parts, index)
        self.assertEqual([sense['text'] for sense in senses], ['アキラカニナス。', '顯ハス。'])
        self.assertEqual([(p['page'], p['raw_text']) for p in senses[0]['source_segments']],
                         [(71, 'アキラカ'), (72, 'ニナス。')])
        self.assertIsNone(genkai_senses('ニナス。(二)顯ハス。', parts, index))

    def test_genkai_image_quote_cannot_attach_to_a_nonadjacent_scan(self):
        row = {'receipt_sha256': 'abcd', 'page': 626}
        review = {'receipt_sha256': 'abcd', 'note': '両コマの原画像を照合',
                  'parts': [{'page': 626}, {'page': 628}]}
        with self.assertRaisesRegex(ValueError, 'consecutive leaves'):
            image_genkai_fields(review, row, {}, [])

    @patch('scripts.prepare_editorial_registration.file_hash', return_value='scan')
    @patch('scripts.prepare_editorial_registration.image_size', return_value=(100, 100))
    def test_genkai_scan_review_retains_specific_ocr_and_continuation(self, _size, _sha):
        rect = [8, 3, 14, 19]
        pages = {
            n: dict(page=n, raw_text=text, line_regions=[[0, len(text), *rect]], source_id='992954',
                    source_url=f'source-{n}', iiif_canvas_id=f'canvas-{n}')
            for n, text in ((593, '「和ヤヤラケヤウ'), (594, '三一〇、'))
        }
        row = dict(index_id='GENKAI:036543', page=593, receipt_sha256='receipt', reading='やはらぐ', heading='和')
        first = dict(page=593, box=0, xyxy=[8, 9, 14, 19], ocr='「和ヤヤラケヤウ',
                     ocr_slice=[2, 8], quote='ヤハラゲヤウ')
        second = dict(page=594, box=0, xyxy=rect, ocr='三一〇、', quote='ニナス。')
        heading = dict(first, xyxy=[8, 3, 14, 9], ocr_slice=[0, 2], quote='和')
        pin = dict(index_reading='やはらぐ', index_heading='和', receipt_sha256='receipt', note='原画像を照合',
                   image_sha256={'593': 'scan', '594': 'scan'}, printed_heading=[heading], senses=[[first, second]])
        result = genkai_scan_fields(pin, row, pages, Path('/scans'))
        self.assertEqual(result['senses'][0]['text'], 'ヤハラゲヤウニナス。')
        parts = result['senses'][0]['source_segments']
        self.assertEqual([p['page'] for p in parts], [593, 594])
        self.assertEqual([p['ocr_ranges'][0]['raw_text'] for p in parts], ['ヤヤラケヤウ', '三一〇、'])
        second['xyxy'] = [18, 3, 24, 19]
        with self.assertRaisesRegex(ValueError, 'matches its OCR source'):
            genkai_scan_fields(pin, row, pages, Path('/scans'))

    def test_genkai_scan_review_cites_original_characters_missed_by_ocr(self):
        from PIL import Image

        image = Image.new('RGB', (100, 100), 'white')
        rect = [40, 10, 49, 22]
        image.putpixel((45, 15), (0, 0, 0))
        tail = dict(page=128, xyxy=rect, quote='シ。', rgb_sha256=digest(image.crop(rect).tobytes()))
        page = dict(page=128, raw_text='馬此輝ノ如', line_regions=[[0, 2, 50, 10, 60, 30],
                    [2, 5, 50, 32, 60, 90]], source_id='992954', source_url='scan', iiif_canvas_id='canvas')
        row = dict(index_id='GENKAI:004315', page=128, receipt_sha256='receipt', reading='うまあぶ', heading='馬虻')
        pin = dict(index_reading='うまあぶ', index_heading='馬虻', receipt_sha256='receipt', note='原画像を照合',
                   image_sha256={'128': 'scan'},
                   printed_heading=[dict(page=128, box=0, xyxy=[50, 10, 60, 30], ocr='馬此', quote='馬虻')],
                   senses=[[dict(page=128, box=1, xyxy=[50, 32, 60, 90], ocr='輝ノ如', quote='蠅ノ如'), tail]])
        pages = {128: page}
        with TemporaryDirectory() as directory, patch('scripts.prepare_editorial_registration.file_hash',
                                                      return_value='scan'):
            scans = Path(directory)
            image.save(scans / '128.jpg', format='PNG')
            result = genkai_scan_fields(pin, row, pages, scans)
            sense, = result['senses']
            self.assertEqual(sense['text'], '蠅ノ如シ。')
            citation = sense['source_segments'][-1]
            self.assertEqual((citation['image_region'], citation['ocr_ranges']), ([40, 10, 9, 12], []))
            tail['rgb_sha256'] = 'different'
            with self.assertRaisesRegex(ValueError, 'unrecognized next column'):
                genkai_scan_fields(pin, row, pages, scans)
            tail['rgb_sha256'] = digest(image.crop(rect).tobytes())
            page['line_regions'].append([0, 1, *rect])
            with self.assertRaisesRegex(ValueError, 'unrecognized next column'):
                genkai_scan_fields(pin, row, pages, scans)

    def test_genkai_named_reference_distinguishes_transitive_and_intransitive_targets(self):
        targets = {'あかむ': [{'key': 'GENKAI:000170', 'part_of_speech': '自動・規・一'},
                            {'key': 'GENKAI:000171', 'part_of_speech': '他動・規・二'}]}
        found = genkai_named_reference('GENKAI:000179', [{'text': 'あかむ(他動)ノ訛。'}], targets)
        self.assertEqual(found['index_id'], 'GENKAI:000171')
        self.assertIsNone(genkai_named_reference('GENKAI:000179', [{'text': 'あかむノ訛。'}], targets))
        self.assertIsNone(genkai_named_reference('GENKAI:000179', [{'text': '次ノ二語ノ訛。'}], targets))

    def test_genkai_literal_reference_checks_exact_targets_and_keeps_ambiguity(self):
        targets = {
            'せきれい': [dict(key='GENKAI:023456', part_of_speech='名')],
            '太極': [dict(key='GENKAI:012345', part_of_speech='名')],
            '大甞會': [dict(key='GENKAI:021672', part_of_speech='名')],
            '井': [dict(key='GENKAI:038774', part_of_speech='名')],
            'やまがに': [dict(key='GENKAI:034567', part_of_speech='名'),
                         dict(key='GENKAI:045678', part_of_speech='名')],
        }
        def resolve(text):
            return genkai_named_reference('GENKAI:000001', [dict(text=text)], targets, literal_review=True)

        self.assertEqual(resolve('鳥ノ名、せきれいニ同ジ。')['index_id'], 'GENKAI:023456')
        self.assertEqual(resolve('太極ノ條ヲ見ヨ。')['relation'], 'ノ條ヲ見ヨ')
        self.assertEqual(resolve('大嘗會ノ條ニ註ス。'), dict(
            index_id='GENKAI:021672', word='大嘗會', catalog_word='大甞會',
            part_of_speech=None, relation='ノ條ニ註ス'))
        self.assertIsNone(resolve('やまがにニ同ジ。'))
        self.assertIsNone(resolve('前條ヲ見ヨ。'))
        self.assertIsNone(resolve('井トイフニ同ジ。'))
        annotation = genkai_named_reference('GENKAI:038858', [dict(text='井トイフニ同ジ。')], targets,
                                           literal_review=True, quotative_review=True)
        self.assertEqual(annotation['index_id'], 'GENKAI:038774')

    def test_genkai_quotation_after_a_confirmed_definition_stays_separate(self):
        index = {'reading': 'あ', 'heading': ''}
        note, after = '呼ブニ應フル聲。', '「ート應ヘテ」'
        raw = 'あ(感)' + note + after
        part = {'page': 71, 'raw_text': raw, 'char_start': 5, 'char_end': 5 + len(raw)}
        data = genkai_senses_and_quotations(note, [part], index)
        self.assertEqual(data['senses'][0]['text'], note)
        self.assertEqual(data['printed_context'][0]['text'], after)
        self.assertEqual(data['printed_context'][0]['source_segments'][0]['char_start'], 5 + len(raw) - len(after))
        self.assertIsNone(genkai_senses_and_quotations(note, [dict(part, raw_text=raw + '(二)次ノ義。')], index))
        self.assertIsNone(genkai_senses_and_quotations(note, [dict(part, raw_text=raw[:-1])], index))

    def test_genkai_literal_trailing_qualifier_counts_as_part_of_definition(self):
        raw = 'あぶす(他動)浴注ギカク。(湯水ナド)'
        part = {'page': 82, 'raw_text': raw, 'char_start': 20, 'char_end': 20 + len(raw)}
        senses = genkai_senses('注ギカク。（湯水ナド）', [part], {'reading': 'あぶす', 'heading': '浴'})
        self.assertEqual(senses[0]['text'], '注ギカク。(湯水ナド)')

    def test_genkai_duplicate_boxes_keep_both_provider_offsets(self):
        raw = 'あれ(代)彼ニ同ジ。'
        n = len(raw)
        page = dict(source_id='992954', page=91, source_url='page', iiif_canvas_id='canvas', raw_text=raw + raw,
                    line_regions=[[0, n, 2, 3, 8, 11], [n, n * 2, 2, 3, 8, 11]])
        region = dict(xyxy=[2, 3, 8, 11], ocr_quote=raw)
        self.assertIsNone(review_region(page, region))
        segment = review_region(page, region, preserve_duplicates=True)
        senses = genkai_senses('彼ニ同ジ。', [segment], {'heading': '', 'reading': 'あれ'})
        proof = senses[0]['source_segments'][0]['ocr_ranges']
        self.assertEqual([(r['box'], r['char_start'], r['raw_text']) for r in proof],
                         [(0, 5, '彼ニ同ジ。'), (1, n + 5, '彼ニ同ジ。')])

    def test_genkai_reviewed_glyph_keeps_the_original_ocr_and_specific_box(self):
        parts = ['あれ(代)', '彼三同ジ。']
        page = dict(source_id='992954', page=91, source_url='page', iiif_canvas_id='canvas',
                    raw_text=''.join(parts), line_regions=[[0, 5, 8, 3, 14, 11], [5, 10, 2, 3, 8, 11]])
        regions = [dict(box=0, xyxy=[8, 3, 14, 11], ocr_quote=parts[0]),
                   dict(box=1, xyxy=[2, 3, 8, 11], ocr_quote=parts[1])]
        spans = [review_region(page, r) for r in regions]
        row = dict(index_id='GENKAI:001565', page=91, receipt_sha256='receipt', review_text='彼ニ同ジ。')
        pin = dict(receipt_sha256='receipt', page=91, image_sha256='scan', box=1,
                   xyxy=regions[1]['xyxy'], ocr_quote=parts[1], box_offset=1, review_offset=1,
                   reviewed='ニ', printed='ニ', note='原画像で「ニ」を確認。')
        proof = genkai_reviewed_glyph(pin, row, dict(heading='', reading='あれ'), spans, regions, {91: page}, {91: 'scan'})
        sense, = proof['senses']
        self.assertEqual(sense['text'], '彼ニ同ジ。')
        self.assertEqual(sense['source_segments'][0]['ocr_ranges'][0]['raw_text'], '彼三同ジ。')
        with self.assertRaisesRegex(ValueError, 'outside the reviewed sense'):
            genkai_reviewed_glyph(dict(pin, box_offset=0), row, dict(heading='', reading='あれ'), spans, regions,
                                 {91: page}, {91: 'scan'})

    def test_genkai_trace_follows_two_pinned_receipts_without_changing_the_latest_scan(self):
        key = 'GENKAI:001565'
        first = dict(index_id=key, source_regions=[{'ocr_quote': '彼ニ同ジ。'}])
        middle = dict(index_id=key, prior_record=first, prior_receipt='first.json', prior_receipt_sha256='a')
        latest = dict(index_id=key, prior_record=middle, prior_receipt='middle.json', prior_receipt_sha256='b')
        files = {'first.json': ({'records': [first], 'image_sha256': 'scan'}, 'a'),
                 'middle.json': ({'records': [middle]}, 'b')}
        regions, pins, chain = follow_genkai_receipts(latest, {'image_sha256': 'scan'}, {}, files.__getitem__, key)
        self.assertEqual(regions, first['source_regions'])
        self.assertEqual(pins['image_sha256'], 'scan')
        self.assertEqual([r['receipt'] for r in chain], ['middle.json', 'first.json'])
        with self.assertRaisesRegex(ValueError, 'different scan images'):
            follow_genkai_receipts(latest, {'image_sha256': 'other'}, {}, files.__getitem__, key)

    def test_genkai_legacy_source_must_contain_the_full_literal_span(self):
        legacy = [dict(source_id='992954', page=91, span_start=10, span_end=20, quote='あれ(代)彼ニ同ジ。')]
        span = dict(source_id='992954', page=91, char_start=15, char_end=20, raw_text='彼ニ同ジ。')
        self.assertTrue(contains_legacy_source(span, legacy))
        self.assertFalse(contains_legacy_source(dict(span, page=92), legacy))
        self.assertFalse(contains_legacy_source(dict(span, char_start=16), legacy))

    def test_setsuyo_does_not_pick_arbitrary_revision_on_a_timestamp_tie(self):
        marker = {'page': 3, 'page_id': '3439535_3', 'marker_bbox': [1, 2, 3, 4]}
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, word in [('alpha', '石'), ('beta', '右')]:
                path = folder / f'setsuyo-ikutoku-{name}.json'
                path.write_text(json.dumps({'page': 3, 'reviewed_at': '2026-12-26T13:00:00+09:00',
                                            'records': [{'source': marker, 'headword_draft': word}]}))
            with self.assertRaisesRegex(ValueError, 'Ambiguous newest Setsuyo review'):
                list(newest_setsuyo(folder, {'3439535_3_marker_1_2_3_4': marker}))
            with self.assertRaisesRegex(ValueError, 'Ambiguous newest Setsuyo review'):
                list(newest_setsuyo(folder, {'3439535_3_marker_1_2_3_4': marker}, selected=set()))

    def test_setsuyo_selected_receipt_keeps_the_full_inventory_and_source_digest(self):
        left = {'page': 3, 'page_id': '3439535_3', 'marker_bbox': [1, 2, 3, 4]}
        right = dict(left, marker_bbox=[7, 8, 9, 10])
        key = '3439535_3_marker_1_2_3_4'
        held = {key: left, '3439535_3_marker_7_8_9_10': right}
        receipt = {'page': 3, 'reviewed_at': '2026-12-26T13:00:00+09:00',
                   'records': [{'source': left, 'headword_draft': '石'},
                               {'source': right, 'headword_draft': '右'}]}
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder / 'setsuyo-ikutoku-page03.json'
            path.write_bytes(canonical(receipt))
            complete = list(newest_setsuyo(folder, held))
            selected, = newest_setsuyo(folder, held, selected={key})
            self.assertEqual(selected, complete[0])
            self.assertEqual(selected[1][3], digest(path.read_bytes()))
            path.write_bytes(canonical(dict(receipt, records=receipt['records'][:1])))
            with self.assertRaisesRegex(ValueError, 'missing 1 markers'):
                list(newest_setsuyo(folder, held, selected={key}))

    def test_setsuyo_separates_reviewed_annotation_from_heading(self):
        field = {'quote': '青陽春'}
        self.assertEqual(setsuyo_reviewed_ocr_span('青陽', [field], '青陽二字と春の注。'),
                         (field, 'reviewed_headword_prefix'))
        self.assertIsNone(setsuyo_reviewed_ocr_span('青陽', [field], '青陽様、下に春の注。'))
        self.assertIsNone(setsuyo_reviewed_ocr_span('青陽', [field, field], '青陽二字と春の注。'))

    def test_setsuyo_image_correction_preserves_wrong_ocr_only_as_evidence(self):
        page = {'page': 3, 'source_id': '3439535', 'id': '3439535_3', 'raw_text': '米犀',
                'source_url': 'source', 'iiif_canvas_id': 'canvas', 'line_regions': [[0, 2, 1, 2, 3, 4]]}
        field = {'page_id': '3439535_3', 'page': 3, 'start': 0, 'end': 2, 'quote': '米犀',
                 'field': 'candidate', 'bbox': [1, 2, 2, 2], 'source_url': 'source', 'canvas_id': 'canvas'}
        note = '木犀二字、モクセイ相当。OCR米犀を修正。'
        self.assertEqual(setsuyo_reviewed_ocr_span('木犀', [field], note), (field, 'reviewed_image_correction'))
        self.assertIsNone(setsuyo_reviewed_ocr_span('木犀', [field], '木犀に見える。OCR米犀を修正。'))
        proof = setsuyo_bound_citation(page, field, '木犀', 'reviewed_image_correction', {'xyxy': [0, 0, 6, 6]})
        self.assertEqual(proof['raw_text'], '木犀')
        self.assertEqual(proof['ocr_ranges'], [{'box': 0, 'char_start': 0, 'char_end': 2, 'raw_text': '米犀'}])

    def test_setsuyo_image_only_quote_ends_at_next_mark(self):
        self.assertTrue(setsuyo_marked_image_heading('三日月', '朱点直下に三日月。'))
        self.assertFalse(setsuyo_marked_image_heading('三日月', '朱点直下に三日月様の字。'))
        marker = [10, 20, 16, 12]
        self.assertIsNone(setsuyo_heading_bounds(marker, [0, 1, 90, 400], [marker, [12, 100, 20, 12]], 3))
        bounds = setsuyo_heading_bounds(marker, [0, 1, 90, 400], [marker, [12, 220, 20, 12]], 3)
        self.assertEqual(bounds, [0, 20, 90, 220])
        page = {'page': 3, 'source_id': '3439535', 'raw_text': '', 'source_url': 'source', 'iiif_canvas_id': 'canvas'}
        proof = setsuyo_bound_citation(page, None, '三日月', 'reviewed_red_mark_image', None, bounds)
        self.assertEqual(proof['raw_text'], '三日月')
        self.assertEqual(proof['ocr_ranges'], [])
        self.assertEqual(proof['image_region'], [0, 20, 90, 200])

    def test_setsuyo_counted_heading_uses_original_characters_from_review(self):
        self.assertEqual(setsuyo_image_statement('照覧', '照覽二字、セウラン傍訓。'),
                         ('照覽', 'counted_headword'))
        self.assertIsNone(setsuyo_image_statement('照覧', '照覽三字、セウラン傍訓。'))
        self.assertIsNone(setsuyo_image_statement('照覧', '照覽二字と見える、セウラン傍訓。'))
        self.assertIsNone(setsuyo_image_statement('照覧', '照覽二字、末字の字形を再確認。'))
        self.assertIsNone(setsuyo_image_statement('照覧', '昭覽二字、セウラン傍訓。'))
        self.assertIsNone(setsuyo_image_statement('割截', '割截の二字、OCR部都の訂正候補。'))
        self.assertIsNone(setsuyo_image_statement('乘替馬', '朱点下乘替馬、馬の見出し内外は校訂時再確認。'))

    def test_setsuyo_literal_heading_can_be_disambiguated_by_the_review_note(self):
        self.assertEqual(setsuyo_image_statement('蠅虎', '蠅・虎の二字、末尾に傍訓が続く。訓全文は保留。'),
                         ('蠅虎', 'separately_noted_glyphs'))
        self.assertEqual(setsuyo_image_statement('清明', '清明、三月節は注。'),
                         ('清明', 'headword_separated_from_annotation'))
        self.assertEqual(setsuyo_image_statement('跪', '足偏に危の跪、右ヒザマヅク相当の注。'),
                         ('跪', 'explicit_glyph_with_component_description'))
        self.assertIsNone(setsuyo_image_statement('闊', '門構えに活の闊に見える、右同。OCR開を修正。'))
        self.assertIsNone(setsuyo_image_statement('彼此', '彼・此、どちらの字か未確定。'))
        self.assertIsNone(setsuyo_image_statement('泗濱石', '朱点直下に泗・濱・石と読める三字。下の記載との区切り未確定。'))
        self.assertIsNone(setsuyo_image_statement('踞', '朱点直下に足偏・居に似る構造の踞。OCR臨不一致。'))

    def test_setsuyo_non_headwords_require_an_explicit_conclusion(self):
        self.assertIsNotNone(SETSUYO_NON_HEADWORD.search('又作の傍注、独立見出しとしない。'))
        self.assertIsNone(SETSUYO_NON_HEADWORD.search('親王被の傍注、独立項でない可能性。'))
        self.assertIsNone(SETSUYO_NON_HEADWORD.search('読みと独立項か否かは保留。'))
        self.assertTrue(setsuyo_non_headword_note('愚謂、小瑕…と続く説明中の小朱点。', None))
        self.assertTrue(setsuyo_non_headword_note('不可意は前項説明内、次の列へ続く。', None))
        self.assertTrue(setsuyo_non_headword_note('縦赤線の別検出。重複語を作らず、候補IDは保持。', None))
        self.assertFalse(setsuyo_non_headword_note('傍注の小朱点。前項に属する可能性。', None))
        self.assertFalse(setsuyo_non_headword_note('愚謂、小瑕…と続く説明中の小朱点。', '小瑕'))

    def test_source_crop_excludes_padding_from_its_citation(self):
        self.assertEqual(visible_crop_bounds([3072, 2298, 3342, 2828], 4421, 2701), [3072, 2298, 3342, 2701])
        self.assertEqual(visible_crop_bounds([-20, -3, 12, 15], 4421, 2701), [0, 0, 12, 15])
        self.assertIsNone(visible_crop_bounds([100, 2800, 200, 2900], 4421, 2701))

    def test_genkai_relocated_definition_cites_the_physical_scan(self):
        raw = '陣痛產ナドニ、ムシノカブル〓。'
        page = dict(source_id='992954', page=396, source_url='source', iiif_canvas_id='canvas', raw_text=raw,
                    line_regions=[[0, 2, 8, 3, 14, 11], [2, len(raw), 8, 12, 14, 31]])
        rows = [dict(page=396, box=0, xyxy=[8, 3, 14, 11], ocr_quote='陣痛'),
                dict(page=396, box=1, xyxy=[8, 12, 14, 31], ocr_quote=raw[2:])]
        pin = dict(index_page=392, page=396, receipt_sha256='receipt', image_sha256='scan', heading_box=0,
                   body_box=1, quote='產ナドニ、ムシノカブルヿ。', note='原画像を確認。')
        index = dict(page=392, heading='陣痛')
        proof = genkai_relocated_definition(pin, page, rows, index, 'scan', 'receipt')
        self.assertEqual(proof['relocated_definition'], {'index_page': 392, 'page': 396})
        span = proof['senses'][0]['source_segments'][0]
        self.assertEqual(span['raw_text'], '產ナドニ、ムシノカブルヿ。')
        self.assertEqual(span['ocr_ranges'][0]['raw_text'], raw[2:])
        self.assertIsNone(genkai_relocated_definition(pin, page, rows, index, 'other', 'receipt'))
