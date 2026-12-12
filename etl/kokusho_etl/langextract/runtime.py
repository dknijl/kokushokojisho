"""Content-addressed, single-writer extraction and independently replayable validation."""
import fcntl
import importlib.metadata
import json
import time
import uuid
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from ..storage import canonical, digest, save_immutable
from .corpus import load_profile, source_pages, windows, source_spans
from .early import DATASETS, check_layout
from .grounding import validate_extraction, reconcile

ROOT = Path('data/processed/langextract')


@contextmanager
def run_lock(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / '.lock').open('a') as handle:
        try: fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: raise ValueError('This extraction run is already active') from None
        try: yield
        finally: fcntl.flock(handle, fcntl.LOCK_UN)


def plan_run(profile, pages, settings):
    if not pages: raise ValueError('No input pages selected')
    if len({p['id'] for p in pages}) != len(pages): raise ValueError('Duplicate input pages')
    for page in pages:
        if digest(page['raw_text'].encode()) != page['input_sha256']:
            raise ValueError('Input page hash mismatch')
    code = {p.name: digest(p.read_bytes()) for p in Path(__file__).parent.glob('*.py')}
    plan = {'profile': profile, 'pages': pages, 'settings': settings.public(),
            'langextract_version': importlib.metadata.version('langextract'), 'code': code,
            'windows': windows(pages, settings.max_char_buffer, settings.overlap)}
    return {'id': digest(canonical(plan)), 'plan': plan}


def extract_window(window, profile, settings, directory, gate, provider_factory=None):
    import langextract as lx
    from langextract.core import data
    from langextract.core.tokenizer import UnicodeTokenizer
    from langextract import data_lib
    from .models import RecordedModel, make_provider
    examples = [data.ExampleData(text=e['text'], extractions=[data.Extraction(
        extraction_class=x['extraction_class'], extraction_text=x['extraction_text'], attributes=x['attributes'])
        for x in e['extractions']]) for e in profile['examples']]
    from functools import partial
    # Long repeated JSON fragments otherwise consume the entire model context.
    # A truncated result remains a hard parse error, with its original response.
    short_print = (profile.get('input_kind') in ('ordered_ocr','image_transcription')
                   and profile.get('dictionary') in ('genkai','jirin') and len(window['text'])<=400)
    annotation_list=any(isinstance(x['attributes'].get('annotations'),list)
                        for sample in profile['examples'] for x in sample['extractions'])
    factory = provider_factory or partial(make_provider,fields=profile.get('schema_fields'),
                                          required_fields=profile.get('required_fields',()),
                                          annotation_list=annotation_list,
                                          output_limit=2048 if short_print else None)
    model = RecordedModel(settings, directory / 'requests', gate, factory)
    try:
        documents = []
        # LX's built-in multipass merge prefers the first overlap. Keep every
        # independent pass so contradictory boundaries reach our quarantine.
        for _ in range(settings.passes):
            document = lx.extract(window['text'], prompt_description=profile['prompt'], examples=examples,
                model=model, use_schema_constraints=False, fence_output=False, max_workers=1,
                max_char_buffer=settings.max_char_buffer, extraction_passes=1,
                resolver_params={'enable_fuzzy_alignment': False, 'suppress_parse_errors': False,
                                 'accept_match_lesser': False},
                tokenizer=UnicodeTokenizer(), show_progress=False, fetch_urls=False)
            document.document_id = window['id']
            documents.append(data_lib.annotated_document_to_dict(document))
        save_immutable(directory / 'raw.jsonl', b''.join(canonical(doc) + b'\n' for doc in documents))
    finally: model.close()


