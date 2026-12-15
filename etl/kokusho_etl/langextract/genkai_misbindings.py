"""Repair a wrong OCR-to-index link only with complete, pinned image evidence."""
from ..storage import canonical, digest
from .genkai_reconciliation import checked_additions, legacy_ranges, review_spec


def parts(group):
    """Only independently extracted entries may become publication targets."""
    result = [group['assigned']]
    if 'held_source' not in group:
        result.append(group['actual'])
    result.extend(group.get('following', []))
    if 'neighbor' in group:
        result.append(group['neighbor']['part'])
    if 'displaced_tail' in group:
        result.append(group['displaced_tail']['part'])
    if group.get('assigned_last'):
        result.reverse()
    return result


def held_ranges(page, group):
    """A misfiled OCR citation may belong entirely to a held adjacent entry.

    Require the original box set and a pinned reason. No text from that
    interval can serve as the replacement definition.
    """
    pin = group['actual']
    source, assigned = pin['index_id'], group['assigned']['index_id']
    after = group.get('held_after', False)
    if type(after) is not bool:
        return None
    left, right = (assigned, source) if after else (source, assigned)
    slots = {s['index_id']: s for s in page['lineage']['slots']}
    if ('neighbor' in group or left not in slots or right not in slots
            or list(slots).index(left)+1 != list(slots).index(right)):
        return None
    s, target = slots[source], slots[assigned]
    quote = page['raw_text'][s['start']:s['end']]
    if (not s['hold'] or group['held_source'] != s['hold'] or target['hold']
            or slots[left]['end'] > slots[right]['start'] or not s['reading']
            or s['reading'] != target['reading']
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
    if (len(slots) != len(ref['slots']) or
            ('misfiled_pair' in group and not group.get('indexed_split')) or
            ('following' in group and not group.get('indexed_split'))):
        return False
    if group.get('assigned_last'):
        # Homographs may have been bound to the later printed entry.
        # Keep all evidence in page order and preserve the historical ID.
        if (not group.get('indexed_split') or len(parts(group)) != 2
                or 'neighbor' in group or 'held_source' in group or 'following' in group):
            return False
        left, right = (slots.get(pin['index_id']) for pin in parts(group))
        if not left or not right or not left['reading'] or left['reading'] != right['reading']:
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
        if group.get('held_after'):
            assigned = group['assigned']
            if (not assigned.get('record_sha256') or assigned['record_sha256'] !=
                    records[assigned['index_id']].get('record_sha256')):
                return False
    else:
        source = ranges[1]
    if 'whole_donor' in group:
        # The だ entry inherited 駄 on 366. On 394 the kana-only ちそ
        # inherited 地租. Its own OCR omitted the シソ ruby on 紫蘇.
        # Keep the two independently checked box sets in assignment order.
        layouts = {
            366: [('GENKAI:021508', list(range(15,20))), ('GENKAI:021509', list(range(20,27)))],
            394: [('GENKAI:023446', [169,170,171,167,168]), ('GENKAI:023445', [163,164,165,166])],
        }
        donor = group['whole_donor']
        ruby = [167,168] if page['page'] == 394 else []
        if (set(group) != {'assigned','actual','previous_id','previous_sha256','whole_donor','note'}
                or set(donor) != ({'previous_id','previous_sha256'} | ({'additional_boxes'} if ruby else set()))
                or [b['box'] for b in donor.get('additional_boxes', [])] != ruby
                or [(p['index_id'],p['boxes']) for p in parts(group)] != layouts.get(page['page'])
                or any(not p.get('record_sha256') or p['record_sha256'] != records[p['index_id']].get('record_sha256')
                       for p in parts(group))
                or not covered(donor, ranges[0], set())
                or 'headword_index' in previous[donor['previous_id']]):
            return False
    if 'displaced_tail' in group:
        # Scan 280: 寒 was filed as the following さむし. Its OCR also
        # swallowed the final ス of 三種神噐 in the opposite leaf.
        tail = group['displaced_tail']
        pins = parts(group)
        if (page['page'] != 280 or len(ranges) != 3
                or any(k in group for k in ('held_source','neighbor','indexed_split','additional_boxes','margin'))
                or [p['index_id'] for p in pins] != ['GENKAI:015385','GENKAI:015384','GENKAI:015412']
                or [p['headword'] for p in pins] != ['さむし','寒','三種神噐']
                or any(not p.get('record_sha256') or p['record_sha256'] != records[p['index_id']].get('record_sha256')
                       for p in pins)
                or tail['moved']['box'] != pins[2]['boxes'][-1] or tail['moved']['box'] != 266
                or not records[pins[2]['index_id']]['raw_text'].endswith('御璽トス。')):
            return False
        moved = checked_additions({'additional_boxes':[tail['moved']]}, ref, ranges[2])
        donor = tail['donor']
        if (not moved or len(moved) != 1 or [b['box'] for b in donor.get('additional_boxes',[])] != [122]
                or not covered(donor, ranges[0], set())
                or 'headword_index' in previous[donor['previous_id']]):
            return False
        source = source | moved
    if group.get('indexed_split'):
        # One OCR row was indexed under one head. Each consecutive
        # slot must own original OCR evidence and a distinct prediction.
        if 'neighbor' in group or 'held_source' in group:
            return False
        pins = parts(group)
        keys = [pin['index_id'] for pin in pins]
        start = list(slots).index(keys[0])
        # On scan 232, the kana-only fabric name けふ acquired the entire
        # OCR of 今日 (けふ) and 烟 (けぶ). The first column contributes no
        # old citation. Require all three predictions, and prove that the
        # old intervals are exactly the last two, less inspected ruby.
        cited = ranges
        if 'misfiled_pair' in group:
            if (group['misfiled_pair'] is not True or page['page'] != 232
                    or keys != ['GENKAI:011880', 'GENKAI:011881', 'GENKAI:011882']
                    or [slots[k]['headword'] for k in keys] != ['けふ', '今日', '烟']
                    or 'margin' in group or group.get('assigned_last')
                    or slots[keys[0]]['reading'] != slots[keys[1]]['reading']
                    or len({slots[k]['category'] for k in keys}) != 1):
                return False
            cited = ranges[1:]
        combined = set().union(*cited)
        extra = checked_additions(group, ref, combined)
        if (list(slots)[start:start+len(keys)] != keys
                or any(slots[a]['end'] > slots[b]['start'] for a,b in zip(keys, keys[1:]))
                or any(not p.get('record_sha256') or p['record_sha256'] != records[p['index_id']].get('record_sha256')
                       for p in pins)
                or extra is None or any(not r - extra for r in cited)):
            return False
        source = combined
    margin = set()
    if 'margin' in group:
        # Some old citations (e.g. かしづき on scan 165) also contain
        # the running head outside the rule. Never discard a body span.
        # Non-split links can cite a different entry in full, plus page furniture.
        if not group.get('indexed_split'):
            pins = parts(group)
            layouts = {
                # ちん (沈香) inherited 陣 and a running head.
                (396, '1059135379042511763'): (
                    'be2f865620a41a9a8bf931f04ca91d92c0cc030ce933248b9770c5871806e695',
                    [('GENKAI:023591', [115,116,117]), ('GENKAI:023590', [108,109,111,112,113,114])],
                    [110]),
                # とんび inherited 鳶合羽 across tiers. Both provider offsets
                # for the duplicated 羅紗製 column belong to the latter.
                (440, '32879506813817733'): (
                    '5a46ec1395131280cb01cca0f1653e80b7b21ceed05773766e6529fc4de5577e',
                    [('GENKAI:026589', [250,251,252,249]), ('GENKAI:026590', [253,254,255,399,258])],
                    [256,257]),
            }
            evidence = (spec['image_sha256'], [(p['index_id'], p['boxes']) for p in pins],
                        [m['box'] for m in group['margin']])
            if (layouts.get((page['page'], group['previous_id'])) != evidence
                    or set(group) != {'assigned','actual','previous_id','previous_sha256','margin','note'}
                    or any(not p.get('record_sha256') or p['record_sha256'] != records[p['index_id']].get('record_sha256')
                           for p in pins)):
                return False
        if (not group['margin']
                or any(m['box'] not in ref['excluded'] for m in group['margin'])):
            return False
        old = previous.get(group['previous_id'])
        before = legacy_ranges(old, ref, spec) if old else None
        if not before:
            return False
        margin = checked_additions({'additional_boxes': group['margin']}, ref, before)
        if not margin or any(a < y and b > x for a,b in margin for x,y in source):
            return False
    if not covered(group, source, margin):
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
    spec = snapshot.get('split_review') or review_spec(page['page'])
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
    donor_pins = [g['neighbor'] for g in groups if 'neighbor' in g]
    donor_pins.extend(g['displaced_tail']['donor'] for g in groups if 'displaced_tail' in g)
    donor_pins.extend(g['whole_donor'] for g in groups if 'whole_donor' in g)
    donors = {p['previous_id'] for p in donor_pins}
    wanted = [p['index_id'] for g in groups for p in parts(g)]
    claimed = wanted + [g['actual']['index_id'] for g in groups if 'held_source' in g]
    if (len(set(claimed)) != len(claimed)
            or len(detach | donors) != len(groups) + len(donor_pins)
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
        if 'displaced_tail' in g or 'whole_donor' in g:
            donor = g['whole_donor'] if 'whole_donor' in g else g['displaced_tail']['donor']
            item['redirect'] = {**donor, 'misbinding': g,
                                'review_status': spec['status'], 'audit_sha256': digest(canonical(spec))}
        if 'neighbor' in g:
            donor, audit = attach(g['neighbor']['part'], g['neighbor'])
            donor['redirect'] = audit
    return enforce_complete(items, errors)
