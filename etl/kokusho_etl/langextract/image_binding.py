"""Apply an image audit to one complete group of interleaved OCR entries."""
import json
from pathlib import Path

from ..storage import canonical, digest


def audit_for(snapshot):
    profile = snapshot['parameters']['profile']
    if profile.get('version') != 'jirin-continuous-3':
        return None
    audit = json.loads(Path('config/extraction/jirin-52-bindings.json').read_bytes())
    if audit['run_id'] != snapshot['parameters']['run_id']:
        return None
    if digest(Path('data/processed/jirin-863016/53.jpg').read_bytes()) != audit['additional_image']['sha256']:
        raise ValueError('Adjacent running title image changed')
    return audit


def apply_audit(records, existing, snapshot, audit):
    """Keep public identities. A changed source, old edit or missing partner stops the group."""
    from .publication import public_detail, extracted_senses, reading_key, ocr_intersects
    page, = snapshot['pages']
    texts = {page['page']:page['lineage']['ocr']}
    by_sha = {r['record_sha256']: r for r in records}
    by_id = {d['id']: d for d in existing}
    if (page['source_id'] != audit['source_id'] or page['page'] != audit['page']
            or set(by_sha) != {a['record_sha256'] for a in audit['items']}
            or len(records) != len(audit['items'])):
        raise ValueError('Incomplete image correction group')
    expected = {a['previous_id'] for a in audit['items'] if a['previous_id']}
    if expected.intersection(by_id) and not expected.issubset(by_id):
        raise ValueError('Incomplete previous OCR group')
    changed = set()
    for item in audit['items']:
        key = item['previous_id']
        if key is None or key not in by_id:
            continue  # Also works in a fresh database without legacy OCR entries.
        old = by_id[key]
        record = by_sha[item['record_sha256']]
        if old.get('machine_extraction',{}).get('record_sha256') == item['record_sha256']:
            continue
        fields = record['fields']
        if (key in changed or digest(canonical(old)) != item['previous_sha256']
                or digest(canonical({k:v for k,v in record.items() if k!='record_sha256'})) != item['record_sha256']
                or 'machine_extraction' in old or old['publication_status']!='provisional'
                or old['forms'] or old['examples']
                or any(s['definition_modern'] or s['review_status']!='provisional' for s in old['senses'])
                or not fields['definition'] or fields['headword'][0]['text'] != item['headword']
                or old['reading'] != reading_key(fields['reading'][0]['text'],'jirin')
                or old['part_of_speech'] != fields['part_of_speech'][0]['text']
                or not ocr_intersects(old,record,texts,page['source_id'])):
            raise ValueError('Image correction differs from audited OCR entry '+key)
        d = public_detail(record,snapshot,old)
        d['machine_extraction'].update(previous_ocr_senses=old['senses'],
            previous_ocr_text=old['original_text'],previous_ocr_headword=old['headword'],
            image_correction={**item,'audit_sha256':digest(canonical(audit)), 'review_status':'ai_unreviewed'})
        d.update(headword=item['headword'],original_text=record['raw_text'],
                 senses=extracted_senses(record,page['source']))
        by_id[key]=d
        changed.add(key)
    return list(by_id.values()),changed
