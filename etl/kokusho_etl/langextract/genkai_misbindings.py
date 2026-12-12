"""Repair a wrong OCR-to-index link only with complete, pinned image evidence."""
from ..storage import canonical, digest
from .genkai_reconciliation import checked_additions, legacy_ranges, review_spec


def parts(group):
    """Only independently extracted entries may become publication targets."""
    result = [group['assigned']]
    if 'held_source' not in group:
        result.append(group['actual'])
    if 'neighbor' in group:
        result.append(group['neighbor']['part'])
    return result


def held_ranges(page, group):
    """A misfiled OCR citation may belong entirely to a held adjacent entry.

    Require the original box set and a pinned reason. No text from that
    interval can serve as the replacement definition.
    """
    pin = group['actual']
    left, right = pin['index_id'], group['assigned']['index_id']
    slots = {s['index_id']: s for s in page['lineage']['slots']}
    if ('neighbor' in group or left not in slots or right not in slots
            or list(slots).index(left)+1 != list(slots).index(right)):
        return None
    s, target = slots[left], slots[right]
    quote = page['raw_text'][s['start']:s['end']]
    if (not s['hold'] or group['held_source'] != s['hold'] or target['hold']
            or s['end'] > target['start'] or s['reading'] != target['reading']
            or s['headword'] == target['headword'] or s['headword'] != pin['headword']
            or s['ocr_boxes'] != pin['boxes'] or set(pin['boxes']) & set(target['ocr_boxes'])
            or digest(quote.encode()) != pin['quote_sha256']):
        return None
    ranges = {(r['char_start'], r['char_end']) for r in s['ocr_ranges']}
    if ranges != {tuple(page['lineage']['ocr_regions'][b][:2]) for b in pin['boxes']}:
        return None
    return ranges


def check_group(page, spec, group, previous, records):
    """Verify the former assignment, its true source, and any adjacent ruby."""
    ref = page.get('lineage', {})
    if (spec['status'] != 'ai_unreviewed' or spec['source_id'] != '992954'
            or spec['page'] != page['page'] or not group['note']
            or spec['image_sha256'] != ref.get('image_sha256')):
        return False
    slots = {s['index_id']: s for s in ref['slots']}
    if len(slots) != len(ref['slots']):
        return False
    ranges = []
    for pin in parts(group):
        key = pin['index_id']
        slot = slots.get(key)
        r = records.get(key)
        if (not slot or slot['hold'] or not r or not r['fields'].get('definition')
                or len(r['source_segments']) != 1 or pin['boxes'] != slot['ocr_boxes']
                or pin['headword'] != r['fields']['headword'][0]['text']
                or pin['quote_sha256'] != digest(r['raw_text'].encode())
                or r['raw_text'] != page['raw_text'][slot['start']:slot['end']]):
            return False
        span, = r['source_segments']
        if (span.get('evidence_kind') != 'image_transcription_unreviewed'
                or (span['source_id'], span['page']) != (spec['source_id'], spec['page'])
                or (span['char_start'], span['char_end']) != (slot['start'], slot['end'])
                or span.get('ocr_ranges') != slot['ocr_ranges']):
            return False
        current = {(v['char_start'], v['char_end']) for v in span['ocr_ranges']}
        if (not current or any(current & prior for prior in ranges)
                or current != {tuple(ref['ocr_regions'][b][:2]) for b in pin['boxes']}):
            return False
        ranges.append(current)

    def covered(pin, current, moved):
        old = previous.get(pin['previous_id'])
        if not old or digest(canonical(old)) != pin['previous_sha256']:
            return False
        before = legacy_ranges(old, ref, spec)
        added = checked_additions(pin, ref, current)
        return bool(before and added is not None and current - added
                    and not before & added and before == (current - added) | moved)

    if 'held_source' in group:
        source = held_ranges(page, group)
        if not source or group['actual']['index_id'] in records or source & ranges[0]:
            return False
    else:
        source = ranges[1]
    if not covered(group, source, set()):
        return False
    index = previous[group['previous_id']].get('headword_index', {})
    if index.get('entry_id') != group['assigned']['index_id'] or 'header_binding' in index:
        return False
    if 'neighbor' in group:
        neighbor = group['neighbor']
        moved = checked_additions({'additional_boxes': [neighbor['moved']]}, ref, ranges[0])
        if (not moved or not covered(neighbor, ranges[2], moved)
                or 'headword_index' in previous[neighbor['previous_id']]
                or list(slots).index(neighbor['part']['index_id']) + 1 != list(slots).index(index['entry_id'])):
            return False
    return True


