"""Metered LangExtract providers with one bounded, recorded retry policy."""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from langextract.core.base_model import BaseLanguageModel
from langextract.core.types import ScoredOutput
from ..storage import canonical, digest, save_immutable


class ModelCallError(RuntimeError):
    """Sanitized failure: vendor exception messages may contain secrets."""


def status_code(error):
    for _ in range(4):
        response_status = getattr(getattr(error, 'response', None), 'status_code', None)
        if type(response_status) is int: return response_status
        for name in ('status_code', 'code'):
            value = getattr(error, name, None)
            if type(value) is int: return value
        error = getattr(error, 'original', None) or getattr(error, '__cause__', None)
        if error is None: break
    return None


def retryable(error):
    code = status_code(error)
    if code is not None: return code == 429 or code in {408, 500, 502, 503, 504}
    for _ in range(4):
        if isinstance(error, (TimeoutError, ConnectionError)) or type(error).__name__ in {
                'APITimeoutError', 'APIConnectionError', 'ConnectTimeout', 'ReadTimeout', 'ConnectionError'}:
            return True
        error = getattr(error, 'original', None) or getattr(error, '__cause__', None)
        if error is None: break
    return False


class RateGate:
    def __init__(self, requests_per_minute, clock=time.monotonic, sleep=time.sleep):
        self.interval = 60 / requests_per_minute
        self.clock = clock; self.sleep = sleep
        self.lock = threading.Lock(); self.next_start = 0

    def wait(self):
        with self.lock:
            now = self.clock(); delay = max(0, self.next_start - now)
            self.next_start = max(now, self.next_start) + self.interval
        if delay: self.sleep(delay)


def entry_schema(fields, *, annotation_list=False, required_fields=()):
    """Restrict only JSON structure. No source words or reference labels."""
    from .grounding import FIELDS
    string = {'type':'string'}
    many = {'type':'array','items':string}
    properties = {'headword':string}
    if 'headword' not in fields or set(fields)-FIELDS:
        raise ValueError('Unknown extraction schema fields')
    for name in fields:
        if name!='headword':
            properties[name] = string if name=='annotations' and not annotation_list else many
    if set(required_fields)-set(fields):
        raise ValueError('Unknown required extraction fields')
    attrs = {'type':'object','properties':properties,'required':list(dict.fromkeys(['headword',*required_fields])),
             'additionalProperties':False}
    item = {'type':'object','properties':{'entry':string,'entry_attributes':attrs},
            'required':['entry','entry_attributes'],'additionalProperties':False}
    return {'type':'object','properties':{'extractions':{'type':'array','items':item}},
            'required':['extractions'],'additionalProperties':False}


class DialogueModel:
    """Exchange LX prompts with an interactive model through the current chunk.

    The responder supplies complete LX output. No access to the page, the
    reference transcription fields or a second inference backend is needed.
    """
    def __init__(self, settings, report, directory):
        self.settings = settings
        self.report = report
        self.directory = directory

    def infer(self, batch_prompts, *, identity, **kwargs):
        for prompt in batch_prompts:
            request = dict(id=identity, model=self.settings.model, prompt=prompt, kwargs=kwargs)
            save_immutable(self.directory / (identity+'.prompt.json'), canonical(request))
            reply = self.directory / (identity+'.reply.json')
            until = time.monotonic() + self.settings.timeout
            while not reply.exists():
                if time.monotonic() >= until:
                    raise TimeoutError('Missing interactive model response')
                time.sleep(0.25)
            response = json.loads(reply.read_bytes())
            if (response['id'] != identity or response['model'] != self.settings.model
                    or not isinstance(response['output'].get('extractions'), list)):
                raise ValueError('Invalid interactive model response')
            self.report(dict(model_version=self.settings.model, transport='dialogue',
                             response_sha256=digest(canonical(response))))
            yield [ScoredOutput(score=None, output=canonical(response['output']).decode())]


