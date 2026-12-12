"""Baseline predictions are not gold; normalized or ambiguous values still fail."""
import contextlib
import copy
import io
import unittest

from kokusho_etl.cli import parser
from kokusho_etl.langextract.evaluation import score_entries
from kokusho_etl.storage import digest


def fixture():
    text = '柱いさ-な(名)勇魚鯨。末'
    page = {'id': '992954_98', 'source_id': '992954', 'page': 98,
            'raw_text': text, 'input_sha256': digest(text.encode())}
    entry = {'id': '992954_98_100_200', 'source_id': '992954', 'page': 98,
             'headword': '勇魚', 'reading': 'いさな', 'part_of_speech': '名',
             'original_text': text[1:-1], 'senses': [{'definition_original': '鯨。'}],
             'citations': [{'page_id': page['id'], 'page': 98, 'start': 1, 'end': 8, 'quote': text[1:8]},
                           {'page_id': page['id'], 'page': 98, 'start': 8, 'end': 12, 'quote': text[8:12]}]}
    def value(text, start, end):
        return {'text': text, 'source_segments': [{'page_id': page['id'], 'char_start': start, 'char_end': end}]}
    gold = {'id': 'gold', 'source_segments': value('', 1, 12)['source_segments'], 'fields': {
        'headword': [value('勇魚', 8, 10)], 'reading': [value('いさ-な', 1, 5)],
        'part_of_speech': [value('名', 6, 7)], 'definition': [value('鯨。', 10, 12)]}}
    return page, entry, gold


class BaselineTests(unittest.TestCase):
    def test_operator_can_select_existing_parser_comparison_without_model_settings(self):
        with contextlib.redirect_stderr(io.StringIO()):
            args = parser().parse_args(['lx', 'baseline', '--dictionary', 'genkai',
                                        '--page', '98-99', '--output', 'baseline.json'])
        self.assertEqual(args.lx_action, 'baseline')
        self.assertEqual(args.page, [98, 99])

    def test_normalized_reading_is_kept_and_counted_as_failure_not_silently_repaired(self):
        from kokusho_etl.langextract.baseline import project_predictions
        page, entry, gold = fixture(); before = copy.deepcopy((page, entry))
        predicted, audit = project_predictions([entry], [page])
        self.assertEqual(predicted[0]['fields']['reading'], [{'text': 'いさな', 'source_segments': []}])
        self.assertEqual(audit['unlocated_fields'], 1)
        self.assertEqual(audit['issues'][0]['reason'], 'absent_from_source_evidence')
        score = score_entries([gold], predicted)
        self.assertEqual(score['headword']['f1'], 1)
        self.assertEqual(score['boundary']['f1'], 1)
        self.assertEqual(score['reading_exact']['over_all_gold'], 0)
        self.assertEqual(score['definition_exact']['over_all_gold'], 1)
        self.assertEqual(score['field_source_position']['false_positive'], 1)
        self.assertEqual(score['field_source_position']['false_negative'], 1)
        self.assertEqual((page, entry), before)

    def test_absent_or_ambiguous_heads_are_not_dropped_and_duplicates_count(self):
        from kokusho_etl.langextract.baseline import project_predictions
        page, entry, gold = fixture()
        wrong = copy.deepcopy(entry); wrong['id'] = 'wrong'; wrong['headword'] = '魚魚'
        predicted, audit = project_predictions([entry, wrong], [page])
        score = score_entries([gold], predicted)
        self.assertEqual(score['headword']['false_positive'], 1)
        self.assertEqual(score['headword']['precision'], .5)
        self.assertEqual(audit['unlocated_headwords'], 1)
        duplicate = copy.deepcopy(entry); duplicate['id'] = 'duplicate'
        predicted, _ = project_predictions([entry, duplicate], [page])
        score = score_entries([gold], predicted)
        self.assertEqual(score['headword']['false_positive'], 1)
        self.assertEqual(score['definition_exact']['over_all_gold'], 0)
        ambiguous = copy.deepcopy(entry); ambiguous['headword'] = 'な'
        page['raw_text'] = '柱いさ-な(名)勇魚な。末'
        ambiguous['citations'][1]['quote'] = page['raw_text'][8:12]
        predicted, audit = project_predictions([ambiguous], [page])
        self.assertEqual(predicted[0]['fields']['headword'][0]['source_segments'], [])
        self.assertIn('ambiguous_source_occurrence', {x['reason'] for x in audit['issues']})

    def test_source_gaps_are_not_filled_and_wrong_citations_fail(self):
        from kokusho_etl.langextract.baseline import project_predictions
        page, entry, _ = fixture()
        entry['citations'][1]['start'] = 9; entry['citations'][1]['quote'] = page['raw_text'][9:12]
        predicted, _ = project_predictions([entry], [page])
        self.assertEqual(len(predicted[0]['source_segments']), 2)
        self.assertEqual(predicted[0]['fields']['headword'][0]['source_segments'], [])
        entry['citations'][0]['quote'] = '改変'
        with self.assertRaisesRegex(ValueError, 'citation'):
            project_predictions([entry], [page])

    def test_cross_page_fields_keep_every_page_and_never_bridge_missing_text(self):
        from kokusho_etl.langextract.baseline import locate_value
        pages = {f's_{n}': {'id': f's_{n}', 'page': n, 'raw_text': text}
                 for n, text in enumerate(['甲一', '二', '三乙'], 1)}
        ranges = [{'page_id': pid, 'char_start': 0, 'char_end': len(p['raw_text'])} for pid, p in pages.items()]
        spans, reason = locate_value('一\n二\n三', ranges, pages)
        self.assertIsNone(reason)
        self.assertEqual(spans, [{'page_id': 's_1', 'char_start': 1, 'char_end': 2},
                                {'page_id': 's_2', 'char_start': 0, 'char_end': 1},
                                {'page_id': 's_3', 'char_start': 0, 'char_end': 1}])
        spans, reason = locate_value('一\n三', [ranges[0], ranges[2]], pages)
        self.assertEqual(spans, [])
        self.assertEqual(reason, 'absent_from_source_evidence')


if __name__ == '__main__': unittest.main()
