"""Synthetic arithmetic/protocol fixtures, never evidence of dictionary accuracy."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kokusho_etl.langextract.config import Settings
from kokusho_etl.langextract.evaluation import (check_dataset, gold_template, score_entries,
                                               evaluate_run, independent_pages)
from kokusho_etl.langextract.runtime import plan_run, execute
from kokusho_etl.storage import canonical, digest, save_immutable
from langextract.core.types import ScoredOutput


def segment(start, end, page='s_2'):
    return {'page_id': page, 'char_start': start, 'char_end': end}


def field(text, start, end, page='s_2'):
    return {'text': text, 'source_segments': [segment(start, end, page)]}


def fixture():
    text = '柱\n甲(こう)第一。\n乙(おつ)第二。\n末'
    page = {'id': 's_2', 'source_id': 's', 'volume': 'test', 'page': 2,
            'raw_text': text, 'input_sha256': digest(text.encode()), 'source_url': 'https://example.org/2',
            'iiif_canvas_id': None, 'image_region': None}
    profile = {'dictionary': 'test', 'source_id': 's', 'version': 'test-v1', 'volume': 'test',
               'prompt': 'synthetic protocol fixture', 'examples': [{
                   'source_id': 's', 'page': 1, 'text': '丙(へい)第三。',
                   'extractions': [{'extraction_class': 'entry', 'extraction_text': '丙(へい)第三。',
                                    'attributes': {'headword': '丙', 'reading': ['へい'], 'definition': ['第三。']}}]}]}
    entries = [
        {'id': 'gold-a', 'source_segments': [segment(2, 10)], 'fields': {
            'headword': [field('甲', 2, 3)], 'reading': [field('こう', 4, 6)],
            'definition': [field('第一。', 7, 10)]}},
        {'id': 'gold-b', 'source_segments': [segment(11, 19)], 'fields': {
            'headword': [field('乙', 11, 12)], 'reading': [field('おつ', 13, 15)],
            'definition': [field('第二。', 16, 19)]}}]
    gold = {'schema_version': 1, 'dictionary': 'test', 'source_id': 's',
            'pages': [{'page_id': 's_2', 'input_sha256': page['input_sha256']}],
            'review': {'status': 'human_confirmed', 'reviewer': 'Synthetic test fixture, not a human review',
                'reviewed_at': '2026-12-12T01:00:00+09:00', 'method': 'hand-computed synthetic test only',
                'all_pages_exhaustively_annotated': True}, 'entries': entries}
    return profile, page, gold


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
        self.profile, self.page, self.gold = fixture()
        self.settings = Settings('openai', 'synthetic-model', api_key='fixture-secret', retries=0,
                                  requests_per_minute=60000)
        self.run = plan_run(self.profile, [self.page], self.settings)

    def tearDown(self): self.tmp.cleanup()

    def provider(self, settings, report):
        class Provider:
            def infer(self, prompts, **kwargs):
                for prompt in prompts:
                    yield [ScoredOutput(score=1, output=json.dumps({'extractions': [
                        {'entry': '甲(こう)第一。', 'entry_attributes': {
                            'headword': '甲', 'reading': ['こう'], 'definition': ['第一。']}},
                        # A syntactically valid but fabricated field must be audited before filtering.
                        {'entry': '乙(おつ)第二。', 'entry_attributes': {
                            'headword': '乙', 'reading': ['おつ'], 'definition': ['架空。']}}
                    ]}, ensure_ascii=False))]
        return Provider()

    def test_counts_missing_entries_wrong_senses_and_extra_occurrences(self):
        predicted = copy.deepcopy(self.gold['entries'][:1])
        predicted[0]['fields']['definition'] = []
        predicted.append({'id': 'extra', 'source_segments': [segment(20, 21)],
                          'fields': {'headword': [field('末', 20, 21)]}})
        before = copy.deepcopy((self.gold['entries'], predicted))
        result = score_entries(self.gold['entries'], predicted)
        self.assertEqual(result['headword'], {'true_positive': 1, 'false_positive': 1,
            'false_negative': 1, 'precision': .5, 'recall': .5, 'f1': .5})
        self.assertEqual(result['missing_entry_ids'], ['gold-b'])
        self.assertEqual(result['reading_exact']['among_matched'], 1)
        self.assertEqual(result['reading_exact']['over_all_gold'], .5)
        self.assertEqual(result['definition_exact']['over_all_gold'], 0)
        self.assertEqual(result['field_source_position']['true_positive'], 2)
        self.assertEqual(result['field_source_position']['false_negative'], 4)
        self.assertEqual((self.gold['entries'], predicted), before)
        empty = score_entries([], [])
        self.assertIsNone(empty['headword']['f1'])
        self.assertIsNone(empty['definition_exact']['over_all_gold'])

    def test_same_spelling_at_different_positions_is_not_one_word(self):
        gold = copy.deepcopy(self.gold['entries'])
        for e in gold: e['fields']['headword'][0]['text'] = '同字'
        result = score_entries(gold, gold[:1])
        self.assertEqual(result['headword']['recall'], .5)
        self.assertEqual(result['missing_entry_ids'], ['gold-b'])
        wrong_boundary = copy.deepcopy(gold[:1]); wrong_boundary[0]['source_segments'][0]['char_end'] -= 1
        result = score_entries(gold[:1], wrong_boundary)
        self.assertEqual(result['headword']['f1'], 1)
        self.assertEqual(result['boundary']['f1'], 0)

    def test_draft_leakage_hash_changed_and_outside_entry_are_rejected(self):
        check_dataset(self.gold, self.run['plan'], gold=True)
        cases = []
        x = copy.deepcopy(self.gold); x['review']['status'] = 'draft'; cases.append((x, 'human-confirmed'))
        x = copy.deepcopy(self.gold); x['pages'][0]['input_sha256'] = '0' * 64; cases.append((x, 'identity'))
        x = copy.deepcopy(self.gold); x['pages'] = []; cases.append((x, 'coverage'))
        x = copy.deepcopy(self.gold); x['entries'][0]['fields']['reading'] = [field('おつ',13,15)]
        cases.append((x, 'escapes'))
        x = copy.deepcopy(self.gold); x['entries'][0]['fields']['reading'][0]['text'] = 'コウ'
        cases.append((x, 'differs'))
        x = copy.deepcopy(self.gold); x['entries'][1]['source_segments'][0]['char_start'] = 9
        cases.append((x, 'Overlapping'))
        x = copy.deepcopy(self.gold); x['entries'][0]['fields']['definition'] *= 2
        cases.append((x, 'Duplicate field'))
        for data, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                check_dataset(data, self.run['plan'], gold=True)
        profile = copy.deepcopy(self.profile); profile['examples'][0]['page'] = 2
        with self.assertRaisesRegex(ValueError, 'few-shot'):
            independent_pages(profile, [self.page])

    def test_cross_page_source_positions_require_original_adjacent_pages(self):
        first = {**self.page, 'raw_text': '甲一', 'input_sha256': digest('甲一'.encode())}
        second = {**self.page, 'id': 's_3', 'page': 3, 'raw_text': '二乙', 'input_sha256': digest('二乙'.encode())}
        plan = {**self.run['plan'], 'pages': [first, second]}
        gold = {**self.gold, 'pages': [{'page_id':p['id'],'input_sha256':p['input_sha256']} for p in plan['pages']],
            'entries': [{'id':'cross', 'source_segments':[segment(0,2),segment(0,1,'s_3')],
                'fields': {'headword':[field('甲',0,1)], 'definition':[{
                    'text':'一\n二','source_segments':[segment(1,2),segment(0,1,'s_3')]}]}}]}
        check_dataset(gold,plan,gold=True)
        second['page'] = 4
        with self.assertRaisesRegex(ValueError,'Discontinuous'): check_dataset(gold,plan,gold=True)

    def test_template_excludes_predictions_and_does_not_overwrite_annotations(self):
        save_immutable(self.root / self.run['id'] / 'plan.json', canonical(self.run))
        target = self.root / 'gold.json'
        gold_template(target, identity=self.run['id'], root=self.root)
        data = json.loads(target.read_bytes())
        self.assertEqual(data['entries'], [])
        self.assertFalse(data['review']['all_pages_exhaustively_annotated'])
        self.assertEqual(data['review']['status'], 'draft')
        target.write_text('curator edits')
        with self.assertRaises(FileExistsError): gold_template(target, identity=self.run['id'], root=self.root)
        self.assertEqual(target.read_text(), 'curator edits')
        with self.assertRaisesRegex(ValueError, 'omit'):
            gold_template(self.root/'other.json', identity=self.run['id'], selected=[2], root=self.root)

    def test_complete_lx_pipeline_evaluates_before_filter_audit_and_baseline_without_paid_calls(self):
        execute(self.run, self.settings, root=self.root, provider_factory=self.provider)
        gold_path = self.root / 'reviewed-fixture.json'; gold_path.write_bytes(canonical(self.gold))
        baseline = {**self.gold, 'method': 'synthetic deterministic baseline v1', 'entries': self.gold['entries']}
        baseline_path = self.root / 'baseline.json'; baseline_path.write_bytes(canonical(baseline))
        with patch('kokusho_etl.langextract.models.make_provider', side_effect=AssertionError('evaluation must not call models')):
            result = evaluate_run(self.run['id'], gold_path, baseline_path=baseline_path, root=self.root)
        report = json.loads(Path(result['report']).read_bytes())
        self.assertEqual(report['metrics']['headword']['precision'], 1)
        self.assertEqual(report['metrics']['headword']['recall'], .5)
        self.assertEqual(report['metrics']['missing_entry_ids'], ['gold-b'])
        self.assertEqual(report['raw_grounding']['field_values'], 6)
        self.assertEqual(report['raw_grounding']['values_absent_from_entry_source'], 1)
        self.assertEqual(report['raw_grounding']['absent_rate'], 1/6)
        self.assertIsNone(report['usage']['estimated_usd'])
        self.assertEqual(report['baseline']['metrics']['headword']['f1'], 1)
        self.assertEqual(report['validation_errors'], 1)
        self.assertTrue(Path(result['html']).exists())
        self.assertTrue((self.root / self.run['id'] / 'visualization' / 'index.html').is_file())
        self.assertEqual(result, evaluate_run(self.run['id'], gold_path, baseline_path=baseline_path, root=self.root))
        (self.root / self.run['id'] / 'complete.json').unlink()
        with self.assertRaisesRegex(ValueError, 'Complete extraction'):
            evaluate_run(self.run['id'], gold_path, root=self.root)

    def test_installed_cli_writes_evaluation_and_rejects_a_draft_without_output(self):
        execute(self.run, self.settings, root=self.root, provider_factory=self.provider)
        workspace = self.root / 'cli-workspace'
        (workspace / 'data' / 'processed').mkdir(parents=True)
        (workspace / 'data' / 'processed' / 'langextract').symlink_to(self.root, target_is_directory=True)
        gold_path = workspace / 'gold.json'; gold_path.write_bytes(canonical(self.gold))
        env = {k:v for k,v in os.environ.items() if k != 'PYTHONPATH'}
        cmd = [sys.executable, '-m', 'kokusho_etl', 'lx', 'evaluate', '--run', self.run['id'], '--gold', 'gold.json']
        result = subprocess.run(cmd, cwd=workspace, env=env, text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output['metrics']['headword']['recall'], .5)
        self.assertTrue((workspace / output['html']).exists())
        before = sorted((self.root / self.run['id'] / 'evaluation').iterdir())
        draft = copy.deepcopy(self.gold); draft['review']['status'] = 'draft'; gold_path.write_bytes(canonical(draft))
        result = subprocess.run(cmd, cwd=workspace, env=env, text=True, capture_output=True, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('human-confirmed', result.stderr)
        self.assertEqual(before, sorted((self.root / self.run['id'] / 'evaluation').iterdir()))

    def test_coordinate_parser_predictions_reach_installed_evaluation_with_failures_retained(self):
        execute(self.run, self.settings, root=self.root, provider_factory=self.provider)
        workspace = self.root / 'baseline-workspace'; (workspace / 'data' / 'processed').mkdir(parents=True)
        (workspace / 'data' / 'processed' / 'langextract').symlink_to(self.root, target_is_directory=True)
        (workspace / 'gold.json').write_bytes(canonical(self.gold))
        baseline = {'schema_version': 2, 'prediction_format': 'ndl-coordinate-parser-v1',
            'dictionary': 'test', 'source_id': 's', 'method': 'synthetic coordinate fixture',
            'pages': self.gold['pages'], 'context_pages': [self.page],
            'parser_sha256': '0' * 64, 'adapter_sha256': '1' * 64, 'usage': {'scope': 'synthetic test only'},
            'unresolved': [{'page_id': 's_2', 'reason': 'fixture unresolved'}],
            'limitations': 'Synthetic test, not dictionary accuracy',
            'raw_predictions': [{'id': 'prediction', 'source_id': 's', 'page': 2,
                'headword': '甲', 'reading': 'コウ', 'original_text': '甲(こう)第一。',
                'senses': [{'definition_original': '第一。'}],
                'citations': [{'page_id': 's_2', 'page': 2, 'start': 2, 'end': 10, 'quote': '甲(こう)第一。'}]}]}
        path = workspace / 'baseline.json'; path.write_bytes(canonical(baseline))
        env = {k:v for k,v in os.environ.items() if k != 'PYTHONPATH'}
        cmd = [sys.executable, '-m', 'kokusho_etl', 'lx', 'evaluate', '--run', self.run['id'],
               '--gold', 'gold.json', '--baseline', 'baseline.json']
        result = subprocess.run(cmd, cwd=workspace, env=env, text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((workspace / json.loads(result.stdout)['report']).read_bytes())
        score = report['baseline']['metrics']
        self.assertEqual(score['headword']['recall'], .5)
        self.assertEqual(score['reading_exact']['over_all_gold'], 0)
        self.assertEqual(report['baseline']['grounding']['unlocated_fields'], 1)
        self.assertEqual(report['baseline']['unresolved'], baseline['unresolved'])
        self.assertTrue((workspace / json.loads(result.stdout)['html']).is_file())
        before = sorted((self.root / self.run['id'] / 'evaluation').iterdir())
        baseline['context_pages'][0]['raw_text'] += '改変'; path.write_bytes(canonical(baseline))
        result = subprocess.run(cmd, cwd=workspace, env=env, text=True, capture_output=True, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('hash differs', result.stderr)
        self.assertEqual(before, sorted((self.root / self.run['id'] / 'evaluation').iterdir()))


if __name__ == '__main__': unittest.main()