def make_provider(settings, report, *, fields=None, output_limit=None, annotation_list=False, required_fields=()):
    """Capture vendor-reported token/model data before LX discards it."""
    settings.require_credentials()
    if settings.provider == 'dialogue':
        raise ValueError('Dialogue requires a per-chunk directory')
    if settings.provider in {'openai', 'openai-compatible'}:
        from langextract.providers.openai import OpenAILanguageModel
        class MeteredOpenAI(OpenAILanguageModel):
            def _response_to_scored_output(self, response):
                usage = response.usage
                report({'input_tokens': getattr(usage, 'prompt_tokens', None),
                        'output_tokens': getattr(usage, 'completion_tokens', None),
                        'model_version': response.model})
                return super()._response_to_scored_output(response)
        model = MeteredOpenAI(model_id=settings.model, api_key=settings.api_key,
                              base_url=settings.base_url, max_workers=1)
        # All retry attempts are owned and counted by RecordedModel.
        model._client = model._client.with_options(max_retries=0, timeout=settings.timeout)
        return model
    if settings.provider == 'gemini':
        from langextract.providers.gemini import GeminiLanguageModel
        class MeteredGemini(GeminiLanguageModel):
            def _response_to_scored_output(self, response):
                usage = response.usage_metadata
                generated = getattr(usage, 'candidates_token_count', None)
                thoughts = getattr(usage, 'thoughts_token_count', None)
                report({'input_tokens': getattr(usage, 'prompt_token_count', None),
                        'output_tokens': None if generated is None else generated + (thoughts or 0),
                        'cached_input_tokens': getattr(usage, 'cached_content_token_count', None),
                        'model_version': getattr(response, 'model_version', None)})
                return super()._response_to_scored_output(response)
        options = {'timeout': int(settings.timeout * 1000), 'retry_options': {'attempts': 1}}
        if settings.base_url: options['base_url'] = settings.base_url
        return MeteredGemini(model_id=settings.model, api_key=settings.api_key,
                             http_options=options, max_workers=1, max_retries=0)
    from langextract.providers.ollama import OllamaLanguageModel
    class MeteredOllama(OllamaLanguageModel):
        def _post_ollama_json(self, api_url, payload, request_timeout, num_threads, model):
            # Retain the HTTP status; LX otherwise replaces it with plain text.
            if fields:
                payload = {**payload,'format':entry_schema(fields,annotation_list=annotation_list,required_fields=required_fields)}
            if output_limit is not None:
                payload = {**payload,'options':{**payload.get('options',{}),'num_predict':output_limit}}
            http = self._requests.post(api_url, headers=self._request_headers(),
                                       json=payload,timeout=request_timeout)
            http.raise_for_status()
            response = http.json()
            report({'input_tokens': response.get('prompt_eval_count'),
                    'output_tokens': response.get('eval_count'), 'model_version': response.get('model')})
            return response
    return MeteredOllama(model_id=settings.model, base_url=settings.base_url or 'http://localhost:11434',
                        timeout=settings.timeout, num_ctx=8192, temperature=0)


class RecordedModel(BaseLanguageModel):
    """Cache each prompt occurrence before parsing; resume never repeats saved calls."""
    def __init__(self, settings, directory, gate, provider_factory=make_provider):
        super().__init__()
        self.settings = settings; self.directory = Path(directory); self.gate = gate
        self.counter = 0; self.local = threading.local()
        if settings.provider == 'dialogue':
            self.provider = DialogueModel(settings, self.capture_usage, self.directory.parent / 'dialogue')
        else:
            self.provider = provider_factory(settings, self.capture_usage)

    def capture_usage(self, usage):
        self.local.usage = usage

    @property
    def requires_fence_output(self): return False

    def _request(self, item):
        ordinal, prompt, kwargs = item
        request_id = digest(canonical({'ordinal': ordinal, 'prompt': prompt, 'kwargs': kwargs}))
        path = self.directory / (request_id + '.json')
        if path.exists():
            saved = json.loads(path.read_bytes())
            if saved['request_id'] != request_id: raise ValueError('Model checkpoint identity mismatch')
            return [ScoredOutput(score=v['score'], output=v['output']) for v in saved['outputs']]
        prior_attempts = len(list(self.directory.glob(request_id + '.attempt-*.json')))
        for attempt in range(prior_attempts, prior_attempts + self.settings.retries + 1):
            self.gate.wait(); started = time.monotonic(); self.local.usage = None
            try:
                options = dict(kwargs, identity=request_id) if self.settings.provider == 'dialogue' else kwargs
                responses = list(self.provider.infer([prompt], **options))
                if len(responses) != 1 or not responses[0]: raise ModelCallError('Empty model response')
                outputs = [{'score': value.score, 'output': value.output} for value in responses[0]]
                record = {'request_id': request_id, 'ordinal': ordinal, 'prompt_sha256': digest(prompt.encode()),
                          'outputs': outputs, 'usage': self.local.usage,
                          'elapsed_seconds': time.monotonic() - started, 'attempt': attempt}
                save_immutable(path, canonical(record))
                return responses[0]
            except (KeyboardInterrupt, SystemExit): raise
            except Exception as error:
                failed = {'request_id': request_id, 'attempt': attempt, 'status_code': status_code(error),
                          'error_class': type(error).__name__, 'usage': self.local.usage,
                          'elapsed_seconds': time.monotonic() - started}
                save_immutable(self.directory / f'{request_id}.attempt-{attempt}.json', canonical(failed))
                if not retryable(error) or attempt == prior_attempts + self.settings.retries:
                    raise ModelCallError('Model request failed; inspect recorded status and resume after resolving it') from None
                time.sleep(min(30, 2 ** (attempt - prior_attempts)))

    def infer(self, batch_prompts, **kwargs):
        jobs = [(self.counter + i, prompt, kwargs) for i, prompt in enumerate(batch_prompts)]
        self.counter += len(jobs)
        # Window workers own concurrency; avoid multiplying nested provider pools.
        with ThreadPoolExecutor(max_workers=1) as pool:
            yield from pool.map(self._request, jobs)

    def close(self):
        client = getattr(self.provider, '_client', None)
        if client is not None and hasattr(client, 'close'): client.close()
