"""Preserve existing coordinate-parser predictions, including grounding failures.

This adapter never repairs parser output or writes dictionary/publication data.
Unlike gold annotations, predictions may contain normalized or ungrounded values;
these stay in metric denominators and are separately audited.
"""
import json
import re
import time
from collections import defaultdict
from pathlib import Path

from .. import structured
from ..providers import artifact, batch_for, source_config, check_rights
from ..storage import canonical, digest, save_immutable
from .corpus import load_profile, source_pages
from . import early
from .evaluation import independent_pages, page_identity
from .runtime import ROOT, read_run

FORMAT = 'ndl-coordinate-parser-v1'


def evidence_ranges(entry, pages):
    """Validate every original quote and merge only touching source intervals."""
    ranges = defaultdict(list)
    if not isinstance(entry.get('citations'), list) or not entry['citations']:
        raise ValueError('Baseline entry requires source citations')
    for c in entry['citations']:
        p = pages.get(c.get('page_id')); a, b = c.get('start'), c.get('end')
        if (p is None or type(a) is not int or type(b) is not int or
                c.get('page') != p['page'] or not 0 <= a < b <= len(p['raw_text']) or
                p['raw_text'][a:b] != c.get('quote')):
            raise ValueError('Baseline citation differs from source')
        ranges[p['id']].append((a, b))
    result = []
    for pid in sorted(ranges, key=lambda pid: pages[pid]['page']):
        for a, b in sorted(ranges[pid]):
            if result and result[-1]['page_id'] == pid and a <= result[-1]['char_end']:
                result[-1]['char_end'] = max(b, result[-1]['char_end'])
            else:
                result.append({'page_id': pid, 'char_start': a, 'char_end': b})
    return result


def locate_value(value, ranges, pages):
    """Return a unique literal occurrence within evidence; never normalize it."""
    groups = []
    for s in ranges:
        previous = groups[-1][-1] if groups else None
        adjacent = previous and (pages[s['page_id']]['page'] == pages[previous['page_id']]['page'] + 1 and
                                 previous['char_end'] == len(pages[previous['page_id']]['raw_text']) and s['char_start'] == 0)
        if adjacent: groups[-1].append(s)
        else: groups.append([s])
    matches = []
    for group in groups:
        # Match the same synthetic newline at page boundaries as LX and gold.
        pieces = []; offsets = []; cursor = 0
        for s in group:
            text = pages[s['page_id']]['raw_text'][s['char_start']:s['char_end']]
            offsets.append((cursor, cursor + len(text), s)); pieces.append(text); cursor += len(text) + 1
        joined = '\n'.join(pieces)
        start = 0
        while (start := joined.find(value, start)) >= 0:
            end = start + len(value); spans = []
            for a, b, s in offsets:
                lo, hi = max(a, start), min(b, end)
                if lo < hi:
                    spans.append({'page_id': s['page_id'], 'char_start': s['char_start'] + lo - a,
                                  'char_end': s['char_start'] + hi - a})
            # A leading/trailing synthetic separator is not source evidence.
            if spans and '\n'.join(pages[s['page_id']]['raw_text'][s['char_start']:s['char_end']] for s in spans) == value:
                matches.append(spans)
            start += 1
    if len(matches) == 1: return matches[0], None
    return [], 'ambiguous_source_occurrence' if matches else 'absent_from_source_evidence'


def project_predictions(entries, context_pages):
    """Keep all predicted values; an unknown position is an explicit empty list."""
    pages = {p['id']: p for p in context_pages}; predicted = []; issues = []; ids = set(); count = 0
    for e in entries:
        if not isinstance(e.get('id'), str) or not e['id'] or e['id'] in ids:
            raise ValueError('Baseline prediction IDs must be unique')
        ids.add(e['id']); ranges = evidence_ranges(e, pages)
        values = {'headword': [e.get('headword')], 'reading': [e['reading']] if e.get('reading') else [],
                  'part_of_speech': [e['part_of_speech']] if e.get('part_of_speech') else [],
                  'definition': [s['definition_original'] for s in e['senses']]}
        fields = {}
        for name, texts in values.items():
            fields[name] = []
            for text in texts:
                if not isinstance(text, str) or not text: raise ValueError('Invalid baseline predicted value')
                spans, reason = locate_value(text, ranges, pages); count += 1
                fields[name].append({'text': text, 'source_segments': spans})
                if reason: issues.append({'entry_id': e['id'], 'field': name, 'text': text, 'reason': reason})
        predicted.append({'id': e['id'], 'source_segments': ranges, 'fields': fields})
    return predicted, {'predictions': len(predicted), 'field_values': count, 'unlocated_fields': len(issues),
                       'unlocated_headwords': sum(i['field'] == 'headword' for i in issues), 'issues': issues}


