"""Compare validated LangExtract records against an archived page of earlier OCR.

Only unique, whole citations yield proposals. A mismatch needs an explicit
review of the exact OCR boxes. Database access requires --publish-checked.
"""
from collections import defaultdict
from pathlib import Path
import argparse
import json

from kokusho_etl.langextract.genkai_binding import printed_pos,printed_reading,image_spellings,load_catalog,record_match_key
from kokusho_etl.langextract.genkai_reconciliation import (
    legacy_ranges, partition_member, reviewed_overlap, review_spec, interval_review,
)
from kokusho_etl.langextract.importer import prepare_import
from kokusho_etl.storage import digest,canonical


def archived(old):
    if isinstance(old,dict):
        if any(v['sha']!=digest(canonical(v['detail'])) or v['detail']['id']!=k for k,v in old.items()):
            raise ValueError('Archived OCR snapshot has changed')
        old=[v['detail'] for v in old.values()]
    if len({o['id'] for o in old})!=len(old):
        raise ValueError('Duplicate previous identity')
    return old


def reviewed_boxes(previous,current,ref,decision):
    """Account for each changed range before proposing a revised citation."""
    if not previous & current or previous==current:
        raise ValueError('Expected a partial citation overlap')
    additions=current-previous
    removals=previous-current
    margin=[]
    added=[]
    seen=set()
    for fragment in decision['boxes']:
        box=fragment['box']
        if type(box) is not int or not 0<=box<len(ref['ocr_regions']):
            raise ValueError('Unknown OCR box')
        a,b,*rect=ref['ocr_regions'][box]
        span=(a,b)
        if (span in seen or fragment['quote']!=ref['ocr'][a:b]
                or not fragment['note'].strip() or fragment['xyxy']!=rect):
            raise ValueError('Changed or duplicate OCR box')
        seen.add(span)
        if box in ref['excluded'] and span in removals:
            margin.append(fragment)
        elif box not in ref['excluded'] and span in additions:
            added.append(fragment)
        else:
            raise ValueError('Cannot remove body text or include a margin')
    if seen!=additions|removals:
        raise ValueError('Incomplete box review')
    change=dict(box_review=decision['boxes'])
    if margin:
        change.update(margin=margin,additional_boxes=added)
    else:
        change['additional_ocr_fragments']=[[a,b,ref['ocr'][a:b]] for a,b in sorted(additions)]
    return change


def supplemental_match(page,slot,record,keys):
    """A separate inspected column can correct an OCR ID, never claim an index ID."""
    if not slot.get('supplement') or slot['hold'] or not slot['index_id'].startswith(f"NDL:992954:{page}:"):
        return None
    match=record_match_key(record)
    if (not match or match[0]!=page or keys.get(match) or not record['fields'].get('definition')
            or {k:[v['text'] for v in vs] for k,vs in record['fields'].items() if vs}!=slot['expected_fields']):
        return None
    return match


