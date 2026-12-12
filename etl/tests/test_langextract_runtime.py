"""Real LX parsing/alignment and HTTP adapters; model answers are explicit fixtures.

These tests prove protocol behavior, not scholarly extraction accuracy.
"""
import copy
import json
import tempfile
import threading
import unittest
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from langextract.core.types import ScoredOutput
from kokusho_etl.storage import canonical, digest
from kokusho_etl.langextract.config import Settings, from_environment
from kokusho_etl.langextract.corpus import load_profile, windows, source_spans
from kokusho_etl.langextract.models import RecordedModel, RateGate, ModelCallError
from kokusho_etl.langextract.runtime import (plan_run, execute, read_run, run_lock,
    statistics, validate_run, visualize)


PROFILE = Path('config/extraction/jirin.json')


def fixture():
    profile = json.loads(PROFILE.read_bytes())
    example = profile['examples'][1]
    text = '柱\n' + example['text'] + '\n次の項目'
    page = {'id': '863016_50_excerpt', 'source_id': '863016', 'volume': '1907',
            'page': 50, 'raw_text': text, 'input_sha256': digest(text.encode()),
            'source_url': example['source_url'], 'iiif_canvas_id': 'https://dl.ndl.go.jp/api/iiif/863016/canvas/50',
            'image_region': None}
    extraction = example['extractions'][0]
    answer = {'extractions': [{'entry': extraction['extraction_text'],
                              'entry_attributes': extraction['attributes']}]}
    return profile, page, answer


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
        self.settings = Settings('openai', 'test-model', api_key='secret-never-record', requests_per_minute=60000,
                                 retries=0, input_usd_per_million=1, output_usd_per_million=2)
        self.profile, self.page, self.answer = fixture(); self.calls = []

    def tearDown(self): self.tmp.cleanup()

    def test_dialogue_uses_only_the_explicit_reply_and_resumes_without_network(self):
        from types import SimpleNamespace
        args=SimpleNamespace(provider='dialogue',model='test-dialogue',base_url=None,
                             requests_per_minute=60000,retries=0,timeout=2)
        settings=from_environment(args,{'LX_BASE_URL':'http://unused.invalid','LX_API_KEY':'unused'})
        self.assertIsNone(settings.base_url)
        self.assertIsNone(settings.api_key)
        run=plan_run(self.profile,[self.page],settings)
        def respond(_):
            prompt,=self.root.rglob('*.prompt.json')
            request=json.loads(prompt.read_bytes())
            self.assertIn(self.page['raw_text'],request['prompt'])
            self.assertNotIn('unused',request['prompt'])
            reply=dict(id=request['id'],model=request['model'],output=self.answer)
            prompt.with_name(reply['id']+'.reply.json').write_bytes(canonical(reply))
        with patch('kokusho_etl.langextract.models.make_provider',side_effect=AssertionError), \
                patch('kokusho_etl.langextract.models.time.sleep',side_effect=respond):
            result=execute(run,settings,root=self.root)
            self.assertEqual(result['entries'],1)
            self.assertEqual(execute(run,settings,root=self.root,resume=True),result)
        usage=statistics(run['id'],self.root)
        self.assertEqual(usage['usage_unavailable_requests'],1)
        self.assertIsNone(usage['estimated_usd'])

    def test_dialogue_no_fallback_on_timeout_or_wrong_request(self):
        settings=Settings('dialogue','test-dialogue',retries=0,timeout=0.01)
        run=plan_run(self.profile,[self.page],settings)
        with self.assertRaises(ModelCallError):
            execute(run,settings,root=self.root)
        prompt,=self.root.rglob('*.prompt.json')
        reply=json.loads(prompt.read_bytes())
        prompt.with_name(reply['id']+'.reply.json').write_bytes(canonical(
            dict(id='wrong',model=reply['model'],output=self.answer)))
        with self.assertRaises(ModelCallError):
            execute(run,settings,root=self.root,resume=True)
        self.assertFalse(list(self.root.rglob('raw.jsonl')))
        self.assertFalse(list(self.root.rglob('complete.json')))

    def provider(self, settings, report):
        owner = self
        class Provider:
            def infer(self, prompts, **kwargs):
                for prompt in prompts:
                    owner.calls.append(prompt)
                    report({'input_tokens': 42, 'output_tokens': 19, 'model_version': 'test-snapshot'})
                    yield [ScoredOutput(score=1, output=json.dumps(owner.answer, ensure_ascii=False))]
        return Provider()

    def test_exact_lx_output_offsets_usage_and_visualization(self):
        run = plan_run(self.profile, [self.page], self.settings)
        result = execute(run, self.settings, root=self.root, provider_factory=self.provider)
        self.assertEqual(result['entries'], 1); self.assertEqual(result['errors'], 0)
        self.assertEqual(result['uncovered_spans'], 2)
        record = json.loads((self.root / run['id'] / 'validation' / (result['report_id'] + '.json')).read_bytes())
        entry = record['entries'][0]
        self.assertEqual(entry['source_segments'][0]['char_start'], 2)
        self.assertEqual(entry['fields']['reading'][0]['text'], 'いで-まし')
        self.assertEqual(entry['source_segments'][0]['source_url'], self.page['source_url'])
        self.assertEqual(statistics(run['id'], self.root)['input_tokens_measured'], 42)
        self.assertAlmostEqual(statistics(run['id'], self.root)['estimated_usd'], 0.000080)
        self.assertGreater(statistics(run['id'], self.root)['source_characters_per_second'], 0)
        report = visualize(run['id'], self.root)
        self.assertTrue(Path(report['report']).exists())
        self.assertIn('出座', (Path(report['report']).parent / '1.html').read_text())
        before = len(self.calls)
        execute(run, self.settings, resume=True, root=self.root, provider_factory=self.provider)
        self.assertEqual(len(self.calls), before)
        self.assertEqual(len(list((self.root / run['id'] / 'invocations').glob('*.start.json'))), 1)
        with self.assertRaisesRegex(ValueError, '--resume'):
            execute(run, self.settings, root=self.root, provider_factory=self.provider)
        self.assertNotIn(self.settings.api_key, ''.join(p.read_text() for p in self.root.rglob('*.json')))

    def test_interrupt_after_response_is_resumed_without_another_paid_call(self):
        from kokusho_etl.langextract import runtime
        run = plan_run(self.profile, [self.page], self.settings); save = runtime.save_immutable
        def interrupt(path, data):
            if path.name == 'raw.jsonl': raise KeyboardInterrupt()
            return save(path, data)
        with patch.object(runtime, 'save_immutable', side_effect=interrupt), self.assertRaises(KeyboardInterrupt):
            execute(run, self.settings, root=self.root, provider_factory=self.provider)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(validate_run(run['id'], self.root)['missing_chunks'], 1)
        result = execute(run, self.settings, resume=True, root=self.root, provider_factory=self.provider)
        self.assertEqual(result['entries'], 1); self.assertEqual(len(self.calls), 1)
        # Interrupted work cannot prove that every billable response was saved.
        stats = statistics(run['id'], self.root)
        self.assertTrue(stats['possible_unrecorded_requests'])
        self.assertIsNone(stats['estimated_usd'])

    def test_input_prompt_and_model_changes_get_new_identity_but_rotated_key_does_not(self):
        run = plan_run(self.profile, [self.page], self.settings)
        rotated = replace(self.settings, api_key='rotated-key')
        self.assertEqual(plan_run(self.profile, [self.page], rotated)['id'], run['id'])
        self.assertNotEqual(plan_run(self.profile, [self.page], replace(self.settings, model='other'))['id'], run['id'])
        changed = copy.deepcopy(self.profile); changed['prompt'] += '違い'
        self.assertNotEqual(plan_run(changed, [self.page], self.settings)['id'], run['id'])
        page = {**self.page, 'raw_text': 'changed'}
        with self.assertRaisesRegex(ValueError, 'hash mismatch'): plan_run(self.profile, [page], self.settings)
        with run_lock(self.root / run['id']):
            with self.assertRaisesRegex(ValueError, 'already active'):
                with run_lock(self.root / run['id']): pass

    def test_fabricated_attribute_is_quarantined_and_raw_output_survives(self):
        self.answer['extractions'][0]['entry_attributes']['definition'] = ['現代語の捏造']
        run = plan_run(self.profile, [self.page], self.settings)
        result = execute(run, self.settings, root=self.root, provider_factory=self.provider)
        self.assertEqual(result['entries'], 0); self.assertEqual(result['errors'], 1)
        self.assertIn('現代語の捏造', next((self.root / run['id'] / 'chunks').glob('*/raw.jsonl')).read_text())

    def test_multiple_passes_preserve_conflicting_results_instead_of_first_wins(self):
        answers = [copy.deepcopy(self.answer), copy.deepcopy(self.answer)]
        second = answers[1]['extractions'][0]
        second['entry'] = second['entry'].removesuffix('天皇のみゆき。')
        del second['entry_attributes']['definition']
        owner = self
        def provider(settings, report):
            class Provider:
                def infer(self, prompts, **kwargs):
                    for prompt in prompts:
                        answer = answers[len(owner.calls)]; owner.calls.append(prompt)
                        yield [ScoredOutput(score=1, output=json.dumps(answer, ensure_ascii=False))]
            return Provider()
        settings = replace(self.settings, passes=2)
        run = plan_run(self.profile, [self.page], settings)
        result = execute(run, settings, root=self.root, provider_factory=provider)
        self.assertEqual(result['entries'], 0); self.assertEqual(result['errors'], 2)
        raw = next((self.root / run['id'] / 'chunks').glob('*/raw.jsonl'))
        self.assertEqual(len(raw.read_text().splitlines()), 2)
        self.assertEqual(statistics(run['id'], self.root)['usage_unavailable_requests'], 2)
        self.assertIsNone(statistics(run['id'], self.root)['estimated_usd'])

    def test_workers_process_distinct_windows_concurrently(self):
        barrier = threading.Barrier(2); owner = self
        def provider(settings, report):
            class Provider:
                def infer(self, prompts, **kwargs):
                    for prompt in prompts:
                        barrier.wait(timeout=5)
                        owner.calls.append(prompt)
                        yield [ScoredOutput(score=1, output=json.dumps(owner.answer, ensure_ascii=False))]
            return Provider()
        other = {**self.page, 'id': '863016_52_excerpt', 'page': 52}
        run = plan_run(self.profile, [self.page, other], self.settings)
        result = execute(run, self.settings, root=self.root, provider_factory=provider)
        self.assertEqual(result['entries'], 2); self.assertEqual(len(self.calls), 2)

    def test_rate_gate_spaces_all_attempts(self):
        now = [0.0]; waits = []
        def sleep(seconds): waits.append(seconds); now[0] += seconds
        gate = RateGate(120, clock=lambda: now[0], sleep=sleep)
        for _ in range(3): gate.wait()
        self.assertEqual(waits, [0.5, 0.5])

    def test_page_seam_offsets_and_nonadjacent_pages(self):
        left = {**self.page, 'raw_text': '人𠮷カ\u3099'}
        right = {**self.page, 'id': '863016_51', 'page': 51, 'raw_text': '續き'}
        result = windows([left, right], 256, 32)
        self.assertEqual(result[0]['text'], '人𠮷カ\u3099\n續き')
        spans = source_spans(1, 7, result[0], {p['id']: p for p in [left, right]})
        self.assertEqual([(s['char_start'], s['char_end'], s['raw_text']) for s in spans], [(1, 4, '𠮷カ\u3099'), (0, 2, '續き')])
        right['page'] = 52
        self.assertEqual(len(windows([left, right], 256, 32)), 2)

    def test_structured_ruiju_cannot_be_sent_to_a_model(self):
        with self.assertRaisesRegex(ValueError, 'KRM'): load_profile('ruiju')
        with self.assertRaisesRegex(ValueError, 'credentials'):
            Settings('openai', 'model', base_url='https://key:secret@example.org')
        self.assertNotIn('secret-never-record', repr(self.settings))