def checked_baseline(dataset, plan):
    """Validate source identity, then derive positions from raw predictions anew."""
    if (dataset.get('schema_version') != 2 or dataset.get('prediction_format') != FORMAT or
            dataset.get('dictionary') != plan['profile']['dictionary'] or
            dataset.get('source_id') != plan['profile']['source_id'] or
            dataset.get('pages') != page_identity(plan['pages']) or
            not isinstance(dataset.get('method'), str) or not dataset['method'].strip()):
        raise ValueError('Baseline source identity, format or page coverage differs')
    if (not all(isinstance(dataset.get(k), str) and re.fullmatch('[0-9a-f]{64}', dataset[k])
                for k in ('parser_sha256', 'adapter_sha256')) or
            not isinstance(dataset.get('usage'), dict) or not isinstance(dataset.get('unresolved'), list) or
            not isinstance(dataset.get('limitations'), str)):
        raise ValueError('Baseline provenance or reporting metadata is missing')
    context = dataset.get('context_pages'); pages = {}
    if not isinstance(context, list): raise ValueError('Baseline source context is missing')
    for p in context:
        if (p['source_id'] != dataset['source_id'] or type(p['page']) is not int or
                p['id'] != f"{p['source_id']}_{p['page']}" or p['id'] in pages or
                digest(p['raw_text'].encode()) != p['input_sha256']):
            raise ValueError('Baseline context page identity or hash differs')
        pages[p['id']] = p
    for p in plan['pages']:
        if p['id'] not in pages or any(p[k] != pages[p['id']][k] for k in ('raw_text', 'input_sha256')):
            raise ValueError('Baseline selected source text differs')
    selected = {p['page'] for p in plan['pages']}
    entries = dataset.get('raw_predictions')
    if not isinstance(entries, list) or any(e.get('source_id') != dataset['source_id'] or e.get('page') not in selected for e in entries):
        raise ValueError('Baseline predictions escape selected heading pages')
    return project_predictions(entries, context)


def export_baseline(output, *, identity=None, dictionary=None, volume=None, selected=None, root=ROOT):
    """Run the unchanged edition parser; save a comparison file, never gold."""
    destination = Path(output)
    if destination.exists(): raise FileExistsError(destination)
    if identity:
        if selected or volume: raise ValueError('A run baseline covers all run pages; omit --page and --volume')
        plan = read_run(identity, root)['plan']; profile, pages = plan['profile'], plan['pages']
    else:
        if not selected: raise ValueError('Select held-out pages with --page')
        profile = load_profile(dictionary, volume); pages = source_pages(profile, selected)
        plan = {'profile': profile, 'pages': pages}
    independent_pages(profile, pages)
    vertical = profile['dictionary'] in early.DATASETS
    if not vertical and profile['source_id'] not in structured.ADAPTERS:
        raise ValueError('No existing coordinate parser for this edition')
    # The existing parser consumes the entire volume to preserve reading-order
    # context and continuations. Do not change its immutable publication inputs.
    source = source_config('ndl', profile['source_id']); check_rights(source)
    batch_id, batch = batch_for(source); check_rights(batch['source'])
    raw = artifact(batch, 'fulltext.json'); manifest = json.loads(artifact(batch, 'manifest.json'))
    if (manifest.get('@id') != source['iiif_manifest_url'] or
            [m.get('value') for m in manifest.get('metadata', []) if m.get('label') == 'Access Restrictions'] != ['PDM']):
        raise ValueError('Baseline requires the verified PDM edition')
    rows = json.loads(raw)['list']
    if vertical and identity and source_pages(profile,[p['page'] for p in pages]) != pages:
        raise ValueError('Baseline run differs from eligible OCR source pages')
    parser = early if vertical else structured
    started = time.perf_counter()
    if vertical:
        entries, unresolved = early.predict(profile['dictionary'],pages)
    else:
        entries, unresolved = structured.extract_dictionary(profile['source_id'], rows, manifest)
    elapsed = time.perf_counter() - started
    selected_pages = {p['page'] for p in pages}; selected_ids = {p['id'] for p in pages}
    predictions = [e for e in entries if e['page'] in selected_pages]
    needed = selected_ids | {c['page_id'] for e in predictions for c in e['citations']}
    context = [{'id': r['id'], 'source_id': r['book'], 'page': r['page'], 'raw_text': r['contents'],
                'input_sha256': digest(r['contents'].encode())} for r in rows if r['id'] in needed]
    errors = [e for e in unresolved if e.get('page_id') in selected_ids or
              any(e.get('id', '').startswith(pid + '_') for pid in selected_ids)]
    result = {'schema_version': 2, 'prediction_format': FORMAT, 'dictionary': profile['dictionary'],
              'source_id': profile['source_id'], 'pages': page_identity(pages),
              'method': parser.VERSION, 'parser_sha256': digest(Path(parser.__file__).read_bytes()),
              'adapter_sha256': digest(Path(__file__).read_bytes()),
              'batch_id': batch_id, 'fulltext_sha256': digest(raw), 'context_pages': context,
              'raw_predictions': predictions, 'unresolved': errors,
              'usage': {'scope': 'existing parser over entire retained volume; not sample-only latency',
                        'pages': len(rows), 'seconds': elapsed, 'model_called': False, 'api_cost_usd': 0},
              'limitations': 'Predictions, not human gold. All entries starting on selected pages are counted, '
                  'including continuations beyond the sample. Original parser values are not repaired. '
                  'Source positions use exact unique occurrences inside cited evidence. '
                  'Boundary metrics compare source coverage, not reconstructed reading order. '
                  'Parser sees the entire volume; model sample context may be smaller.'}
    if vertical:
        result['usage'].update(scope='vertical heading predictions on selected pages only', pages=len(pages))
        result['limitations'] = ('Predictions from OCR boxes without human verification. No definitions inferred. '
                                 'Only selected pages are processed. Unaligned Iroha readings are held.')
    _, audit = checked_baseline(result, plan); result['grounding_audit'] = audit
    save_immutable(destination, canonical(result))
    return {'output': str(destination), 'predictions': len(predictions), 'unresolved': len(errors),
            'grounding': {k:v for k,v in audit.items() if k != 'issues'},
            'model_called': False, 'quality': 'not_evaluated_without_human_gold'}
