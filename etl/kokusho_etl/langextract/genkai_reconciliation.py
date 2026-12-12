"""Reconcile only audited, whole OCR entries with existing NINJAL records."""
import json
from pathlib import Path
from psycopg.types.json import Jsonb

from ..storage import canonical, digest


def legacy_ranges(old,lineage,spec):
    if (old.get('publication_status')!='provisional' or not old.get('senses')
            or old.get('examples') or old.get('machine_extraction') or old.get('source_transcription')):
        return None
    regions=set()
    for sense in old['senses']:
        if (sense['review_status']!='provisional' or sense['ocr_status']!='uncorrected'
                or sense['definition_modern'] or sense.get('modernization_status')!='not_created'
                or not sense['citations']):
            return None
        for c in sense['citations']:
            a,b=c['span_start'],c['span_end']
            if (c['page']!=spec['page'] or c['source_id']!=spec['source_id']
                    or not 0<=a<b<=len(lineage['ocr']) or lineage['ocr'][a:b]!=c['quote']):
                return None
            regions.add((a,b))
    return regions


def review_spec(n):
    path=Path('config/extraction')/f'genkai-{n}-reconciliation.json'
    return json.loads(path.read_bytes()) if path.is_file() else {}


def checked_additions(audit,lineage,current):
    """Only the named small-print boxes may be absent from legacy citations."""
    extra=set()
    for fragment in audit.get('additional_boxes',[]):
        box=fragment['box']
        if not 0<=box<len(lineage['ocr_regions']) or not fragment['note']:
            return None
        a,b,*coords=lineage['ocr_regions'][box]
        if ((a,b) not in current or (a,b) in extra or fragment['xyxy']!=coords
                or lineage['ocr'][a:b]!=fragment['quote']):
            return None
        extra.add((a,b))
    return extra


def transferred_box(spec,lineage,key,old,regions,current):
    """Permit one pinned marginal box to move between two adjacent OCR records."""
    for move in spec.get('transfers',[]):
        left,right=move['keys']
        if key not in (left,right):
            continue
        ids=[s.get('index_id') for s in lineage['slots']]
        if ('headword_index' in old or not move['note'] or left not in ids or right not in ids
                or ids.index(right)!=ids.index(left)+1 or not 0<=move['box']<len(lineage['ocr_regions'])):
            return None
        a,b,*coords=lineage['ocr_regions'][move['box']]
        if coords!=move['xyxy'] or lineage['ocr'][a:b]!=move['quote']:
            return None
        extras=checked_additions(spec['checks'][key],lineage,current)
        if extras is None or extras&regions or (a,b) in extras:
            return None
        current=current-extras
        before,after=(regions,current) if key==left else (current,regions)
        if after and (a,b) not in after and before==after|{(a,b)}:
            return move
    return None


