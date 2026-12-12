"""Structural and evidence validation independent of extraction heuristics."""
import json
from importlib.resources import files
from jsonschema import Draft202012Validator

SCHEMA = json.loads(files('kokusho_etl').joinpath('candidate.schema.json').read_text())


def validate_span(span, pages):
    page = pages.get(span['page_key'])
    if page is None or span['end'] <= span['start'] or page['raw_text'][span['start']:span['end']] != span['quote']:
        raise ValueError('Evidence span does not match immutable OCR text')
    if span['bbox']:
        x, y, w, h = span['bbox']
        if w <= 0 or h <= 0 or x + w > page['width'] or y + h > page['height']:
            raise ValueError('Evidence bounding box outside source image')


def validate_candidate(candidate, pages, approved=False):
    Draft202012Validator(SCHEMA).validate(candidate)
    if '\n'.join(s['quote'] for s in candidate['segments']) != candidate['original_text']:
        raise ValueError('Original text must be the exact joined source segments')
    for span in candidate['segments']:
        validate_span(span, pages)
    for sense in candidate['senses']:
        for span in sense['evidence']:
            validate_span(span, pages)
        evidence_text = '\n'.join(s['quote'] for s in sense['evidence'])
        if sense['definition_original'] not in evidence_text:
            raise ValueError('Source definition is absent from its evidence')
        if approved and not sense['definition_modern'].strip():
            raise ValueError('Approved senses require a reviewed modern explanation')
    for form in candidate['forms']:
        validate_span(form['evidence'], pages)
    if approved and (candidate['requires_review'] or not candidate['boundary_complete'] or candidate['ocr_status'] != 'human_verified'):
        raise ValueError('Approval requires complete boundaries and human verification')