def execute(run, settings, resume=False, root=ROOT, provider_factory=None):
    from .models import RateGate
    identity = run['id']; directory = root / identity
    if digest(canonical(run['plan'])) != identity or settings.public() != run['plan']['settings']:
        raise ValueError('Run identity or settings conflict')
    plan = run['plan']
    profile = plan['profile']
    if profile.get('input_kind')=='image_transcription' and profile['dictionary'] not in DATASETS:
        from .image_page import prepare_section
        original = load_profile(profile['dictionary'],profile['volume'])
        raw = source_pages(original,[p['page'] for p in plan['pages']])
        if prepare_section(original,raw,version=profile['version'])!=(profile,plan['pages']):
            raise ValueError('Image section has changed')
    if profile.get('input_kind')=='ordered_ocr':
        from .printed_layout import prepare
        original = load_profile(profile['dictionary'],profile['volume'])
        raw = source_pages(original,[p['page'] for p in plan['pages']])
        if prepare(original,raw)!=(profile,plan['pages']):
            raise ValueError('Printed layout no longer matches retained sources')
    if profile['dictionary'] in DATASETS:
        approved = load_profile(profile['dictionary'], profile['volume'])
        pages = source_pages(approved, [p['page'] for p in plan['pages']])
        from .image_page import prepare
        approved, pages = prepare(approved, pages, version=profile.get('version'))
        if (profile != approved or plan['pages'] != pages or
                plan['windows'] != windows(pages, settings.max_char_buffer, settings.overlap)):
            raise ValueError('Input differs from the current untranscribed OCR scope')
    with run_lock(directory):
        if (directory / 'plan.json').exists() and not resume:
            raise ValueError('Run already exists; use --resume to reuse recorded results')
        save_immutable(directory / 'plan.json', canonical(run))
        if (directory / 'complete.json').exists() and all((directory / 'chunks' / w['id'] / 'raw.jsonl').exists() for w in run['plan']['windows']):
            return validate_run(identity, root)
        gate = RateGate(settings.requests_per_minute)
        def process(window):
            target = directory / 'chunks' / window['id']
            if (target / 'raw.jsonl').exists():
                saved = [json.loads(line) for line in (target / 'raw.jsonl').read_bytes().splitlines()]
                if len(saved) != settings.passes or any(doc['text'] != window['text'] or doc['document_id'] != window['id'] for doc in saved):
                    raise ValueError('Chunk checkpoint differs from its source')
                return
            from .recovery import window_profile
            try: extract_window(window, window_profile(plan,window), settings, target, gate, provider_factory)
            except Exception as error:
                failure = {'chunk_id': window['id'], 'error_class': type(error).__name__,
                           'status': 'failed; raw responses retained; not published'}
                save_immutable(target / 'failures' / (digest(canonical(failure)) + '.json'), canonical(failure))
                raise
        invocation = uuid.uuid4().hex; started = time.monotonic(); outcome = 'interrupted'
        save_immutable(directory / 'invocations' / (invocation + '.start.json'), canonical({'run_id': identity}))
        try:
            if settings.workers == 1:
                # Never queue a second model request after a failed sequential call.
                for window in plan['windows']:
                    process(window)
            else:
                with ThreadPoolExecutor(max_workers=settings.workers) as pool:
                    list(pool.map(process, run['plan']['windows']))
            result = validate_run(identity, root)
            if profile.get('input_kind')=='image_transcription':
                from .image_page import verify_responses
                verify_responses(plan,directory)
                if not result['entries']:
                    raise ValueError('LLM returned no image-matched entries; see validation report')
            save_immutable(directory / 'complete.json', canonical({'run_id': identity, 'chunks': len(run['plan']['windows'])}))
            outcome = 'complete'
            return result
        finally:
            save_immutable(directory / 'invocations' / (invocation + '.finish.json'),
                           canonical({'elapsed_seconds': time.monotonic() - started, 'outcome': outcome}))


def read_run(identity, root=ROOT):
    if len(identity) != 64 or any(c not in '0123456789abcdef' for c in identity):
        raise ValueError('Invalid extraction run ID')
    run = json.loads((root / identity / 'plan.json').read_bytes())
    if run['id'] != identity or digest(canonical(run['plan'])) != identity:
        raise ValueError('Extraction plan hash mismatch')
    return run