class ProviderHttpTests(unittest.TestCase):
    def test_gemini_and_ollama_use_configured_endpoints_and_capture_usage(self):
        _, _, answer = fixture(); received = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_POST(self):
                received.append((self.path, json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
                content = json.dumps(answer, ensure_ascii=False)
                if 'generateContent' in self.path:
                    body = {'candidates': [{'content': {'role': 'model', 'parts': [{'text': content}]}, 'finishReason': 'STOP'}],
                            'usageMetadata': {'promptTokenCount': 42, 'candidatesTokenCount': 19, 'totalTokenCount': 61}, 'modelVersion': 'gemini-fixture'}
                else:
                    body = {'model': 'ollama-fixture', 'response': content, 'done': True, 'prompt_eval_count': 42, 'eval_count': 19}
                self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers()
                self.wfile.write(json.dumps(body).encode())
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        try:
            for provider in ['gemini', 'ollama']:
                with self.subTest(provider=provider), tempfile.TemporaryDirectory() as directory:
                    settings = Settings(provider, 'custom-model', api_key='fixture-key',
                                        base_url=f'http://127.0.0.1:{server.server_port}')
                    model = RecordedModel(settings, Path(directory), RateGate(60000))
                    try: result = list(model.infer(['日本語原文']))
                    finally: model.close()
                    self.assertIn('出座', result[0][0].output)
                    record = json.loads(next(Path(directory).glob('*.json')).read_bytes())
                    self.assertEqual(record['usage']['input_tokens'], 42)
                    self.assertEqual(record['usage']['model_version'], provider + '-fixture')
            self.assertEqual(len(received), 2)
        finally: server.shutdown(); server.server_close(); thread.join()

    def test_real_openai_adapter_records_429_and_usage_and_replays(self):
        _, _, answer = fixture(); received = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_POST(self):
                received.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                body = {'error': {'message': 'retry', 'type': 'rate_limit'}} if len(received) == 1 else {
                    'id': 'fixture', 'object': 'chat.completion', 'created': 0, 'model': 'fixture-snapshot',
                    'choices': [{'index': 0, 'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': json.dumps(answer, ensure_ascii=False)}}],
                    'usage': {'prompt_tokens': 42, 'completion_tokens': 19, 'total_tokens': 61}}
                self.send_response(429 if len(received) == 1 else 200)
                self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(json.dumps(body).encode())
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        try:
            settings = Settings('openai-compatible', 'custom-model', base_url=f'http://127.0.0.1:{server.server_port}/v1',
                api_key='fixture-key', requests_per_minute=60000, retries=1)
            with tempfile.TemporaryDirectory() as directory:
                for _ in range(2):
                    model = RecordedModel(settings, Path(directory), RateGate(60000))
                    try: result = list(model.infer(['日本語原文']))
                    finally: model.close()
                    self.assertIn('出座', result[0][0].output)
                self.assertEqual(len(received), 2)
                records = [json.loads(p.read_bytes()) for p in Path(directory).glob('*.json')]
                self.assertEqual([r['status_code'] for r in records if 'status_code' in r], [429])
                success = next(r for r in records if 'outputs' in r)
                self.assertEqual(success['usage']['input_tokens'], 42)
                self.assertEqual(success['usage']['model_version'], 'fixture-snapshot')
        finally: server.shutdown(); server.server_close(); thread.join()


if __name__ == '__main__': unittest.main()