def plan_repairs(plan, records, existing, snapshot, catalog):
    """Run the normal reciprocal checks with only inspected stale links detached."""
    def normal(rows):
        return plan(records, rows, snapshot, catalog)

    if len(snapshot['pages']) != 1:
        return normal(existing)
    page, = snapshot['pages']
    spec = review_spec(page['page'])
    if not spec.get('misbindings') or 'lineage' not in page:
        return normal(existing)
    previous = {o['id']: o for o in existing}
    # The slot is a physical anchor, not authority to publish. The normal
    # plan below must independently assign the same record to that index.
    slots = {(s['start'], s['end']): s['index_id'] for s in page['lineage']['slots']}
    unique = {}
    for r in records:
        if len(r['source_segments']) == 1:
            span, = r['source_segments']
            key = slots.get((span['char_start'], span['char_end']))
            if key:
                unique[key] = None if key in unique else r
    groups = [g for g in spec['misbindings'] if check_group(page, spec, g, previous, unique)]

    def enforce_complete(items, errors):
        selected = {i['detail']['headword_index']['entry_id']: i for i in items}
        for group in spec['misbindings']:
            keys = {p['index_id'] for p in parts(group)}
            if not selected.keys() & keys:
                continue
            primary = selected.get(group['assigned']['index_id'])
            if (not keys <= selected.keys() or not primary
                    or primary['detail']['machine_extraction'].get('image_correction', {}).get('misbinding') != group):
                raise ValueError('Incomplete Genkai OCR reassignment')
        return items, errors

    if not groups:
        return enforce_complete(*normal(existing))
    detach = {g['previous_id'] for g in groups}
    donors = {g['neighbor']['previous_id'] for g in groups if 'neighbor' in g}
    wanted = [p['index_id'] for g in groups for p in parts(g)]
    claimed = wanted + [g['actual']['index_id'] for g in groups if 'held_source' in g]
    if (len(set(claimed)) != len(claimed) or len(detach | donors) != len(claimed) - len(groups)
            or set(claimed) & spec['checks'].keys()):
        raise ValueError('Overlapping Genkai correction decisions')
    rows = [dict(o, senses=[]) if o['id'] in detach else o for o in existing if o['id'] not in donors]
    items, errors = normal(rows)
    by_key = {i['detail']['headword_index']['entry_id']: i for i in items}
    for key in wanted:
        item = by_key.get(key)
        if (not item or not item['added_senses'] or item['record'] != unique[key]
                or 'redirect' in item or 'partition' in item
                or previous[item['detail']['id']].get('machine_extraction')):
            # Discard the entire tentative plan, including any redirected IDs.
            return enforce_complete(*normal(existing))
    for g in groups:
        def attach(pin, source):
            item = by_key[pin['index_id']]
            audit = {**pin, 'previous_id': source['previous_id'], 'previous_sha256': source['previous_sha256'],
                     'misbinding': g, 'review_status': spec['status'], 'audit_sha256': digest(canonical(spec))}
            item['detail']['machine_extraction']['image_correction'] = audit
            return item, audit

        item, _ = attach(g['assigned'], g)
        d = item['detail']
        if d['id'] != g['previous_id']:
            raise ValueError('Changed legacy index identity')
        d['machine_extraction'].update(previous_ocr_senses=previous[d['id']]['senses'],
                                       previous_ocr_text=d['original_text'])
        d['original_text'] = item['record']['raw_text']
        if 'neighbor' in g:
            donor, audit = attach(g['neighbor']['part'], g['neighbor'])
            donor['redirect'] = audit
    return enforce_complete(items, errors)