def propose(snapshot,old,decisions=None):
    old=archived(old)
    page,=snapshot['pages']
    profile=snapshot['parameters']['profile']
    if profile['dictionary']!='genkai' or 'lineage' not in page:
        raise ValueError('Expected an inspected Genkai image spread')
    ref=page['lineage']
    keys=defaultdict(set)
    for e in load_catalog(profile)['entries']:
        if e['page']==page['page']:
            for head in image_spellings(e,ref['image_sha256']):
                keys[e['page'],printed_reading(e,ref['image_sha256']),head,printed_pos(e,ref['image_sha256'])].add(e['key'])
    spec=dict(source_id='992954',page=page['page'],image_sha256=ref['image_sha256'])
    if decisions is not None and any(decisions.get(k)!=v for k,v in spec.items()):
        raise ValueError('Box review belongs to another image')
    reviews=(decisions or {}).get('reviews',{})
    holds=review_spec(page['page']).get('holds',{})
    slots={(s['start'],s['end']):s for s in ref['slots']}
    records={}
    supplements={}
    for record in snapshot['records']:
        span,=record['source_segments']
        slot=slots[span['char_start'],span['char_end']]
        key=slot['index_id']
        if (slot['hold'] or slot['ocr_ranges']!=span['ocr_ranges'] or
                record['raw_text']!=page['raw_text'][slot['start']:slot['end']] or key in records):
            raise ValueError('Invalid image interval')
        if key in holds:
            continue
        if slot.get('supplement'):
            match=supplemental_match(page['page'],slot,record,keys)
            if not match:
                continue
            supplements[key]=match
            records[key]=record
        elif keys[record_match_key(record)]=={key}:
            records[key]=record
    ranges={o['id']:legacy_ranges(o,ref,spec) for o in old}
    occupied={o['headword_index']['entry_id']:o['id'] for o in old if 'headword_index' in o and o['senses']}
    checks={}
    pending=[]
    for o in old:
        previous=ranges[o['id']]
        if not previous or 'header_binding' in o.get('headword_index',{}):
            pending.append(dict(id=o['id'],reason='protected_or_unverified'))
            continue
        overlaps={}
        for slot in ref['slots']:
            current={(r['char_start'],r['char_end']) for r in slot['ocr_ranges']}
            if current & previous:
                overlaps[slot['index_id']]=current
        if len(overlaps)==1:
            key,current=next(iter(overlaps.items()))
            if key in supplements:
                _,reading,head,pos=supplements[key]
                if ('headword_index' in o or o.get('forms') or o.get('reading')!=reading
                        or o.get('part_of_speech')!=pos.split('・')[0] or o['headword'] not in (reading,head)):
                    pending.append(dict(id=o['id'],reason='supplement_identity_mismatch',overlaps=[key]))
                    continue
            review=reviews.get(key)
            if ((current==previous or review) and key in records and
                    occupied.get(key,o['id'])==o['id'] and
                    o.get('headword_index',{}).get('entry_id',key)==key and
                    not any(p and any(a<d and c<b for a,b in p for c,d in current)
                            for k,p in ranges.items() if k!=o['id'])):
                record=records[key]
                changes={}
                if review:
                    if (review['previous_id']!=o['id'] or review['previous_sha256']!=digest(canonical(o))
                            or review['quote_sha256']!=digest(record['raw_text'].encode())):
                        raise ValueError('Citation changed since box review')
                    changes=reviewed_boxes(previous,current,ref,review)
                checks[key]=dict(previous_id=o['id'],previous_sha256=digest(canonical(o)),
                    headword=record['fields']['headword'][0]['text'],
                    quote_sha256=digest(record['raw_text'].encode()),**changes)
                continue
        pending.append(dict(id=o['id'],reason='review_required',overlaps=list(overlaps)))
    return dict(**spec,status='proposal_only',checks=checks,pending=pending)


