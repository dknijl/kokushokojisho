"""Correct a separately printed entry absent from the NINJAL list, preserving its OCR ID."""
from ..storage import canonical,digest
from .genkai_binding import record_match_key
from .genkai_reconciliation import reviewed_overlap,review_spec


def bind_supplement(record,page,slot,existing,snapshot,catalog):
    from .publication import public_detail,extracted_senses,ocr_intersects
    key=slot['index_id']
    n=page['page']
    match=record_match_key(record)
    spec=review_spec(n)
    check=spec.get('checks',{}).get(key)
    if (not key.startswith(f'NDL:992954:{n}:') or slot['hold'] or not check or not match
            or match[0]!=n or not record['fields'].get('definition')
            or record['raw_text']!=page['raw_text'][slot['start']:slot['end']]
            or {k:[v['text'] for v in vs] for k,vs in record['fields'].items() if vs}!=slot['expected_fields']
            or any((e['page'],e['reading'],h,e['part_of_speech'])==match
                   for e in catalog['entries'] for h in e['headwords'])):
        return None
    texts={n:page['lineage']['ocr']}
    targets=[d for d in existing if ocr_intersects(d,record,texts,'992954')]
    if len(targets)!=1:
        return None
    old,=targets
    if (old['id']!=check['previous_id'] or 'headword_index' in old or old.get('reading')!=match[1]
            or old.get('publication_status')!='provisional'):
        return None
    prior=old.get('machine_extraction')
    if prior:
        audit=prior.get('image_correction',{})
        if (prior['record_sha256']!=record['record_sha256'] or
                prior['source_entry_key']!=record['source_entry_key'] or
                audit.get('supplement')!=key or audit.get('audit_sha256')!=digest(canonical(spec))):
            return None
        return dict(record=record,detail=old,bound=True,added_senses=False)
    audit=reviewed_overlap(old,record,{'key':key},page)
    if (not audit or old['forms'] or old['part_of_speech']!=match[3].split('・')[0]
            or old['headword'] not in (match[1],match[2])):
        return None
    detail=public_detail(record,snapshot,old)
    detail['machine_extraction'].update(previous_ocr_text=old['original_text'],
        previous_ocr_senses=old['senses'],previous_ocr_headword=old['headword'],
        previous_ocr_pos=old['part_of_speech'],image_correction=dict(audit,supplement=key))
    detail.update(headword=match[2],part_of_speech=match[3],original_text=record['raw_text'],
                  senses=extracted_senses(record,page['source']))
    return dict(record=record,detail=detail,bound=True,added_senses=True,image_correction=True)
