"""Append a verified continuation to the final published Genkai sense."""
import json
from pathlib import Path

from ..storage import canonical, digest
from .genkai_continuation import READINGS
from .importer import PRE_CONTINUATION_IMPORTER, prepare_import
from .publication import extraction_metadata


def binding(page):
    draft = json.loads(Path(f'data/editorial/genkai-continuation-{page}.json').read_bytes())
    review = json.loads(READINGS.read_bytes())[str(page)]
    pin = review['opening_publication']
    if (draft['status'] != 'ai_draft' or draft['page'] != page or not draft['modern'].strip()
            or draft['index_id'] != review['index_id'] or draft['entry_id'] != pin['entry_id']
            or draft['original'] != review['transcription'] or not review['join_verified']):
        raise ValueError('Unverified continuation draft')
    snapshot = prepare_import(draft['run_id'])
    record, = snapshot['records']
    # These releases have their own receipts outside the normal LX publication
    # directory. Reproduce the exact original import ID before replaying one.
    path = Path(f'docs/evidence/genkai-{page}-extension.json')
    if path.is_file():
        receipt = json.loads(path.read_bytes())
        if (receipt['status'] != 'verified' or receipt['run_id'] != draft['run_id']
                or receipt['record_sha256'] != record['record_sha256']
                or receipt['draft_sha256'] != digest(canonical(draft))):
            raise ValueError('Changed extension receipt')
        if receipt['import_id'] != snapshot['id']:
            original = dict(snapshot['parameters'], importer_sha256=PRE_CONTINUATION_IMPORTER)
            if digest(canonical(original)) != receipt['import_id']:
                raise ValueError('Changed extension import')
            snapshot = dict(snapshot, id=receipt['import_id'], parameters=original)
    first, last = record['image_reference']['parts']
    if (snapshot['errors'] or snapshot['uncovered'] or record['record_sha256'] != draft['record_sha256']
            or record['image_reference']['index_id'] != draft['index_id']
            or [first['page'], last['page']] != [page-1, page]
            or last['text'] != draft['original'] or last['image_sha256'] != pin['next_image_sha256']
            or last['ocr'] != pin['next_ocr'] or [r['box'] for r in last['ocr_ranges']] != pin['next_boxes']):
        raise ValueError('Joined inference does not match the pinned scans')
    return draft, pin, snapshot


def extend(detail, draft, pin, snapshot):
    """Preserve the first citation's original spread offsets, not joined-window offsets."""
    m = detail['machine_extraction']
    *unchanged, prior = detail['senses']
    citation, = prior['citations']
    record, = snapshot['records']
    joined = extraction_metadata(record, snapshot)
    first, last = joined['citations']
    fields = {v['name']: [i['text'] for i in v['values']] for v in m['fields']}
    other = {v['name']: [i['text'] for i in v['values']] for v in joined['fields']}
    *preceding, definition = other.pop('definition')
    *originals, original = fields.pop('definition')
    if (digest(canonical(detail)) != draft['previous_detail_sha256']
            or detail['publication_status'] != 'provisional' or 'image_continuation' in detail
            or detail['id'] != pin['entry_id'] or m['run_id'] != pin['run_id']
            or m['record_sha256'] != pin['record_sha256']
            or m['index_binding']['entry_id'] != draft['index_id']
            or detail['headword_index']['entry_id'] != draft['index_id']
            or prior['modernization_status'] != 'ai_draft' or prior['review_status'] != 'provisional'
            or preceding != originals or originals != [s['definition_original'] for s in unchanged]
            or any([c['quote'] for c in s['citations']] != [s['definition_original']] for s in unchanged)
            or fields != other or first['quote'] != m['raw_text']
            or first['ocr_ranges'] != m['citations'][0]['ocr_ranges']
            or citation['quote'] != original or prior['definition_original'] != original
            or citation['page'] != first['page'] or last['quote'] != draft['original']
            or definition != original + last['quote'] or joined['raw_text'] != m['raw_text'] + last['quote']):
        raise ValueError('The continuation must extend exactly one unchanged published sense')
    sense = dict(prior, definition_original=definition,
                 definition_modern=prior['definition_modern'] + draft['modern'],
                 citations=[citation, last])
    audit = dict(extraction=joined, draft_sha256=digest(canonical(draft)), page=draft['page'])
    return dict(detail, senses=[*unchanged, sense], image_continuation=audit)


def verify_extension(detail):
    """Validate both readings and return the exact prior state for the opening-run checks."""
    if 'image_continuation' not in detail:
        return detail
    draft, pin, snapshot = binding(detail['image_continuation']['page'])
    *unchanged, sense = detail['senses']
    first, _ = sense['citations']
    opening = dict(sense, definition_original=first['quote'], citations=[first],
                   definition_modern=sense['definition_modern'].removesuffix(draft['modern']))
    base = dict(detail, senses=[*unchanged, opening])
    del base['image_continuation']
    if extend(base, draft, pin, snapshot) != detail:
        raise ValueError('Changed continuation or provenance')
    return base