def reviewed_overlap(old, record, entry, page):
    """A correction must cover exactly the same NDL boxes as the previous OCR."""
    if not page or 'lineage' not in page or len(record['source_segments']) != 1:
        return None
    spec=review_spec(page['page'])
    check=spec.get('checks',{}).get(entry['key'])
    if not check or check['previous_id']!=old['id']:
        return None
    lineage=page['lineage']
    span=record['source_segments'][0]
    slot=next((s for s in lineage['slots'] if s.get('index_id')==entry['key']),None)
    if (not slot or slot['hold'] or (slot['start'],slot['end'])!=(span['char_start'],span['char_end'])
            or spec['source_id']!=span['source_id'] or spec['page']!=span['page']
            or span.get('evidence_kind')!='image_transcription_unreviewed'
            or spec['image_sha256']!=lineage['image_sha256']
            or spec['status']!='ai_unreviewed' or check['previous_sha256']!=digest(canonical(old))
            or check['headword']!=record['fields']['headword'][0]['text']
            or check['quote_sha256']!=digest(record['raw_text'].encode())
            or old.get('headword_index',{}).get('entry_id',entry['key'])!=entry['key']):
        return None
    regions=legacy_ranges(old,lineage,spec)
    current={(s['char_start'],s['char_end']) for s in span.get('ocr_ranges',[])}
    if current!={(s['char_start'],s['char_end']) for s in slot['ocr_ranges']}:
        return None
    audit={**check,'audit_sha256':digest(canonical(spec)),'review_status':spec['status']}
    # An OCR citation can include the running head beyond the printed rule.
    # Every body box must survive and only the inspected margin may disappear.
    if check.get('margin'):
        if (not regions or not current or check.get('additional_ocr_fragments')
                or any(f['box'] not in lineage['excluded'] for f in check['margin'])):
            return None
        removed=checked_additions({'additional_boxes':check['margin']},lineage,regions)
        additions=checked_additions(check,lineage,current)
        if (not removed or not regions-removed or additions is None or additions&regions
                or any(f['box'] in lineage['excluded'] for f in check.get('additional_boxes',[]))):
            return None
        return audit if regions-removed==current-additions else None
    if regions and regions!=current:
        move=transferred_box(spec,lineage,entry['key'],old,regions,current)
        if move:
            return {**audit,'transfer':move}
    # Include only explicitly checked OCR fragments (for example, a stray
    # kana beside a column). Every previous body box must still be present.
    if not regions or not regions<=current:
        return None
    extras=[[a,b,lineage['ocr'][a:b]] for a,b in sorted(current-regions)]
    if extras!=check.get('additional_ocr_fragments',[]):
        return None
    return audit


def finalize_transfers(items,hold):
    """A donor must be the recipient's only extra overlap. Archive both or neither."""
    by_key={i['detail']['headword_index']['entry_id']:i for i in items}
    if len(by_key)!=len(items):
        raise ValueError('Duplicate index identity in transfer plan')
    rejected=set()
    for key,item in by_key.items():
        audit=item.get('redirect',{})
        if 'transfer' not in audit:
            continue
        left,right=audit['transfer']['keys']
        donor=by_key.get(left,{}).get('redirect',{})
        recipient=by_key.get(right,{}).get('redirect',{})
        if (donor.get('transfer')!=audit['transfer'] or recipient.get('transfer')!=audit['transfer']
                or donor['audit_sha256']!=recipient['audit_sha256']
                or donor['previous_id']==recipient['previous_id']
                or by_key[right].get('overlaps')!=[donor['previous_id']]):
            rejected.add(key)
            hold(item['record'],'incomplete_ocr_transfer',[audit['previous_id']])
    return [item for key,item in by_key.items() if key not in rejected]


def partition_member(old,record,entry,page):
    """Check one part of a reviewed merge. A complete group is required below."""
    if not page or 'lineage' not in page or 'headword_index' in old:
        return None
    path=Path('config/extraction')/f"genkai-{page['page']}-partitions.json"
    if not path.is_file():
        return None
    spec=json.loads(path.read_bytes())
    group=spec['groups'].get(old['id'])
    if not group or len(record['source_segments'])!=1:
        return None
    lineage=page['lineage']
    span,=record['source_segments']
    if (spec['source_id']!=span['source_id'] or spec['page']!=span['page']
            or spec['image_sha256']!=lineage['image_sha256'] or spec['status']!='ai_unreviewed'
            or span.get('evidence_kind')!='image_transcription_unreviewed'
            or group['previous_sha256']!=digest(canonical(old)) or not group['note']):
        return None
    keys=[p['index_id'] for p in group['parts']]
    if not keys or len(set(keys))!=len(keys) or entry['key'] not in keys:
        return None
    slots=lineage['slots']
    positions=[i for i,s in enumerate(slots) if s.get('index_id') in keys]
    if (not positions or positions!=list(range(positions[0],positions[0]+len(keys)))
            or [slots[i]['index_id'] for i in positions]!=keys):
        return None
    ranges=set()
    original=legacy_ranges(old,lineage,spec)
    if not original:
        return None
    for part,i in zip(group['parts'],positions,strict=True):
        slot=slots[i]
        a,b=slot['start'],slot['end']
        if (slot['hold'] or slot['headword']!=part['headword']
                or digest(page['raw_text'][a:b].encode())!=part['quote_sha256']):
            return None
        if part['index_id']==entry['key'] and (
                (a,b)!=(span['char_start'],span['char_end']) or record['raw_text']!=page['raw_text'][a:b]
                or slot['ocr_ranges']!=span.get('ocr_ranges') or part['headword']!=record['fields']['headword'][0]['text']):
            return None
        if not any((r['char_start'],r['char_end']) in original for r in slot['ocr_ranges']):
            return None
        for r in slot['ocr_ranges']:
            lo,hi=r['char_start'],r['char_end']
            if any(lo<y and hi>x for x,y in ranges):
                return None
            ranges.add((lo,hi))
    extras=checked_additions(group,lineage,ranges)
    if extras is None or extras&original:
        return None
    for fragment in group.get('margin',[]):
        box=fragment['box']
        if box not in lineage['excluded']:
            return None
        a,b,*coords=lineage['ocr_regions'][box]
        if fragment['xyxy']!=coords or lineage['ocr'][a:b]!=fragment['quote']:
            return None
        ranges.add((a,b))
    if ranges!=original|extras:
        return None
    return dict(previous_id=old['id'],previous_sha256=group['previous_sha256'],parts=keys,
                note=group['note'],audit_sha256=digest(canonical(spec)),review_status=spec['status'])


