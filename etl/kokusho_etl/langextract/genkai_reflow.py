"""Reconcile chains of misplaced columns across tiers in one inspected spread."""
from ..storage import canonical, digest
from .genkai_reconciliation import checked_additions, interval_review, legacy_ranges


def checked_columns(page, spec, previous, records):
    """Conserve the exact old body ranges, allowing only pinned moves and additions."""
    ref = page['lineage']
    if (spec['source_id'] != '992954' or spec['page'] != page['page']
            or spec['status'] != 'ai_unreviewed' or spec['image_sha256'] != ref['image_sha256']):
        raise ValueError('Column review belongs to another scan')
    slots = {s['index_id']: s for s in ref['slots']}
    pins = {}
    used = set()
    old_ranges = set()
    new_ranges = set()
    for group in spec['columns']:
        before, after = {}, {}
        for part in group['parts']:
            key = part['index_id']
            slot = slots[key]
            record = records.get(key)
            if (key in pins or key in spec['checks'] or slot['hold'] or not record
                    or record['record_sha256'] != part['record_sha256']
                    or not record['fields'].get('definition')
                    or part['headword'] != slot['headword']
                    or part['headword'] != record['fields']['headword'][0]['text']
                    or part['boxes'] != slot['ocr_boxes']
                    or record['raw_text'] != page['raw_text'][slot['start']:slot['end']]
                    or digest(record['raw_text'].encode()) != part['quote_sha256']):
                raise ValueError('Missing or changed column prediction: '+key)
            span, = record['source_segments']
            if (span['source_id'] != spec['source_id'] or span['page'] != spec['page']
                    or span['evidence_kind'] != 'image_transcription_unreviewed'
                    or (span['char_start'], span['char_end']) != (slot['start'], slot['end'])
                    or span['ocr_ranges'] != slot['ocr_ranges']):
                raise ValueError('Column citation does not match the image')
            current = {(r['char_start'], r['char_end']) for r in slot['ocr_ranges']}
            if (not current or current != {tuple(ref['ocr_regions'][b][:2]) for b in part['boxes']}
                    or set(part['boxes']).intersection(ref['excluded']) or current & new_ranges):
                raise ValueError('Overlapping or unverified body columns')
            new_ranges.update(current)
            pins[key] = part
            prior = part.get('previous_id')
            original = set()
            displaced = 'displaced_reading' in part
            if displaced:
                # An indexed homophone may have inherited another column in
                # its entirety. Require the old opening to move to its real
                # owner and pin every box of the replacement independently.
                recipient = slots.get(part['displaced_reading'])
                if (not prior or not recipient or not slot['reading']
                        or slot['reading'] != recipient['reading']
                        or slot['headword'] == recipient['headword']
                        or part.get('margin') or not any(
                            m['keys'] == [key, recipient['index_id']]
                            and m['box'] == recipient['ocr_boxes'][0] for m in group['moves'])):
                    raise ValueError('Unverified displaced reading')
            if prior is not None:
                if prior not in previous:
                    raise ValueError('Missing prior column owner')
                old = previous[prior]
                index = old.get('headword_index', {})
                original = legacy_ranges(old, ref, spec)
                if (prior in used or not original or original & old_ranges
                        or index.get('entry_id', key) != key or 'header_binding' in index
                        or digest(canonical(old)) != part['previous_sha256']
                        or (displaced and (not index or current & original))
                        or (not displaced and not current & original)):
                    raise ValueError('Unverified prior column owner')
                used.add(prior)
                old_ranges.update(original)
            margins = part.get('margin', [])
            removed = checked_additions({'additional_boxes': margins}, ref, original)
            extras = checked_additions(part, ref, current)
            if (removed is None or any(b['box'] not in ref['excluded'] for b in margins)
                    or extras is None or extras & original or (current == extras) != displaced):
                raise ValueError('Invalid column margin or addition')
            before[key] = original - removed
            after[key] = current - extras

        participants = set()
        for move in group['moves']:
            source, target = move['keys']
            if source not in before or target not in after:
                raise ValueError('Unknown OCR column owner')
            moved = checked_additions({'additional_boxes': [move]}, ref, before[source])
            if source == target or not moved or not moved <= after[target]:
                raise ValueError('Misplaced column has no matching recipient')
            participants.update((source, target))
            before[source] -= moved
            before[target] |= moved
        if participants != set(after) or before != after:
            raise ValueError('Incomplete column reassignment')
    return pins


def plan_columns(plan, records, existing, snapshot, catalog):
    """Normal reciprocal matching must accept every member before any ID moves."""
    if len(snapshot['pages']) != 1 or 'lineage' not in snapshot['pages'][0]:
        return plan(records, existing, snapshot, catalog)
    page, = snapshot['pages']
    spec = interval_review(page)
    if not spec.get('columns') or 'parent_interval' in page['lineage']:
        return plan(records, existing, snapshot, catalog)
    previous = {row['id']: row for row in existing}
    by_hash = {r['record_sha256']: r for r in records}
    parts = [p for g in spec['columns'] for p in g['parts']]
    targets = {p['index_id']: by_hash.get(p['record_sha256']) for p in parts}
    pinned = digest(canonical(spec))
    # Replays have already archived the non-indexed rows. Never detach again.
    published = {row['headword_index']['entry_id']: row['machine_extraction']
                 for row in existing if 'headword_index' in row and row.get('machine_extraction')}
    if published.keys() & targets.keys():
        for part in parts:
            key = part['index_id']
            correction = published.get(key, {}).get('image_correction', {})
            if (not targets[key] or correction.get('audit_sha256') != pinned or correction.get('column') != part
                    or published[key]['record_sha256'] != part['record_sha256']):
                raise ValueError('Partial or changed column replay')
        items, errors = plan(records, existing, snapshot, catalog)
        if not targets.keys() <= {i['detail']['headword_index']['entry_id'] for i in items}:
            raise ValueError('Incomplete column replay')
        return items, errors
    pins = checked_columns(page, spec, previous, targets)
    owners = {p['previous_id'] for p in pins.values() if 'previous_id' in p}
    rows = [row if row['id'] not in owners else dict(row, senses=[]) for row in existing
            if row['id'] not in owners or 'headword_index' in row]
    items, errors = plan(records, rows, snapshot, catalog)
    selected = {i['detail']['headword_index']['entry_id']: i for i in items}
    for key, part in pins.items():
        item = selected.get(key)
        if (not item or item['record'] != targets[key] or not item['added_senses']
                or 'redirect' in item or 'partition' in item):
            raise ValueError('Incomplete column publication: '+key)
        detail = item['detail']
        machine = detail['machine_extraction']
        audit = dict(column=part, audit_sha256=pinned, review_status=spec['status'],
                     quote_sha256=part['quote_sha256'], headword=part['headword'])
        machine['image_correction'] = audit
        if 'previous_id' not in part:
            continue
        old = previous[part['previous_id']]
        audit.update(previous_id=old['id'], previous_sha256=part['previous_sha256'])
        if 'headword_index' in old:
            if detail['id'] != old['id']:
                raise ValueError('Column reassignment changed indexed ID')
            machine['previous_ocr_senses'] = old['senses']
        else:
            item['redirect'] = audit
    return items, errors
