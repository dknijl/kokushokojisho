"""Resolve only explicitly inspected adjacent homographs on a complete Genkai spread."""
from collections import defaultdict

from ..storage import digest
from .genkai_reconciliation import review_spec


def separate_columns(pair, audit, lineage):
    """Check right-to-left order even when narrow side readings touch the next column."""
    right, left = pair
    if 'touching_edges' not in audit and right['xyxy'][0] > left['xyxy'][2]:
        return True
    columns = audit.get('body_boxes', [])
    ruby = audit.get('ruby_boxes', [])
    regions = lineage.get('ocr_regions', [])
    if 'touching_edges' in audit:
        # Genkai 136: the OCR pads the two 縁 columns into the gutter.
        # Require one inspected pair of body boxes, separated axes and
        # disjoint horizontal bounds for every other combination.
        edges = audit['touching_edges']
        ids = right['ocr_boxes'] + left['ocr_boxes']
        if (len(edges) != 2 or len(set(ids)) != len(ids)
                or any(not 0 <= i < len(regions) for i in ids)):
            return False
        contacts = [(a,b) for a in right['ocr_boxes'] for b in left['ocr_boxes']
                    if regions[a][2] <= regions[b][4]]
        if contacts != [tuple(pin['box'] for pin in edges)]:
            return False
        for pin in edges:
            start,end,*rect = regions[pin['box']]
            if (pin['xyxy'] != rect or not pin['note'] or
                    pin['quote'] != lineage['ocr'][start:end]):
                return False
        x,y,u,v = edges[0]['xyxy']
        a,b,c,d = edges[1]['xyxy']
        return (0 <= c-x <= 2 and min(u-x,c-a) >= 40
                and min(v,d)-max(y,b) >= 200)
    if 'next_tier' in audit:
        continuation=audit['next_tier']
        ids=left['ocr_boxes']
        cut=len(ids)-len(continuation)
        if (not continuation or cut<=0 or ids[cut:]!=continuation or not right['ocr_boxes']
                or any(not 0<=j<len(regions) for j in ids+right['ocr_boxes'])):
            return False
        start=[regions[j][2:] for j in ids[:cut]]
        end=[regions[j][2:] for j in continuation]
        # The second homograph starts to the left of the first and
        # wraps from the last column to the right edge of the next tier.
        adjacent=[regions[j][2:] for j in right['ocr_boxes']]
        return (max((a+c)/2 for a,b,c,d in start)<min(a for a,b,c,d in adjacent)
                and max(c for a,b,c,d in start)<min((a+c)/2 for a,b,c,d in adjacent)
                and max(d for a,b,c,d in start)<min(b for a,b,c,d in end)
                and min(a for a,b,c,d in end)>right['xyxy'][2])
    # A two-column gloss can finish beside the next entry's small reading.
    # Detach that one inspected annotation only for the geometry test.
    if 'left_ruby' in audit or 'trailing_left_ruby' in audit:
        trailing = 'trailing_left_ruby' in audit
        pin = audit['trailing_left_ruby' if trailing else 'left_ruby']
        box = pin['box']
        if (not pin['note'] or not left['ocr_boxes'] or box != left['ocr_boxes'][-1 if trailing else 0]
                or not right['ocr_boxes'] or len(left['ocr_boxes']) < 2
                or any(not 0 <= b < len(regions) for s in pair for b in s['ocr_boxes'])):
            return False
        a,b,x,y,u,v = regions[box]
        ids = left['ocr_boxes'][:-1] if trailing else left['ocr_boxes'][1:]
        body = [regions[j][2:] for j in ids]
        edge = min(regions[j][2] for j in right['ocr_boxes'])
        if trailing:
            # Scan 140: the ruby beside 刻 lies entirely below the shorter
            # right-hand 押切 and alongside the final box of the left one.
            l,t,r,bottom = body[-1]
            aligned = (max(regions[j][5] for j in right['ocr_boxes']) < y
                       and t <= y < v <= bottom and l+r < 2*x < 2*edge
                       and x+u < min(regions[j][2]+regions[j][4] for j in right['ocr_boxes']))
        else:
            aligned = x+u < 2*edge
        return (pin['xyxy'] == [x,y,u,v] and lineage['ocr'][a:b] == pin['quote']
                and max(c for _,_,c,_ in body) < edge < u
                and aligned and 0 < u-x < min(c-a for a,_,c,_ in body)
                and any(a+c < 2*x and max(b,y) < min(d,v) for a,b,c,d in body))
    if len(columns) != 2 or len(ruby) != 2:
        return False
    centers = []
    for slot, body, annotation in zip(pair, columns, ruby, strict=True):
        # This exception applies only to two inspected single-column entries.
        if (not body or [annotation, *body] != slot['ocr_boxes']
                or any(not 0 <= b < len(regions) for b in slot['ocr_boxes'])):
            return False
        rects = [regions[b][2:] for b in body]
        x, y, u, v = regions[annotation][2:]
        if (u-x >= min(c-a for a,_,c,_ in rects)
                or not any(a+c < x+u and max(b,y) < min(d,v) for a,b,c,d in rects)
                or max(a for a,_,_,_ in rects) >= min(c for _,_,c,_ in rects)):
            return False
        centers.append([(a+c)/2 for a,_,c,_ in rects])
    # Every body center must lie entirely outside the opposite body column.
    return (min(centers[0]) > max(regions[b][4] for b in columns[1])
            and max(centers[1]) < min(regions[b][2] for b in columns[0]))


