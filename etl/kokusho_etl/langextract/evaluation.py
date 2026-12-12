"""Independent, source-bound evaluation; never infer human approval from AI output.

Gold covers every selected page. Few-shot pages are excluded, even when the
annotated excerpt differs. Metrics describe this sample, not the whole book.
"""
import datetime as dt
import html
import json
from collections import Counter, defaultdict
from pathlib import Path

from ..storage import canonical, digest, save_immutable
from .corpus import load_profile, source_pages
from .grounding import FIELDS
from .runtime import ROOT, read_run, run_lock, statistics, validate_run, visualize


def independent_pages(profile, pages):
    training = {(e.get('source_id') or profile['source_id'], e['page']) for e in profile['examples']}
    if any((p['source_id'], p['page']) in training for p in pages):
        raise ValueError('Evaluation pages overlap few-shot pages; select held-out pages')


def page_identity(pages):
    return [{'page_id': p['id'], 'input_sha256': p['input_sha256']} for p in pages]


def gold_template(output, *, identity=None, dictionary=None, volume=None, selected=None, root=ROOT):
    """Write source pages and empty annotation slots, without copying predictions."""
    if identity:
        if selected or volume:
            raise ValueError('A run template must cover all its pages; omit --page and --volume')
        plan = read_run(identity, root)['plan']; profile, pages = plan['profile'], plan['pages']
    else:
        if not selected: raise ValueError('Select held-out pages with --page')
        profile = load_profile(dictionary, volume); pages = source_pages(profile, selected)
    independent_pages(profile, pages)
    value = {'schema_version': 1, 'dictionary': profile['dictionary'],
             'source_id': profile['source_id'], 'pages': page_identity(pages),
             'review': {'status': 'draft', 'reviewer': '', 'reviewed_at': '',
                        'method': '', 'all_pages_exhaustively_annotated': False},
             'entries': [],
             'annotation_instructions': 'Annotate all dictionary entries independently of model output. '
                'Use original OCR codepoint offsets; do not silently correct OCR. '
                'A field is {text, source_segments:[{page_id,char_start,char_end}]}. '
                'An entry has id, source_segments and fields; headword requires one field. '
                'Record source-image checks and uncertain boundaries in review.method. '
                'Do not mark human_confirmed until a responsible human has reviewed the complete sample.'}
    destination = Path(output)
    # Never overwrite a curator's annotations, including with another empty template.
    source_path = destination.with_suffix(destination.suffix + '.sources.json')
    if destination.exists(): raise FileExistsError(destination)
    if profile.get('input_kind')=='ordered_ocr':
        value['annotation_instructions'] = value['annotation_instructions'].replace(
            'original OCR codepoint offsets','reordered OCR codepoint offsets from raw_text')
    if profile.get('input_kind')=='image_transcription':
        # The lineage includes pre-inference AI judgements. Never prime the human reviewer.
        pages = [{k:v for k,v in p.items() if k not in ('lineage','line_regions')} for p in pages]
        value['annotation_instructions'] = value['annotation_instructions'].replace(
            'original OCR codepoint offsets; do not silently correct OCR',
            'image transcription codepoint offsets; compare with NDL and record discrepancies')
    save_immutable(source_path, canonical({'pages': pages, 'scope': 'original source only; no predictions'}))
    with destination.open('x') as handle: json.dump(value, handle, ensure_ascii=False, indent=2)
    return {'template': str(destination), 'sources': str(source_path), 'pages': len(pages),
            'review_status': 'draft', 'model_called': False}


def segment_key(segments):
    return tuple((s['page_id'], s['char_start'], s['char_end']) for s in segments)


def check_segments(segments, pages):
    """Validate ordered, contiguous page-crossing spans and return verbatim text."""
    if not isinstance(segments, list) or not segments: raise ValueError('Missing source segments')
    pieces = []; previous = None
    for s in segments:
        if not isinstance(s, dict): raise ValueError('Invalid source segment')
        p = pages.get(s.get('page_id')); start, end = s.get('char_start'), s.get('char_end')
        if (p is None or type(start) is not int or type(end) is not int or
                not 0 <= start < end <= len(p['raw_text'])):
            raise ValueError('Invalid source position')
        if previous:
            old, old_end = previous
            if (p['source_id'] != old['source_id'] or p['page'] != old['page'] + 1 or
                    old_end != len(old['raw_text']) or start != 0):
                raise ValueError('Discontinuous source segments')
        pieces.append(p['raw_text'][start:end]); previous = (p, end)
    return '\n'.join(pieces)