def audit_preview(snapshot,old,preview):
    """Check all changes to historical URLs before publishing a spread."""
    page,=snapshot['pages']
    if (preview['run_id']!=snapshot['parameters']['run_id'] or preview['import_id']!=snapshot['id']
            or preview['database_written'] or preview['status']!='publication_planned_only'
            or preview['new_entries'] or preview['review_status']!='provisional'):
        raise ValueError('Expected a matching index-only publication preview')
    errors={e['source_entry_key'] for e in preview['errors']}
    accepted=[r for r in snapshot['records'] if r['source_entry_key'] not in errors]
    ids=preview['entry_ids']
    if (len(errors)!=len(preview['errors']) or len(accepted)+len(errors)!=len(snapshot['records'])
            or len(accepted)!=preview['entries'] or len(set(ids))!=len(accepted) or len(ids)!=len(accepted)):
        raise ValueError('Unaccounted publication outcomes')
    slots={(s['start'],s['end']):s for s in page['lineage']['slots']}
    selected={}
    for record,new in zip(accepted,ids,strict=True):
        span,=record['source_segments']
        slot=slots[span['char_start'],span['char_end']]
        if slot['hold'] or slot['index_id'] in selected:
            raise ValueError('Held or repeated destination')
        selected[slot['index_id']]=new,record
    previous={o['id']:o for o in archived(old)}
    redirects=preview.get('redirects',{})
    changes={}
    spec=interval_review(page)
    if spec.get('columns') and 'parent_interval' not in page['lineage']:
        from kokusho_etl.langextract.genkai_reflow import checked_columns
        pins=checked_columns(page,spec,previous,{k:r for k,(_,r) in selected.items()})
        for key,pin in pins.items():
            if 'previous_id' not in pin:
                continue
            prior=pin['previous_id']
            if 'headword_index' in previous[prior] and selected[key][0]!=prior:
                raise ValueError('Unexpected change to indexed column owner')
            changes[prior]=[selected[key][0]]
    for group in spec.get('ordered_quartets', {}).values():
        keys = {p['index_id'] for p in group['parts']} | {group['intervening']['index_id']}
        if len(keys) != 5 or not keys <= selected.keys():
            raise ValueError('Incomplete quartet or missing intermediate heading')
    for group in spec.get('ordered_triples', {}).values():
        keys = {p['index_id'] for p in group['parts']}
        if len(keys) != 3 or not keys <= selected.keys():
            raise ValueError('Incomplete adjacent triple')
    for group in [*spec.get('ordered_pairs',{}).values(),*spec.get('transfers',[])]:
        keys=set(group['keys'] if 'keys' in group else [p['index_id'] for p in group['parts']])
        if len(keys)!=2 or (keys & selected.keys() and not keys<=selected.keys()):
            raise ValueError('Incomplete adjacent pair')
    from kokusho_etl.langextract.genkai_misbindings import check_group, parts
    for group in spec.get('misbindings', []):
        keys = {p['index_id'] for p in parts(group)}
        if not keys & selected.keys():
            continue
        if not check_group(page, spec, group, previous, {k:r for k,(_,r) in selected.items()}):
            raise ValueError('Missing or invalid evidence for OCR reassignment')
        prior = group['previous_id']
        if prior in changes or selected[group['assigned']['index_id']][0] != prior:
            raise ValueError('Index identity changed during OCR reassignment')
        changes[prior] = [prior]
        if 'displaced_tail' in group or 'whole_donor' in group:
            pin = group['whole_donor'] if 'whole_donor' in group else group['displaced_tail']['donor']
            donor = pin['previous_id']
            if donor in changes:
                raise ValueError('Repeated OCR donor')
            changes[donor] = [prior]
        if 'neighbor' in group:
            neighbor = group['neighbor']
            if neighbor['previous_id'] in changes:
                raise ValueError('Repeated OCR donor')
            changes[neighbor['previous_id']] = [selected[neighbor['part']['index_id']][0]]
    for key,check in spec.get('checks',{}).items():
        if key not in selected:
            continue
        new,record=selected[key]
        prior=check['previous_id']
        if key.startswith('NDL:') and prior!=new:
            raise ValueError('Supplement must preserve its OCR identity')
        if (prior in changes or prior not in previous or
                not reviewed_overlap(previous[prior],record,{'key':key},page)):
            raise ValueError('Previous OCR source does not match '+key)
        changes[prior]=[new]
    splits=Path('config/extraction')/f"genkai-{page['page']}-partitions.json"
    groups=json.loads(splits.read_bytes())['groups'] if splits.exists() else {}
    for prior,group in groups.items():
        keys=[p['index_id'] for p in group['parts']]
        if not selected.keys() & set(keys):
            continue
        if prior in changes or prior not in previous or not set(keys)<=selected.keys():
            raise ValueError('Incomplete split '+prior)
        for key in keys:
            if not partition_member(previous[prior],selected[key][1],{'key':key},page):
                raise ValueError('Previous OCR source does not cover '+key)
        changes[prior]=[selected[k][0] for k in keys]
    expected={old:targets[0] for old,targets in changes.items() if old!=targets[0]}
    if expected!=redirects:
        raise ValueError('Redirects differ from inspected OCR decisions')
    return dict(page=page['page'],status='preview_checked',entries=len(selected),
                corrected_ids=len(changes)-len(expected),redirects=len(expected),
                splits={k:v for k,v in changes.items() if len(v)>1},holds=len(errors))


def publish_checked(snapshot,old):
    """Preview, verify migrations, then require the same plan under the publication lock."""
    from kokusho_etl.langextract.importer import import_run
    from kokusho_etl.langextract.runtime import ROOT
    run=snapshot['parameters']['run_id']
    reports=[json.loads(p.read_bytes()) for p in (ROOT/run/'publication').glob('*.json')]
    published=[r for r in reports if r['status']=='published' and not r.get('replayed')]
    if published:
        # A fresh preview cannot see the OCR rows already archived on the first run.
        release,=published
        preview,=[r for r in reports if r['status']=='publication_planned_only'
                  and r.get('preview_sha256')==release.get('preview_sha256')]
    else:
        preview=import_run(run,publish=True,dry_run=True)
    audit_preview(snapshot,old,preview)
    if not preview['entries'] or not preview.get('preview_sha256'):
        raise ValueError('Missing entries or fingerprint for checked publication')
    return import_run(run,publish=True,expect_preview=preview['preview_sha256'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('run')
    parser.add_argument('snapshot',type=Path)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--review-boxes',type=Path,help='Include explicitly inspected box changes in proposal only')
    mode.add_argument('--preview',type=Path,help='Check a dry-run publication against the inspected OCR decisions')
    mode.add_argument('--publish-checked',action='store_true',help='Preview and publish only after verifying every migration')
    args=parser.parse_args()
    snapshot=prepare_import(args.run)
    old=json.loads(args.snapshot.read_bytes())
    if args.publish_checked:
        output=publish_checked(snapshot,old)
    elif args.preview:
        output=audit_preview(snapshot,old,json.loads(args.preview.read_bytes()))
    else:
        output=propose(snapshot,old,json.loads(args.review_boxes.read_bytes()) if args.review_boxes else None)
    print(json.dumps(output,ensure_ascii=False,indent=2))