def ordered_pairs(records, candidates, pages, entries):
    """Require both distinct LX quotes, matching boxes, TSV order and an image pin."""
    grouped = defaultdict(list)
    for record in records:
        keys = candidates[record['source_entry_key']]
        if len(keys) == 2:
            grouped[tuple(keys)].append(record)
    pairs = {}
    for keys, group in grouped.items():
        if len(group) != 2:
            continue
        first, second = (entries[k] for k in keys)
        n = first['page']
        page = pages.get(n, {})
        lineage = page.get('lineage', {})
        slots = lineage.get('slots', [])
        spec = review_spec(n)
        audit = spec.get('ordered_pairs', {}).get(keys[0])
        if (not audit or spec.get('source_id') != '992954' or spec.get('page') != n
                or spec.get('status') != 'ai_unreviewed' or not audit.get('note')
                or not lineage.get('image_sha256') or spec.get('image_sha256') != lineage['image_sha256']
                or second['page'] != n or first['row']['底本所在'] != second['row']['底本所在']
                or [s.get('index_id') for s in slots if not s.get('supplement')] !=
                   [e['key'] for e in entries.values() if e['page'] == n]):
            continue
        i = next(j for j, s in enumerate(slots) if s['index_id'] == keys[0])
        pair = slots[i:i+2]
        # prepare_section separates distinct inference passages by two newlines.
        if (tuple(s['index_id'] for s in pair) != keys or pair[0]['end'] > pair[1]['start']
                or page['raw_text'][pair[0]['end']:pair[1]['start']] not in ('','\n\n')
                or pair[0]['category'] != pair[1]['category'] or not separate_columns(pair, audit, lineage)
                or set(pair[0]['ocr_boxes']) & set(pair[1]['ocr_boxes'])):
            continue
        if any(len(r['source_segments']) != 1 for r in group):
            continue
        group.sort(key=lambda r:r['source_segments'][0]['char_start'])
        if group[0]['raw_text'] == group[1]['raw_text']:
            continue
        evidence = []
        for slot, record in zip(pair, group, strict=True):
            span, = record['source_segments']
            a, b = slot['start'], slot['end']
            if (slot['hold'] or span['page'] != n or span['source_id'] != '992954'
                    or span.get('evidence_kind') != 'image_transcription_unreviewed'
                    or (span['char_start'], span['char_end']) != (a,b)
                    or span.get('ocr_ranges') != slot['ocr_ranges']
                    or record['raw_text'] != page['raw_text'][a:b]
                    or [v['text'] for v in record['fields'].get('definition', [])] != slot['definition']):
                break
            evidence.append(dict(index_id=slot['index_id'], boxes=slot['ocr_boxes'],
                                 quote_sha256=digest(record['raw_text'].encode())))
        if len(evidence) != 2 or evidence != audit['parts']:
            continue
        if 'single_donor' in audit:
            donor = audit['single_donor']
            checks = spec['checks']
            if ([k for k in keys if k in checks] != [donor['index_id']]
                    or checks[donor['index_id']]['previous_id'] != donor['previous_id']):
                continue
        for key, record in zip(keys, group, strict=True):
            candidates[record['source_entry_key']] = [key]
            pairs[key] = audit
    return pairs


def complete_pairs(items, pairs, hold):
    present = {item['detail']['headword_index']['entry_id']:item for item in items}
    result = []
    for item in items:
        key = item['detail']['headword_index']['entry_id']
        if key in pairs:
            members = [present.get(p['index_id']) for p in pairs[key]['parts']]
            moves = [m['redirect'] for m in members if m and 'redirect' in m]
            if 'single_donor' in pairs[key]:
                # The second column can have no legacy OCR entry at all.
                expected = pairs[key]['single_donor']
                moved = [dict(index_id=m['detail']['headword_index']['entry_id'],
                              previous_id=m['redirect']['previous_id'])
                         for m in members if m and 'redirect' in m]
                valid = moved == [expected] or (not moves and all(
                    m and m['detail'].get('machine_extraction', {}).get('index_binding', {}).get(
                        'ordered_pair') == pairs[key] for m in members))
            else:
                valid = not moves or (len({m['previous_id'] for m in moves}) == 2
                                      and len({m['audit_sha256'] for m in moves}) == 1)
                if any('disjoint_homonyms' in move for move in moves):
                    valid = valid and all(
                        move.get('disjoint_homonyms') == [other['previous_id']]
                        for move, other in zip(moves, reversed(moves)))
            if None in members or not valid:
                hold(item['record'], 'incomplete_ordered_pair')
                continue
        result.append(item)
    return result