def checked_entries(entries, pages):
    if not isinstance(entries, list): raise ValueError('Entries must be an array')
    ids = set(); ranges = {}; heads = set()
    for e in entries:
        if not isinstance(e, dict) or not isinstance(e.get('id'), str) or not e['id'] or e['id'] in ids:
            raise ValueError('Entry IDs must be nonempty and unique')
        ids.add(e['id']); check_segments(e.get('source_segments'), pages)
        fields = e.get('fields')
        if not isinstance(fields, dict) or set(fields) - FIELDS:
            raise ValueError('Invalid evaluation fields')
        if not isinstance(fields.get('headword'), list) or len(fields['headword']) != 1:
            raise ValueError('One headword is required')
        for name, values in fields.items():
            if not isinstance(values, list): raise ValueError('Fields must be arrays')
            seen = set()
            for v in values:
                if not isinstance(v, dict) or not isinstance(v.get('text'), str) or not v['text']:
                    raise ValueError('Invalid field value')
                if check_segments(v.get('source_segments'), pages) != v['text']:
                    raise ValueError('Field text differs from original source')
                for s in v['source_segments']:
                    if not any(s['page_id'] == t['page_id'] and t['char_start'] <= s['char_start'] < s['char_end'] <= t['char_end']
                               for t in e['source_segments']):
                        raise ValueError('Field escapes its dictionary entry')
                key = (v['text'], segment_key(v['source_segments']))
                if key in seen: raise ValueError('Duplicate field annotation')
                seen.add(key)
        head = head_key(e)
        if head in heads: raise ValueError('Duplicate headword occurrence')
        heads.add(head)
        for s in e['source_segments']:
            ranges.setdefault(s['page_id'], []).append((s['char_start'], s['char_end']))
    for spans in ranges.values():
        spans.sort()
        if any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
            raise ValueError('Overlapping dictionary entry annotations')
    return entries


def head_key(entry):
    h = entry['fields']['headword'][0]
    return (h['text'], segment_key(h['source_segments']))


def check_dataset(dataset, plan, *, gold):
    if (not isinstance(dataset, dict) or dataset.get('schema_version') != 1 or dataset.get('dictionary') != plan['profile']['dictionary'] or
            dataset.get('source_id') != plan['profile']['source_id'] or
            dataset.get('pages') != page_identity(plan['pages'])):
        raise ValueError('Evaluation source identity, page coverage or input hash differs')
    if gold:
        review = dataset.get('review') or {}
        if (not isinstance(review, dict) or review.get('status') != 'human_confirmed' or
                not isinstance(review.get('reviewer'), str) or not review['reviewer'].strip() or
                not isinstance(review.get('method'), str) or not review['method'].strip() or
                review.get('all_pages_exhaustively_annotated') is not True):
            raise ValueError('Independent human-confirmed, exhaustive gold annotations are required')
        try: dt.datetime.fromisoformat(review['reviewed_at'].replace('Z', '+00:00'))
        except (KeyError, AttributeError, ValueError): raise ValueError('Gold review requires an ISO review timestamp') from None
    elif not isinstance(dataset.get('method'), str) or not dataset['method'].strip():
        raise ValueError('Baseline method and version must be identified')
    return checked_entries(dataset.get('entries'), {p['id']: p for p in plan['pages']})


def precision_recall(expected, predicted):
    truth, actual = Counter(expected), Counter(predicted)
    tp = sum((truth & actual).values()); ng, np = sum(truth.values()), sum(actual.values())
    precision = tp / np if np else None; recall = tp / ng if ng else None
    return {'true_positive': tp, 'false_positive': np - tp, 'false_negative': ng - tp,
            'precision': precision, 'recall': recall, 'f1': 2 * tp / (np + ng) if np + ng else None}


def score_entries(gold, predicted):
    """Count occurrences, not unique spellings; a repeated word has distinct offsets."""
    truth = {head_key(e): e for e in gold}; groups = defaultdict(list)
    for e in predicted: groups[head_key(e)].append(e)
    # Duplicates are false positives, never collapsed or cherry-picked for fields.
    actual = {k: values[0] for k, values in groups.items() if len(values) == 1}
    matched = truth.keys() & actual.keys()
    def values(entry, name): return [v['text'] for v in entry['fields'].get(name, [])]
    def field_positions(entries):
        return [(head_key(e), name, v['text'], segment_key(v['source_segments']))
                for e in entries for name, fields in e['fields'].items() for v in fields]
    metrics = {'gold_entries': len(gold), 'predicted_entries': len(predicted),
               'headword': precision_recall([head_key(e) for e in gold], [head_key(e) for e in predicted]),
               'boundary': precision_recall([segment_key(e['source_segments']) for e in gold],
                                             [segment_key(e['source_segments']) for e in predicted]),
               'field_source_position': precision_recall(field_positions(gold), field_positions(predicted)),
               'missing_entry_ids': [e['id'] for key, e in truth.items() if key not in groups],
               'unexpected_headwords': [e['fields']['headword'][0] for e in predicted if head_key(e) not in truth],
               'duplicate_headword_predictions': sum(len(es) - 1 for es in groups.values())}
    for name in ('reading', 'definition'):
        correct = sum(values(truth[k], name) == values(actual[k], name) for k in matched)
        # Missing headwords count as failures in the end-to-end rate.
        metrics[name + '_exact'] = {'correct': correct, 'matched_headwords': len(matched),
            'among_matched': correct / len(matched) if matched else None,
            'over_all_gold': correct / len(gold) if gold else None}
    return metrics