def validate_run(identity, root=ROOT):
    run = read_run(identity, root); directory = root / identity
    if run['plan'].get('recovery'):
        from .recovery import verify_inherited
        verify_inherited(run['plan'], directory)
    pages = {page['id']: page for page in run['plan']['pages']}
    example_quotes = {e['extraction_text'] for sample in run['plan']['profile'].get('examples',[])
                      for e in sample['extractions']}
    entries = {}; errors = []; missing = []
    for window in run['plan']['windows']:
        path = directory / 'chunks' / window['id'] / 'raw.jsonl'
        if not path.exists(): missing.append(window['id']); continue
        documents = [json.loads(line) for line in path.read_bytes().splitlines()]
        if len(documents) != run['plan']['settings']['passes'] or any(doc['text'] != window['text'] or doc['document_id'] != window['id'] for doc in documents):
            raise ValueError('Raw extraction differs from its input')
        group = window['segments'][0]['page_id']
        if run['plan']['profile'].get('input_kind')=='ordered_ocr' and not any(d.get('extractions') for d in documents):
            errors.append({'reason':'model_returned_no_entries','chunk_id':window['id']})
        for extraction in [e for doc in documents for e in doc.get('extractions') or []]:
            try:
                located = extraction
                if run['plan']['profile'].get('input_kind') == 'ordered_ocr':
                    from .printed_layout import locate_unaligned
                    located = locate_unaligned(extraction, window['text'])
                entry = validate_extraction(located, window['text'],
                    framed=run['plan']['profile'].get('framed_headwords', False),
                    numbered_alignment=run['plan']['profile'].get('numbered_alignment',False),
                    clipped_left=window['clipped_left'], clipped_right=window['clipped_right'])
                if located is not extraction:
                    entry['alignment_method'] = 'unique_verbatim_quote'
                shift = window['group_start']; entry['start'] += shift; entry['end'] += shift
                entry['source_segments'] = source_spans(entry['start'], entry['end'], window, pages)
                for spans in entry['fields'].values():
                    for span in spans:
                        span['start'] += shift; span['end'] += shift
                        span['source_segments'] = source_spans(span['start'], span['end'], window, pages)
                check_layout(run['plan']['profile']['dictionary'],entry,pages)
                entry['group_id'] = group
                entries.setdefault(group, []).append(entry)
            except ValueError as error:
                quote = extraction.get('extraction_text')
                leaked = isinstance(quote,str) and quote in example_quotes and quote not in window['text']
                errors.append({'reason': 'few_shot_quote_outside_input' if leaked else str(error),
                               'chunk_id': window['id'], 'candidate': extraction})
    accepted = []
    for candidates in entries.values():
        valid, conflicts = reconcile(candidates); accepted.extend(valid); errors.extend(conflicts)
    uncovered = []
    for page in pages.values():
        covered = sorted((s['char_start'], s['char_end']) for e in accepted for s in e['source_segments'] if s['page_id'] == page['id'])
        position = 0
        for start, end in covered + [(len(page['raw_text']), len(page['raw_text']))]:
            if start > position and page['raw_text'][position:start].strip():
                uncovered.append({'page_id': page['id'], 'char_start': position, 'char_end': start,
                                  'raw_text': page['raw_text'][position:start], 'reason': 'uncovered_source_text'})
            position = max(position, end)
    report = {'run_id': identity, 'entries': accepted, 'errors': errors, 'missing_chunks': missing,
              'uncovered': uncovered, 'status': 'incomplete' if missing else
              'awaiting_image_check' if run['plan']['profile'].get('input_kind')=='ordered_ocr' else
              ('image_check_partial' if errors or uncovered else 'image_check_passed')
              if run['plan']['profile'].get('input_kind')=='image_transcription' else 'machine_validated',
              'scholarly_evaluation': 'not_evaluated'}
    # Validation snapshots remain immutable even for an interrupted run.
    report_id = digest(canonical(report))
    save_immutable(directory / 'validation' / (report_id + '.json'), canonical(report))
    return {'run_id': identity, 'status': report['status'], 'entries': len(accepted), 'errors': len(errors),
            'missing_chunks': len(missing), 'uncovered_spans': len(uncovered), 'report_id': report_id}


