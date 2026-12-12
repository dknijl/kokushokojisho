"""Source-bound explanation drafts. No generated gloss is accepted without a quote."""
import csv
import json
from pathlib import Path
from .structured import coordinate_lines,ADAPTERS,VERSION


def read_glosses(pid):
    with Path('data/editorial/modern-glosses.tsv').open() as stream:
        rows = list(csv.reader((line for line in stream if not line.startswith('#')), delimiter='\t'))
    if any(len(row) != 4 or not all(row) for row in rows):
        raise ValueError('Each gloss needs an entry, reading, source quote and explanation')
    if len({tuple(row[:3]) for row in rows}) != len(rows):
        raise ValueError('Duplicate editorial sense')
    if any(row[0].split('_')[0] not in ADAPTERS for row in rows):
        raise ValueError('Editorial source has no supported adapter')
    return [row for row in rows if row[0].startswith(pid+'_')]


def quote_evidence(entry, quote):
    """Slice reading-order tokens without confusing their raw OCR offsets."""
    body = ''.join(c['quote'] for c in entry['citations'])
    if body != entry['original_text'].replace('\n', ''):
        raise ValueError('Editorial entry has inconsistent reading-order evidence')
    start = body.find(quote)
    if not quote or start < 0 or body.find(quote, start+1) >= 0:
        raise ValueError('Editorial quote must occur exactly once: '+entry['id']+' '+quote)
    end = start+len(quote)
    offset = 0
    result = []
    for citation in entry['citations']:
        size = len(citation['quote'])
        if citation['end']-citation['start'] != size:
            raise ValueError('Invalid source span')
        left, right = max(start-offset, 0), min(end-offset, size)
        if left < right:
            result.append({**citation, 'start':citation['start']+left,
                           'end':citation['start']+right, 'quote':citation['quote'][left:right]})
        offset += size
    return result


def apply_glosses(entries, rows):
    by_id = {entry['id']:entry for entry in entries}
    senses = {}
    for key, reading, quote, modern in rows:
        entry = by_id.get(key)
        if not entry or entry['reading'] != reading:
            raise ValueError('Editorial lemma no longer matches extraction: '+key)
        citations = quote_evidence(entry, quote)
        senses.setdefault(key, []).append({'definition_original':quote,
            'definition_modern':modern, 'citations':citations})
    for key, definitions in senses.items():
        # Keep the entire OCR text and its citations; these selected senses are
        # explanation drafts, not a claim to have modernized the entire entry.
        by_id[key]['senses'] = definitions
        by_id[key]['status'] = 'ai_draft'


def all_citations(entry):
    yield from entry['citations']
    for sense in entry['senses']:
        yield from sense.get('citations', [])
    for form in entry.get('forms', []):
        proof = form['evidence']
        yield from proof['citations'] if 'citations' in proof else [proof]


def attested_form(entry, form):
    if not 1 <= len(form['text']) <= 32:
        raise ValueError('Editorial form must contain 1–32 characters')
    body = entry['original_text'].replace('\n', '')
    start = body.find(form['text'])
    if start < 0:
        raise ValueError('Form not attested in this entry: '+form['text'])
    # Repeated forms are legitimate. Select a unique surrounding passage, then
    # preserve all raw source spans, including OCR tokens in reordered columns.
    radius = 12
    while True:
        quote = body[max(0,start-radius):start+len(form['text'])+radius]
        if body.count(quote) == 1:
            break
        radius *= 2
    return {**form, 'evidence':{'surface':form['text'], 'citations':quote_evidence(entry,quote)}}


def apply_forms(entries, pid):
    by_id = {entry['id']:entry for entry in entries}
    with Path('data/editorial/modern-forms.tsv').open() as stream:
        for row in csv.reader((line for line in stream if not line.startswith('#')),delimiter='\t'):
            if len(row) != 4:
                raise ValueError('Invalid editorial form')
            key,reading,surface,conjugation = row
            if key.split('_')[0] not in ADAPTERS:
                raise ValueError('Form source has no supported adapter')
            if not key.startswith(pid+'_'):
                continue
            entry = by_id.get(key)
            if not entry or entry['reading'] != reading or entry['status'] != 'ai_draft':
                raise ValueError('Form does not belong to an explained entry: '+key)
            form = attested_form(entry,dict(text=surface,type='inflected',conjugation=conjugation))
            entry.setdefault('forms',[]).append(form)
    for draft in json.loads(Path('data/editorial/paradigm-forms.json').read_text()):
        if draft['entry_key'].split('_')[0] not in ADAPTERS:
            raise ValueError('Paradigm source has no supported adapter')
        if not draft['entry_key'].startswith(pid+'_'):
            continue
        entry = by_id.get(draft['entry_key'])
        if not entry or entry['reading'] != draft['reading'] or entry['status'] != 'ai_draft':
            raise ValueError('Paradigm lemma mismatch')
        entry.setdefault('forms',[]).extend(expand_paradigm(entry,draft))


def expand_paradigm(entry, draft):
    """Expand only explicitly transcribed endings, retaining the printed table."""
    tokens = draft['quote'].split('·')
    if draft['stem'] != entry['reading'][:-1] or tokens[0] not in (draft['stem'],entry['reading']):
        raise ValueError('Paradigm stem mismatch')
    citations = quote_evidence(entry,draft['quote'])
    forms = []
    for suffix in draft['endings']:
        if suffix not in tokens[1:] or not suffix or any(not 'ァ'<=c<='ヶ' for c in suffix):
            raise ValueError('Ending absent from printed paradigm')
        text = draft['stem']+''.join(chr(ord(c)-96) for c in suffix)
        if not 1<=len(text)<=32:
            raise ValueError('Paradigm form is too long')
        forms.append({'text':text,'type':'inflected','conjugation':draft['conjugation'],
            'evidence':{'surface':text,'stem':draft['stem'],'printed_ending':suffix,'citations':citations}})
    return forms


def passage_entries(pid, rows, manifest):
    """Explicitly bounded passages recover damaged OCR headings, never silently."""
    rowmap = {row['page']:row for row in rows}
    canvases = {int(c['label']):c for c in manifest['sequences'][0]['canvases']}
    result = []
    for draft in json.loads(Path('data/editorial/reader-passages.json').read_text()):
        if draft['source_id'] != pid:
            continue
        lines = coordinate_lines(rowmap[draft['page']],canvases[draft['page']],ADAPTERS[pid])
        starts = [i for i,line in enumerate(lines) if line['text']==draft['first_line']]
        ends = [i for i,line in enumerate(lines) if line['text']==draft['last_line']]
        if len(starts)!=1 or len(ends)!=1 or starts[0]>ends[0]:
            raise ValueError('Editorial passage boundaries changed: '+draft['reading'])
        selected = lines[starts[0]:ends[0]+1]
        entry = {k:draft[k] for k in ('source_id','page','headword','reading','part_of_speech')}
        entry.update(id=f"editorial:{pid}:{draft['page']}:{draft['reading']}",
            original_text='\n'.join(line['text'] for line in selected),
            citations=[c for line in selected for c in line['segments']],senses=[],
            status='ai_draft',ocr_status='uncorrected',parser_version=VERSION)
        apply_glosses([entry],[[entry['id'],entry['reading'],s['quote'],s['modern']] for s in draft['senses']])
        entry['forms'] = [attested_form(entry,form) for form in draft['forms']]
        result.append(entry)
    return result