def finalize_partitions(items,hold):
    """Never archive a merged record if any child was rejected or is absent."""
    groups={}
    for item in items:
        if 'partition' in item:
            groups.setdefault(item['partition']['previous_id'],[]).append(item)
    rejected=set()
    for old,members in groups.items():
        audit=members[0]['partition']
        children={i['detail']['headword_index']['entry_id']:i for i in members}
        if (len(children)!=len(members) or set(children)!=set(audit['parts'])
                or any(i['partition']!=audit for i in members)):
            for item in members:
                hold(item['record'],'incomplete_ocr_partition',[old])
                rejected.add(item['record']['source_entry_key'])
            continue
        targets=[{k:children[key]['detail'][k] for k in ('id','headword','reading','part_of_speech')}
                 for key in audit['parts']]
        audit={**audit,'targets':targets}
        children[audit['parts'][0]]['redirect']=audit
        for item in members:
            item.pop('partition')
            item['detail']['machine_extraction']['image_correction']=audit
    return [item for item in items if item['record']['source_entry_key'] not in rejected]


def move_legacy(conn,items):
    """Atomically move the old searchable row and its forms to the redirect archive."""
    for item in items:
        if 'redirect' not in item:
            continue
        audit=item['redirect']
        old,new=int(audit['previous_id']),int(item['detail']['id'])
        row=conn.execute("""SELECT e.detail,to_jsonb(d) AS document FROM published.entry_details e
          JOIN published.entry_documents d USING(lexeme_id) WHERE lexeme_id=%s FOR UPDATE""",(old,)).fetchone()
        if not row or digest(canonical(row['detail']))!=audit['previous_sha256'] or old==new:
            raise ValueError('Conflicting archived OCR identity')
        forms=conn.execute("""SELECT * FROM published.lookup_forms WHERE lexeme_id=%s
          ORDER BY surface,form_type,conjugation FOR UPDATE""",(old,)).fetchall()
        if ({(f['surface'],f['form_type']) for f in forms} !=
                {(row['detail'][k],k) for k in ('headword','reading')}
                or any(f['conjugation'] is not None or
                       f['provenance']!={'artifact_id':row['detail']['artifact_id']} for f in forms)):
            raise ValueError('Unexpected legacy lookup form')
        conn.execute("""INSERT INTO published.entry_redirects
          (previous_id,current_id,previous_detail,previous_document,previous_forms,audit)
          VALUES (%s,%s,%s,%s,%s,%s)""",(old,new,Jsonb(row['detail']),Jsonb(row['document']),Jsonb(forms),Jsonb(audit)))
        if conn.execute('DELETE FROM published.entry_documents WHERE lexeme_id=%s',(old,)).rowcount!=1:
            raise ValueError('Missing archived OCR document')