def statistics(identity, root=ROOT):
    run = read_run(identity, root); calls = []; failures = []
    recovery = run['plan'].get('recovery', [])
    reused = set(recovery[-1]['reused']) if recovery else set()
    for path in sorted((root / identity / 'chunks').glob('*/requests/*.json')):
        if path.parent.parent.name in reused:
            continue
        record = json.loads(path.read_bytes())
        (calls if 'outputs' in record else failures).append(record)
    records = calls + failures
    measured = [r for r in records if r.get('usage') and
                type(r['usage'].get('input_tokens')) is int and type(r['usage'].get('output_tokens')) is int]
    inputs = sum(r['usage']['input_tokens'] for r in measured)
    outputs = sum(r['usage']['output_tokens'] for r in measured)
    settings = run['plan']['settings']; ir = settings['input_usd_per_million']; out = settings['output_usd_per_million']
    journal = root / identity / 'invocations'
    finishes = list(journal.glob('*.finish.json'))
    unfinished = len(list(journal.glob('*.start.json'))) - len(finishes)
    finished = [json.loads(p.read_bytes()) for p in finishes]
    elapsed = sum(item['elapsed_seconds'] for item in finished)
    complete = (root / identity / 'complete.json').exists()
    uncertain_requests = unfinished > 0 or any(item['outcome'] != 'complete' for item in finished)
    cost = None if (not complete or uncertain_requests or ir is None or out is None or len(measured) != len(records)) else (inputs * ir + outputs * out) / 1e6
    characters = sum(len(page['raw_text']) for page in run['plan']['pages'])
    inherited = {'reused_chunks':len(reused),'parent_run':recovery[-1]['parent']} if recovery else {}
    return {'run_id': identity, **inherited, 'successful_requests': len(calls), 'failed_attempts': len(failures),
            'input_tokens_measured': inputs, 'output_tokens_measured': outputs,
            'usage_unavailable_requests': len(records) - len(measured),
            'possible_unrecorded_requests': uncertain_requests,
            'request_seconds': sum(r['elapsed_seconds'] for r in records),
            'invocation_wall_seconds_measured': elapsed, 'unfinished_invocations': unfinished,
            'source_characters_per_second': characters / elapsed if complete and not unfinished and elapsed and not reused else None,
            'model_versions': sorted({r['usage']['model_version'] for r in measured if r['usage'].get('model_version')}),
            'estimated_usd': cost, 'pricing_source': 'operator_supplied_rates',
            'usage_note': 'Unreported usage is unknown, not zero; estimates exclude pricing tiers and discounts.'}


def visualize(identity, root=ROOT):
    import html
    import langextract as lx
    run = read_run(identity, root); directory = root / identity / 'visualization'; directory.mkdir(exist_ok=True)
    links = []
    for i, window in enumerate(run['plan']['windows'], 1):
        raw = root / identity / 'chunks' / window['id'] / 'raw.jsonl'
        if not raw.exists(): continue
        for n, document in enumerate(lx.io.load_annotated_documents_jsonl(raw, show_progress=False), 1):
            result = lx.visualize(document); rendered = result if isinstance(result, str) else result.data
            name = f'{i}.html' if n == 1 else f'{i}-pass-{n}.html'
            (directory / name).write_text(rendered)
            links.append(f'<li><a href="{name}">抽出範囲 {i}・試行 {n}</a> — {html.escape(window["segments"][0]["page_id"])}</li>')
    (directory / 'index.html').write_text('<!doctype html><html lang="ja"><meta charset="utf-8"><title>LangExtract原文照合</title><h1>抽出結果と原文</h1><p>未校正・機械抽出。表示だけで項目境界や語義の正しさを保証しません。</p><ul>' + ''.join(links) + '</ul></html>')
    kind = run['plan']['profile'].get('input_kind')
    if kind in ('image_transcription','ordered_ocr'):
        if kind == 'ordered_ocr':
            from .printed_report import report
        else:
            from .image_report import report
        return {**report(identity,root),'langextract_html':str(directory/'index.html'),'chunks':len(links)}
    return {'report': str(directory / 'index.html'), 'chunks': len(links)}
