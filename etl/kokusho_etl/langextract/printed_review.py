"""Compare already extracted entries with independent image observations.

Checks are restricted to the imaged page and derivative. No expected value
is substituted into a candidate. A subset of checks is not a page census.
"""
from copy import deepcopy
import json
from pathlib import Path

from ..storage import digest, canonical
from .printed_layout import provider_ranges

REVIEWS = Path('config/extraction/printed-reviews')


def observations(page):
    path = REVIEWS / f"{page['source_id']}-{page['page']}.json"
    if not path.exists():
        return []
    data = json.loads(path.read_bytes())
    if (data['image_sha256'] != page['printed_layout']['image_sha256'] or
            data['ordered_sha256'] != page['input_sha256'] or
            data['source_id'] != page['source_id'] or data['page'] != page['page'] or
            data['review_status'] != 'ai_unreviewed'):
        raise ValueError('Print review does not match inspected page')
    end = 0
    for row in data['checks']:
        a = row['start']
        b = a + len(row['quote'])
        if a < end or not row['quote'] or page['raw_text'][a:b] != row['quote']:
            raise ValueError('Invalid print review interval')
        end = b
        provider_ranges(page,a,b)
        if not row.get('hold'):
            fields = row['fields']
            if ('〓' in row['quote'] or len(fields.get('headword',[])) != 1 or
                    not fields.get('definition') or not fields.get('reading') or
                    any(not isinstance(values,list) or not values or
                        any(not s or s not in row['quote'] for s in values) for values in fields.values())):
                raise ValueError('Invalid print review fields')
    return data['checks']


def inspect_entry(entry, page, row):
    if row is None:
        raise ValueError('printed_not_checked')
    if row.get('hold'):
        raise ValueError('printed_image_uncertain')
    if len(entry['source_segments']) != 1 or entry['raw_text'] != row['quote']:
        raise ValueError('printed_boundary_mismatch')
    actual = {k:[v['text'] for v in values] for k,values in entry['fields'].items() if values}
    if actual != row['fields']:
        raise ValueError('printed_field_mismatch')
    layout = page['printed_layout']
    for value in [entry, *[v for values in entry['fields'].values() for v in values]]:
        for span in value['source_segments']:
            a,b = span['char_start'],span['char_end']
            if (span['page_id'] != page['id'] or page['raw_text'][a:b] != value['raw_text' if value is entry else 'text']
                    or not span.get('image_region')):
                raise ValueError('printed_ocr_mismatch')
            span['ocr_ranges'] = provider_ranges(page,a,b)
            span['evidence_kind'] = 'ndl_ocr_reordered'
    entry['print_reference'] = dict(image_sha256=layout['image_sha256'],
        ordered_sha256=page['input_sha256'], ocr_sha256=layout['ocr_sha256'],
        check_sha256=digest(canonical(row)), review_status='ai_unreviewed',
        alignment=entry.get('alignment_method','langextract'))


def compare(pages, entries):
    index = {p['id']:p for p in pages}
    checks = {p['id']:{r['start']:r for r in observations(p)} for p in pages}
    accepted, held = [], []
    for candidate in entries:
        span = candidate['source_segments'][0]
        key = span['page_id']
        row = checks[key].get(span['char_start'])
        entry = deepcopy(candidate)
        try:
            inspect_entry(entry,index[key],row)
        except ValueError as error:
            held.append(dict(reason=str(error), candidate=candidate))
        else:
            accepted.append(entry)
    return accepted, held, checks