def raw_grounding_audit(run, root):
    """Inspect pre-filter outputs too: rejected hallucinations must not disappear."""
    count = absent = malformed = entries = absent_entries = 0
    for window in run['plan']['windows']:
        path = root / run['id'] / 'chunks' / window['id'] / 'raw.jsonl'
        for line in path.read_bytes().splitlines():
            for e in json.loads(line).get('extractions') or []:
                entries += 1
                absent_entries += not isinstance(e.get('extraction_text'), str) or not e['extraction_text'] or e['extraction_text'] not in window['text']
                attrs = e.get('attributes')
                if not isinstance(attrs, dict) or not isinstance(e.get('extraction_text'), str):
                    malformed += 1; continue
                for value in attrs.values():
                    values = [value] if isinstance(value, str) else ([] if value is None else value)
                    if not isinstance(values, list): malformed += 1; continue
                    for text in values:
                        if not isinstance(text, str) or not text: malformed += 1; continue
                        count += 1
                        absent += text not in e['extraction_text'] or e['extraction_text'] not in window['text']
    return {'scope': 'all raw chunk/pass outputs before filtering, including overlap duplicates',
            'entries': entries, 'entries_absent_from_source': absent_entries,
            'absent_entry_rate': absent_entries / entries if entries else None,
            'field_values': count, 'values_absent_from_entry_source': absent,
            'absent_rate': absent / count if count else None, 'malformed_values': malformed,
            'semantic_cross_entry_contamination': 'requires independent annotation; not established by substring checks'}


def evaluate_run(identity, gold_path, *, baseline_path=None, root=ROOT):
    run = read_run(identity, root); plan = run['plan']; independent_pages(plan['profile'], plan['pages'])
    gold_bytes = Path(gold_path).read_bytes(); dataset = json.loads(gold_bytes)
    gold = check_dataset(dataset, plan, gold=True)
    baseline = None; baseline_bytes = None; baseline_entries = None; baseline_audit = None
    if baseline_path:
        baseline_bytes = Path(baseline_path).read_bytes(); baseline = json.loads(baseline_bytes)
        if baseline.get('schema_version') == 2:
            from .baseline import checked_baseline
            baseline_entries, baseline_audit = checked_baseline(baseline, plan)
        else:
            baseline_entries = check_dataset(baseline, plan, gold=False)
    directory = root / identity
    with run_lock(directory):
        validated = validate_run(identity, root)
        if validated['missing_chunks'] or not (directory / 'complete.json').exists():
            raise ValueError('Complete extraction is required; resume the run before evaluation')
        validation = json.loads((directory / 'validation' / (validated['report_id'] + '.json')).read_bytes())
        report = {'schema_version': 1, 'run_id': identity, 'dictionary': plan['profile']['dictionary'],
            'status': 'compared_with_human_asserted_gold', 'gold_sha256': digest(gold_bytes),
            'review': dataset['review'], 'validation_report_id': validated['report_id'],
            'pages': page_identity(plan['pages']), 'metrics': score_entries(gold, validation['entries']),
            'raw_grounding': raw_grounding_audit(run, root), 'usage': statistics(identity, root),
            'validation_errors': len(validation['errors']),
            'limitations': 'Human review is a curator assertion, not authenticated by this software. '
                'Results cover only these pages. Exact OCR equality does not prove corrected text or semantic fidelity.'}
        if baseline:
            report['baseline'] = {'method': baseline['method'], 'sha256': digest(baseline_bytes),
                                  'metrics': score_entries(gold, baseline_entries)}
            if baseline_audit is not None:
                report['baseline'].update(grounding=baseline_audit, usage=baseline['usage'],
                    unresolved=baseline['unresolved'], limitations=baseline['limitations'],
                    parser_sha256=baseline['parser_sha256'], adapter_sha256=baseline['adapter_sha256'])
        visualize(identity, root)
        report_id = digest(canonical(report)); target = directory / 'evaluation' / report_id
        save_immutable(target / 'report.json', canonical(report))
        save_immutable(target / 'gold.json', gold_bytes)
        if baseline_bytes is not None: save_immutable(target / 'baseline.json', baseline_bytes)
        body = '<!doctype html><html lang="ja"><meta charset="utf-8"><title>辞書抽出の評価</title>'
        body += '<h1>辞書抽出の評価</h1><p>独立した人手確認データとの比較。対象ページ以外の精度は未評価。</p>'
        body += '<p><a href="../../visualization/index.html">LangExtractの原文照合表示</a></p>'
        body += '<pre>' + html.escape(json.dumps(report, ensure_ascii=False, indent=2)) + '</pre></html>'
        save_immutable(target / 'index.html', body.encode())
    return {'report_id': report_id, 'report': str(target / 'report.json'),
            'html': str(target / 'index.html'), 'metrics': report['metrics'], 'status': report['status']}
