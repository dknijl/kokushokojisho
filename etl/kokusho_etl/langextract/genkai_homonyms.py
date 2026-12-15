"""Resolve explicitly inspected homographs on a complete Genkai spread."""
from collections import defaultdict

from ..storage import digest
from .genkai_reconciliation import review_spec


def numbered_equivalent_heading(record, columns, entries, page):
    """Identify the first of two homographs when only its neighbour is held.

    Require both sets of numbered Chinese equivalents, including the ones
    at the end of the held column. No fuzzy matching of the uncertain text.
    """
    if len(columns) != 2:
        return None
    first, second = columns
    if first['hold'] or not second['hold']:
        return None
    ref = page['lineage']
    spec = review_spec(page['page'])
    audit = spec.get('numbered_equivalents', {}).get(first['index_id'])
    if (not audit or not audit.get('note') or spec.get('source_id') != '992954'
            or spec.get('status') != 'ai_unreviewed' or spec.get('page') != page['page']
            or spec.get('image_sha256') != ref['image_sha256']
            or audit.get('ocr_sha256') != ref['ocr_sha256']
            or audit.get('record_sha256') != record['record_sha256']
            or audit.get('hold') != second['hold'] or first['category'] != second['category']
            or page['raw_text'][first['end']:second['start']] != '\n\n'
            or [v['text'] for v in record['fields']['definition']] != first['definition']
            or len(audit.get('parts', [])) != 2):
        return None
    regions = ref['ocr_regions']
    right = regions[first['ocr_boxes'][0]][2:]
    left = regions[second['ocr_boxes'][0]][2:]
    if right[0] <= left[2] or min(right[3], left[3]) <= max(right[1], left[1]):
        return None
    for slot, other, pin in zip(columns, reversed(columns), audit['parts'], strict=True):
        row = entries[slot['index_id']]['row']
        text = page['raw_text'][slot['start']:slot['end']]
        if (pin['index_id'] != slot['index_id'] or pin['boxes'] != slot['ocr_boxes']
                or pin['quote_sha256'] != digest(text.encode())
                or not audit.get('location') or row['底本所在'] != audit['location']
                or slot['definition'] != slot['expected_fields']['definition']):
            return None
        labels = pin['equivalents']
        if (len(labels) < 2 or ';'.join(f'{term}({n})' for n, term in labels) != row['漢ノ通用字']
                or len({n for n, _ in labels}) != len(labels)):
            return None
        for n, term in labels:
            if (not term or type(n) is not int or not 1 <= n <= len(slot['definition'])
                    or not slot['definition'][n-1].endswith(term)
                    or any(s.endswith(term) for s in other['definition'])):
                return None
    return first


def final_homographs(record, keys, entries, pages):
    """The last of two identical headings continues on the next scan.

    The two extractions run separately. Require the complete opening layout
    in both cases, and never assign the truncated column by itself.
    """
    if len(keys) != 2:
        return None
    n = entries[keys[0]]['page']
    spec = review_spec(n)
    audit = spec.get('final_homographs')
    if not audit or not audit.get('note') or not pages.get(n, {}).get('lineage'):
        return None
    page = pages[n]
    joined = page['lineage'].get('joined')
    if joined:
        from .corpus import load_profile, source_pages
        from .image_page import prepare_section
        from .genkai_binding import verified_spelling_source
        from ..genkai_scans import next_spread
        if (joined.get('index_id') != keys[1] or next_spread(n) not in pages
                or not verified_spelling_source(record, entries[keys[1]], joined['headword'], pages)):
            return None
        profile = load_profile('genkai')
        _, (page,) = prepare_section(profile, source_pages(profile, [n]))
    ref = page['lineage']
    pair = ref.get('slots', [])[-2:]
    if (spec['page'] != n or spec['source_id'] != '992954' or spec['status'] != 'ai_unreviewed'
            or spec['image_sha256'] != ref['image_sha256'] or audit['ocr_sha256'] != ref['ocr_sha256']
            or [s['index_id'] for s in pair] != list(keys)
            or [k for k, e in entries.items() if e['page'] == n][-2:] != list(keys)
            or any(entries[k]['row']['底本所在'] != audit['location'] for k in keys)):
        return None
    first, last = pair
    if (first['hold'] or last['hold'] != '次コマへ続く'
            or first['category'] != last['category'] or last['category'] != '左頁下段'
            or first['end'] > last['start'] or last['end'] != len(page['raw_text'])
            or not audit['location'].endswith('c')):
        return None
    parts = []
    for s in pair:
        quote = page['raw_text'][s['start']:s['end']]
        parts.append(dict(index_id=s['index_id'], boxes=s['ocr_boxes'], quote_sha256=digest(quote.encode())))
    if (parts != audit['parts'] or parts[0]['quote_sha256'] == parts[1]['quote_sha256']
            or not pinned_columns(pair, audit, page)):
        return None
    if joined:
        start = joined['parts'][0]
        if (start['text'] != page['raw_text'][last['start']:] or start['ocr_ranges'] != last['ocr_ranges']
                or start['image_sha256'] != ref['image_sha256'] or start['ocr_sha256'] != ref['ocr_sha256']):
            return None
        return keys[1], audit
    if len(record['source_segments']) != 1:
        return None
    span, = record['source_segments']
    if (record['record_sha256'] != audit['first_record_sha256']
            or record['raw_text'] != page['raw_text'][first['start']:first['end']]
            or span['page_id'] != page['id'] or span.get('ocr_ranges') != first['ocr_ranges']
            or span.get('evidence_kind') != 'image_transcription_unreviewed'
            or (span['char_start'], span['char_end']) != (first['start'], first['end'])
            or [v['text'] for v in record['fields']['definition']] != first['definition']):
        return None
    return keys[0], audit


def matching_final_sibling(detail, audit):
    """A separately published sibling must retain its own pinned evidence."""
    machine = detail.get('machine_extraction', {})
    binding = machine.get('index_binding', {})
    key = detail['headword_index']['entry_id']
    if binding.get('entry_id') != key or binding.get('final_homographs') != audit:
        return False
    first, last = audit['parts']
    if key == first['index_id']:
        return (machine['record_sha256'] == audit['first_record_sha256']
                and digest(machine['raw_text'].encode()) == first['quote_sha256'])
    parts = machine.get('image_reference', {}).get('parts', [])
    return (key == last['index_id'] and len(parts) == 2
            and digest(parts[0]['text'].encode()) == last['quote_sha256']
            and [r['box'] for r in parts[0]['ocr_ranges']] == last['boxes']
            and machine['raw_text'] == ''.join(p['text'] for p in parts))


def padded_columns(right, left, pins, lineage):
    """The second 儀 has a ruby below the first 儀 and padded body boxes."""
    ids = right['ocr_boxes'] + left['ocr_boxes']
    regions = lineage['ocr_regions']
    if (len(right['ocr_boxes']) != 1 or len(left['ocr_boxes']) != 4
            or len(set(ids)) != 5 or [p['box'] for p in pins] != ids
            or any(not 0 <= i < len(regions) for i in ids)):
        return False
    for pin in pins:
        a, b, *rect = regions[pin['box']]
        if (pin['xyxy'] != rect or not pin['note'].strip()
                or pin['quote'] != lineage['ocr'][a:b]):
            return False
    first, second, ruby, middle, last = (p['xyxy'] for p in pins)
    body = [first, second, middle, last]
    for (x,y,u,v), (a,b,c,d) in zip(body, body[1:]):
        if not (a < x < u and a < c < u and min(v,d)>max(y,b)
                and 4*(c-x) <= min(u-x,c-a)):
            return False
    l,t,r,d = ruby
    return (second[1] < first[3] < t < d < second[3]
            and (second[0]+second[2])/2 < l < first[0] < second[2] < r < (first[0]+first[2])/2
            and 2*(r-l) < second[2]-second[0])


def parallel_glosses(right, left, pins, lineage):
    """Check the two 氣配 columns (197), including ruby and a wrapped example."""
    ids = right['ocr_boxes'] + left['ocr_boxes']
    regions = lineage['ocr_regions']
    if (len(right['ocr_boxes']) != 4 or len(left['ocr_boxes']) != 8
            or len(set(ids)) != 12 or [p['box'] for p in pins] != ids
            or any(not 0 <= i < len(regions) for i in ids)):
        return False
    for pin in pins:
        a, b, *rect = regions[pin['box']]
        if (rect != pin['xyxy'] or not pin['note'].strip()
                or lineage['ocr'][a:b] != pin['quote']):
            return False
    rects = [p['xyxy'] for p in pins]
    first, second = rects[:4], rects[4:8] + [rects[9]]
    for column in (first, second):
        if (max(x for x, _, _, _ in column) >= min(u for _, _, u, _ in column)
                or any(a[3] >= b[1] for a, b in zip(column, column[1:]))):
            return False
    # Padding can overlap at the edges, but never at a text axis.
    if (min((x+u)/2 for x, _, u, _ in first) <= max(u for _, _, u, _ in second)
            or max((x+u)/2 for x, _, u, _ in second) >= min(x for x, _, _, _ in first)
            or any(max(a[1], b[1]) >= min(a[3], b[3]) for a, b in zip(first, second))):
        return False
    example = rects[10]
    if (example[2] > min(x for x, _, _, _ in second)
            or not second[0][1] <= example[1] < example[3] < second[-1][1]
            or not pins[10]['quote'].endswith('」')):
        return False
    x, y, u, v = second[3]
    l, t, r, d = rects[8]
    if not (y <= t < d <= v and 0 < r-l < u-x
            and (x+u)/2 < l < u < r < (first[3][0]+first[3][2])/2):
        return False
    # The small バ sits to the left of the 氣 column.
    x, y, u, v = example
    l, t, r, d = rects[11]
    return y <= t < d <= v and 0 < r-l < u-x and l < x < r < (x+u)/2


def separate_columns(pair, audit, lineage):
    """Check right-to-left order even when narrow side readings touch the next column."""
    right, left = pair
    if 'facing_page' in audit:
        return facing_page_columns(right, left, audit['facing_page'], lineage)
    if 'adjacent_headers' in audit:
        # On 315 both 社 have separate kana starts. Only the second
        # heading touches the first column, including its short 祠 tail.
        pins = audit['adjacent_headers']
        regions = lineage['ocr_regions']
        ids = right['ocr_boxes'] + left['ocr_boxes']
        if (len(right['ocr_boxes']) != 3 or len(left['ocr_boxes']) != 3
                or len(set(ids)) != 6 or [p['box'] for p in pins] != ids
                or any(not 0 <= k < len(regions) for k in ids)):
            return False
        for pin in pins:
            start, end, *rect = regions[pin['box']]
            if pin['xyxy'] != rect or not pin['note'].strip() or pin['quote'] != lineage['ocr'][start:end]:
                return False
        first, gloss, tail, second, body, example = [p['xyxy'] for p in pins]
        return (abs(first[1] - second[1]) <= 5
                and first[3] < gloss[1] < gloss[3] < tail[1]
                and second[3] < body[1] and example[2] < second[0]
                and first[0] == gloss[0] == second[2]
                and 0 < second[2] - tail[0] <= 2 and body[2] < tail[0]
                and min(r[2] - r[0] for r in (first, gloss, tail, second, body, example)) >= 40)
    if 'parallel_glosses' in audit:
        return parallel_glosses(right, left, audit['parallel_glosses'], lineage)
    if 'padded_columns' in audit:
        return padded_columns(right, left, audit['padded_columns'], lineage)
    if 'gloss_ruby' in audit:
        return separate_gloss_ruby(right, left, audit['gloss_ruby'], lineage)
    if 'below_example' in audit:
        # 芝居 (305). カンナギ projects under the preceding example but
        # belongs to 巫女 in the origin note of the theatre entry.
        pins = audit['below_example']
        regions = lineage['ocr_regions']
        ids = right['ocr_boxes'] + left['ocr_boxes']
        # The second 尉 has separate kana, POS and framed annotation
        # before the 老翁 gloss. Its ruby lies below the first 尉's tail.
        officer = right.get('index_id') == 'GENKAI:018581' and left.get('index_id') == 'GENKAI:018582'
        negative = (right.get('index_id'), left.get('index_id')) == ('GENKAI:027603','GENKAI:027604')
        start_box = 3 if officer else 2 if negative else 1
        if (not right['ocr_boxes'] or len(left['ocr_boxes']) < start_box + 2
                or len(set(ids)) != len(ids) or any(not 0 <= i < len(regions) for i in ids)
                or [p['box'] for p in pins] != [right['ocr_boxes'][-1], *left['ocr_boxes'][start_box:start_box+2]]):
            return False
        for pin in pins:
            start, end, *rect = regions[pin['box']]
            if (pin['xyxy'] != rect or not pin['note'].strip()
                    or pin['quote'] != lineage['ocr'][start:end]):
                return False
        example, body, ruby = pins
        x, y, u, v = example['xyxy']
        a, b, c, d = body['xyxy']
        l, t, r, h = ruby['xyxy']
        if negative:
            # The right-hand example ends at リ」. The small ズ attached
            # to 不 in the next entry lies entirely below that last box.
            matches = (example['quote'] == 'リ' and body['quote'].startswith('不ノ變化')
                       and ruby['quote'] == 'ズ' and [p['box'] for p in pins] == [228,232,229]
                       and right['ocr_boxes'] == [225,226,227,228]
                       and left['ocr_boxes'] == [230,231,232,229,233])
        elif officer:
            matches = (example['quote'] == '使等ノ判官。' and body['quote'] == '(一)老翁ノ'
                       and ruby['quote'] == '(チャ' and [p['box'] for p in pins] == [166,171,167])
        else:
            matches = (example['quote'].endswith('」') and '巫女' in body['quote']
                       and ruby['quote'] == 'カンナギ')
        return (matches
                and y < v < t < h < d and b < t
                and (a+c)/2 < l < c < x < r < (x+u)/2
                and min(regions[i][2] for i in right['ocr_boxes']) == x
                and all(regions[i][4] < x for i in left['ocr_boxes'] if i != ruby['box']))
    if 'touching_edges' not in audit and right['xyxy'][0] > left['xyxy'][2]:
        return True
    columns = audit.get('body_boxes', [])
    ruby = audit.get('ruby_boxes', [])
    regions = lineage.get('ocr_regions', [])
    if 'inline_ruby' in audit:
        # The side reading on the left extends into
        # the padding of the preceding example, as does its wider gloss.
        pins = audit['inline_ruby']
        ids = right['ocr_boxes'] + left['ocr_boxes']
        # The second な on 445 has no kanji frame. Its ruby is ordered
        # after the gloss it annotates, unlike the framed 具足 on 210.
        kana_pair = (right.get('index_id'), left.get('index_id')) == (
            'GENKAI:026871', 'GENKAI:026872')
        if kana_pair and (lineage.get('image_sha256') !=
                          'ad923035422594332366f64439f373c4c809902ed3fe3ca9adf2e175f37c9306'
                          or right['ocr_boxes'] != [20,21,22,23,24]
                          or left['ocr_boxes'] != [26,27,28,25,29,30,31]):
            return False
        neighbors = [25,28] if kana_pair else left['ocr_boxes'][3:5]
        if (not right['ocr_boxes'] or len(left['ocr_boxes']) < 5
                or len(set(ids)) != len(ids) or any(not 0 <= i < len(regions) for i in ids)
                or [p['box'] for p in pins] != [right['ocr_boxes'][-1], *neighbors]):
            return False
        for pin in pins:
            start, end, *rect = regions[pin['box']]
            if (pin['xyxy'] != rect or not pin['note'].strip()
                    or pin['quote'] != lineage['ocr'][start:end]):
                return False
        tail, ruby, gloss = pins
        contacts = [(i,j) for i in right['ocr_boxes'] for j in left['ocr_boxes']
                    if regions[i][2] <= regions[j][4]]
        x,y,u,v = tail['xyxy']
        a,b,c,d = gloss['xyxy']
        l,t,r,h = ruby['xyxy']
        if kana_pair:
            return (contacts == [(24,28),(24,25)]
                    and tail['quote'].endswith('イザ結ビテー」')
                    and gloss['quote'].startswith('泛ク感情') and ruby['quote'] == '旨'
                    and (x,y,u,v,a,b,c,d,l,t,r,h) ==
                    (3401,426,3458,829,3339,521,3405,1224,3382,525,3414,579))
        return (contacts == [(tail['box'], ruby['box']), (tail['box'], gloss['box'])]
                and y < b <= t < h <= v < d and a < l < x < c < r < (x+u)/2
                and (a+c)/2 < l and c-x <= 4 and 0 < 2*(r-l) < min(u-x, c-a))
    if 'split_edge' in audit:
        # 釘貫 on scan 207. The last column of the fence entry touches
        # both the framed heading and the start of the crest definition.
        pins = audit['split_edge']
        ids = right['ocr_boxes'] + left['ocr_boxes']
        if (len(pins) != 3 or len(left['ocr_boxes']) < 3 or not right['ocr_boxes']
                or len(ids) != len(set(ids)) or any(not 0 <= i < len(regions) for i in ids)):
            return False
        tail, frame, gloss = [p['box'] for p in pins]
        contacts = [(i,j) for i in right['ocr_boxes'] for j in left['ocr_boxes']
                    if regions[i][2] <= regions[j][4]]
        if (tail != right['ocr_boxes'][-1] or [frame,gloss] != left['ocr_boxes'][1:3]
                or contacts != [(tail,frame),(tail,gloss)]):
            return False
        for pin in pins:
            start,end,*rect = regions[pin['box']]
            if (pin['xyxy'] != rect or not pin['note']
                    or pin['quote'] != lineage['ocr'][start:end]):
                return False
        x,y,u,v = pins[0]['xyxy']
        a,b,c,d = pins[1]['xyxy']
        l,t,r,h = pins[2]['xyxy']
        return (y < b < d < t < v < h and t-d <= 10 and min(u-x,c-a,r-l) >= 40
                and x == c and r == x+1 and abs(a-l) <= 3)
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
        # On 407 the short end of the Saturn example meets the calendar
        # heading at x=1582. The boxes share an edge, with no common area.
        if (right.get('index_id'), left.get('index_id')) == ('GENKAI:024313', 'GENKAI:024314'):
            return (contacts == [(220,221)] and right['ocr_boxes'] == list(range(209,221))
                    and left['ocr_boxes'] == list(range(221,230))
                    and (x,y,u,v,a,b,c,d) == (1582,484,1626,614,1521,455,1582,1268)
                    and lineage['ocr'][slice(*regions[219][:2])].endswith('「木星ノー」土')
                    and edges[0]['quote'] == '星ノー」'
                    and edges[1]['quote'].startswith('つき(と)用(一)一年十二分ノ一。'))
        # 名代 wraps into a one-character column. The next 代 starts
        # independently to its left, with six pixels of OCR padding.
        if (right.get('index_id'), left.get('index_id')) == ('GENKAI:021518', 'GENKAI:021519'):
            return (contacts == [(74,75)] and right['ocr_boxes'] == [68,67,69,70,71,72,73,74]
                    and left['ocr_boxes'] == [75,76]
                    and (x,y,u,v,a,b,c,d) == (3151,1292,3204,1354,3082,1259,3157,2068)
                    and edges[0]['quote'] == '代' and edges[1]['quote'].startswith('だい(名)代シロ。')
                    and lineage['ocr'][slice(*regions[73][:2])].endswith('人。名'))
        # 338: the final note of the ancient sense and the second 鈴蟲
        # heading have two pixels of padding in common. Both have separate
        # kana headings and distinct boxed gloss endings.
        if (right.get('index_id'), left.get('index_id')) == ('GENKAI:019389', 'GENKAI:019390'):
            return (contacts == [(92,95)] and right['ocr_boxes'] == list(range(85,94))
                    and left['ocr_boxes'] == list(range(94,100))
                    and (x,y,u,v,a,b,c,d) == (3083,1291,3141,1572,3021,1485,3085,2084)
                    and edges[0]['quote'] == '古、今、相反セリ)'
                    and edges[1]['quote'].startswith('鈴蟲蟲ノ名。古名、まつむし。')
                    and all(lineage['ocr'][slice(*regions[i][:2])] == label
                            for i, label in ((93, '金鐘兒'), (99, '金琵琶'))))
        # 336: the small デイタン beside 泥炭 reaches into the previous
        # example's padded box. The two すくも headings remain separate.
        if (right.get('index_id'), left.get('index_id')) == ('GENKAI:019278', 'GENKAI:019279'):
            return (contacts == [(68,69)] and right['ocr_boxes'] == [63,62,64,65,66,67,68]
                    and left['ocr_boxes'] == [70,69,71,72]
                    and (x,y,u,v,a,b,c,d) == (3626,1286,3682,1755,3600,1443,3640,1541)
                    and edges[0]['quote'].endswith('ー火ニ」') and edges[1]['quote'] == 'ダック'
                    and regions[72][2:] == [3557,1440,3615,1877])
        # On 329 the final 白沙 is below the adjacent framed 白洲.
        # The two horizontal projections meet at x=1083 only.
        if (right.get('index_id'), left.get('index_id')) == ('GENKAI:018884', 'GENKAI:018885'):
            return (contacts == [(291,294)] and right['ocr_boxes'][-1] == 291
                    and left['ocr_boxes'][:3] == [292,293,294]
                    and (x,y,u,v,a,b,c,d) == (1083,911,1144,1005,1033,571,1083,677))
        # The last example of 産 and the second 産 heading on scan 278
        # share three pixels of padding. Pin both columns and the boundary.
        if (c-x == 3 and edges[0]['box']==right['ocr_boxes'][-1]
                and edges[1]['box']==left['ocr_boxes'][0]
                and edges[0]['quote'].endswith('九州ノー」')
                and edges[1]['quote'].startswith('さん(名)〓(一)土地、')):
            return (x,y,u,v,a,b,c,d)==(1123,1255,1181,1794,1062,1225,1126,2049)
        # On 170 the right-hand かちん heading ends above the second
        # gloss. Their x projections touch, but the boxes are disjoint.
        if v < b and right['ocr_boxes'][0] == edges[0]['box'] and left['ocr_boxes'][-1] == edges[1]['box']:
            return 0 <= c-x <= 3 and min(u-x,c-a) >= 40 and x+u > a+c
        # The two かますご glosses on 179 have one pixel of OCR padding
        # in common. Only their final columns touch, at different heights.
        if (edges[0]['box'] == right['ocr_boxes'][-1] and edges[1]['box'] == left['ocr_boxes'][-1]
                and v-b < 200
                and min(len(s['ocr_boxes']) for s in pair) >= 3 and y < b < v < d):
            return (0 <= c-x <= 1 and min(u-x,c-a) >= 40 and min(v-y,d-b) >= 200
                    and v-b >= min(u-x,c-a)
                    and edges[0]['quote'].endswith('。') and edges[1]['quote'].endswith(')'))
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
        expected = [annotation, *body]
        # On scan 141 the example under the second おぞまし continues
        # one column to the left. Check its text and geometry separately.
        example = audit.get('example_column') if slot is left else None
        if example:
            expected.append(example['box'])
        if (not body or expected != slot['ocr_boxes']
                or any(not 0 <= b < len(regions) for b in slot['ocr_boxes'])):
            return False
        rects = [regions[b][2:] for b in body]
        if example:
            start, end, l, t, r, bottom = regions[example['box']]
            if (not example['note'] or example['xyxy'] != [l,t,r,bottom]
                    or lineage['ocr'][start:end] != example['quote']
                    or not example['quote'].endswith('」')
                    or r >= min(a for a,_,_,_ in rects)
                    or not rects[0][1] <= t < bottom <= rects[-1][3]
                    or bottom <= rects[-1][1]):
                return False
        x, y, u, v = regions[annotation][2:]
        if (u-x >= min(c-a for a,_,c,_ in rects)
                or not any(a+c < x+u and max(b,y) < min(d,v) for a,b,c,d in rects)
                or max(a for a,_,_,_ in rects) >= min(c for _,_,c,_ in rects)):
            return False
        centers.append([(a+c)/2 for a,_,c,_ in rects])
    # Every body center must lie entirely outside the opposite body column.
    return (min(centers[0]) > max(regions[b][4] for b in columns[1])
            and max(centers[1]) < min(regions[b][2] for b in columns[0]))


def facing_page_columns(right, left, pins, lineage):
    """The second そこひ wraps from the lower right leaf to the upper left."""
    if (lineage.get('image_sha256') != '9ff78e1b27ea7c3fc8e76b015d21814e4764805a0efd164952997874f2618af9'
            or right.get('index_id') != 'GENKAI:021109' or left.get('index_id') != 'GENKAI:021110'
            or right['ocr_boxes'] != list(range(145, 157))
            or left['ocr_boxes'] != [159,157,158,160,161,162,163,164,165,222,223]
            or [p['box'] for p in pins] != right['ocr_boxes'] + left['ocr_boxes']):
        return False
    regions = lineage['ocr_regions']
    for pin in pins:
        if pin['box'] >= len(regions):
            return False
        a, b, *rect = regions[pin['box']]
        if rect != pin['xyxy'] or not pin['note'].strip() or pin['quote'] != lineage['ocr'][a:b]:
            return False
    # Only the small reading beside 退方 overlaps the previous column's padding.
    body = [regions[i][2:] for i in left['ocr_boxes'][:-2] if i not in (157,158)]
    edge = regions[156][2]
    x, y, u, v = regions[161][2:]
    return (min(regions[i][2] for i in right['ocr_boxes']) == edge
            and max(c for _,_,c,_ in body) < edge
            and all(y < t < d < v and x+u < 2*l < 2*edge < 2*r < edge+regions[156][4]
                    for l,t,r,d in (regions[i][2:] for i in (157,158)))
            and max(regions[i][4] for i in (222,223)) < min(a for a,_,_,_ in body)
            and regions[222][5] < regions[223][3] < regions[223][5] < min(b for _,b,_,_ in body)
            and pins[-2]['quote'].endswith('」') and pins[-1]['quote'] == '際涯')


def separate_gloss_ruby(right, left, pins, lineage):
    """Two readings beside 拭フ and 鼻液 lie below the right-hand example (181)."""
    ids = left['ocr_boxes']
    regions = lineage['ocr_regions']
    all_ids = right['ocr_boxes'] + ids
    if (len(pins) != 2 or len(ids) < 3 or not right['ocr_boxes']
            or [pin['box'] for pin in pins] != ids[-2:]
            or len(set(all_ids)) != len(all_ids)
            or any(not 0 <= i < len(regions) for i in all_ids)):
        return False
    body = [regions[i][2:] for i in ids[:-2]]
    other = [regions[i][2:] for i in right['ocr_boxes']]
    edge = min(x for x, _, _, _ in other)
    axis = min((x + u) / 2 for x, _, u, _ in other)
    if max(u for _, _, u, _ in body) >= edge:
        return False
    x, top, u, bottom = body[-1]
    last = top
    for pin in pins:
        a, b, l, t, r, d = regions[pin['box']]
        if (not pin['note'] or pin['xyxy'] != [l, t, r, d]
                or lineage['ocr'][a:b] != pin['quote']
                or not (last <= t < d <= bottom and (x + u) / 2 < l < edge < r < axis
                        and (l + r) / 2 > u and r - l < u - x)
                or any(r > x1 and max(t, y1) < min(d, y2)
                       for x1, y1, _, y2 in other)):
            return False
        last = d
    return True


def verified_middle(slots, pin, page, records, candidates):
    """Two が entries on 153 enclose an independently identified 之 column."""
    if len(slots)!=3 or not pin:
        return False
    right, middle, left=slots
    a,b=middle['start'],middle['end']
    key=middle['index_id']
    text=page['raw_text'][a:b]
    if (middle['hold'] or middle['category']!=right['category']
            or pin!=dict(index_id=key,boxes=middle['ocr_boxes'],quote_sha256=digest(text.encode()))
            or not right['end']<=a<b<=left['start']
            or page['raw_text'][right['end']:a] not in ('','\n\n')
            or page['raw_text'][b:left['start']] not in ('','\n\n')):
        return False
    regions=page['lineage']['ocr_regions']
    ids=[i for s in slots for i in s['ocr_boxes']]
    if (len(set(ids))!=len(ids) or any(not 0<=i<len(regions) for i in ids)
            or any(not s['ocr_boxes'] for s in slots)):
        return False
    # Box edges overlap by a few pixels. All column axes must stay in order.
    axes=[[regions[i][2]+regions[i][4] for i in s['ocr_boxes']] for s in slots]
    if min(axes[0])<=max(axes[1]) or min(axes[1])<=max(axes[2]):
        return False
    matches=[r for r in records if candidates[r['source_entry_key']]==[key]]
    if len(matches)!=1 or len(matches[0]['source_segments'])!=1:
        return False
    record,=matches
    span,=record['source_segments']
    return (record['raw_text']==text and span['source_id']=='992954'
            and span['page']==page['page'] and span.get('evidence_kind')=='image_transcription_unreviewed'
            and (span['char_start'],span['char_end'])==(a,b)
            and span.get('ocr_ranges')==middle['ocr_ranges']
            and [v['text'] for v in record['fields'].get('definition',[])]==middle['definition'])


def pinned_columns(slots, audit, page):
    """Check every column including side readings and wrapped glosses."""
    ref = page['lineage']
    regions = ref['ocr_regions']
    ids = [i for s in slots for i in s['ocr_boxes']]
    pins = audit.get('regions', [])
    if (len(ids) != len(set(ids)) or ids != [p['box'] for p in pins]
            or any(not 0 <= i < len(regions) for i in ids)
            or len({s['category'] for s in slots}) != 1):
        return False
    for pin in pins:
        a, b, *rect = regions[pin['box']]
        if (rect != pin['xyxy'] or not pin['note'].strip()
                or ref['ocr'][a:b] != pin['quote']):
            return False
    # OCR padding may touch the next body, but cannot reach its text axis.
    for right, left in zip(slots, slots[1:]):
        a, b = right['end'], left['start']
        if (a > b or page['raw_text'][a:b] not in ('', '\n\n')
                or not right['ocr_boxes'] or not left['ocr_boxes']):
            return False
        x, y, u, v = regions[right['ocr_boxes'][0]][2:]
        l, t, r, d = regions[left['ocr_boxes'][0]][2:]
        if (r >= x or max(y,t) >= min(v,d)
                or any(regions[i][4] >= (x+u)/2 for i in left['ocr_boxes'])
                or any(regions[i][2] <= (l+r)/2 for i in right['ocr_boxes'])):
            return False
    return True


def tier_continuation(pair, pins, lineage, locations):
    """Verify a head at the foot of one tier whose gloss ends before its namesake."""
    first, second = pair
    a, b = locations
    labels = ('右頁上段','右頁中段','右頁下段','左頁上段','左頁中段','左頁下段')
    i, j = first['category'], second['category']
    if (i not in labels or j not in labels or labels.index(i) % 3 == 2
            or labels.index(j) != labels.index(i) + 1 or not a or not b
            or a[:-1] != b[:-1] or not a[:-1].isdigit()
            or (a[-1], b[-1]) != tuple('abc'[labels.index(i)%3:labels.index(i)%3+2])):
        return False
    regions = lineage['ocr_regions']
    ids = first['ocr_boxes'] + second['ocr_boxes']
    if (not pins or [p['box'] for p in pins] != ids or len(set(ids)) != len(ids)
            or any(not 0 <= k < len(regions) for k in ids)):
        return False
    for pin in pins:
        start, end, *rect = regions[pin['box']]
        if pin['xyxy'] != rect or pin['quote'] != lineage['ocr'][start:end] or not pin['note'].strip():
            return False
    upper, tail = [], []
    next_entry = [regions[k][2:] for k in second['ocr_boxes']]
    if not next_entry:
        return False
    top = min(r[1] for r in next_entry)
    for k in first['ocr_boxes']:
        rect = regions[k][2:]
        if rect[3] < top and not tail:
            upper.append(rect)
        elif rect[1] >= top:
            tail.append(rect)
        else:
            return False
    # Allow box padding to touch, but never the centre of the neighbouring type.
    return bool(upper and tail and max(r[2] for r in upper) < min(r[0] for r in next_entry)
                and min(r[0] for r in tail) > max((r[0]+r[2])/2 for r in next_entry)
                and min((r[0]+r[2])/2 for r in tail) > max(r[2] for r in next_entry))


def ordered_pairs(records, candidates, pages, entries):
    """Require distinct LX quotes, matching boxes, TSV order and an image pin."""
    grouped = defaultdict(list)
    for record in records:
        keys = candidates[record['source_entry_key']]
        if len(keys) in (2, 3, 4):
            grouped[tuple(keys)].append(record)
    pairs = {}
    for keys, group in grouped.items():
        if len(group) != len(keys):
            continue
        first = entries[keys[0]]
        n = first['page']
        page = pages.get(n, {})
        lineage = page.get('lineage', {})
        slots = lineage.get('slots', [])
        spec = review_spec(n)
        section = {2:'ordered_pairs', 3:'ordered_triples', 4:'ordered_quartets'}[len(keys)]
        audit = spec.get(section, {}).get(keys[0])
        if (not audit or spec.get('source_id') != '992954' or spec.get('page') != n
                or spec.get('status') != 'ai_unreviewed' or not audit.get('note')
                or not lineage.get('image_sha256') or spec.get('image_sha256') != lineage['image_sha256']
                or any(entries[k]['page'] != n for k in keys[1:])
                or [s.get('index_id') for s in slots if not s.get('supplement')] !=
                   [e['key'] for e in entries.values() if e['page'] == n]):
            continue
        i = next(j for j, s in enumerate(slots) if s['index_id'] == keys[0])
        if len(keys) == 4:
            # The four kana しき on 291 surround a separately framed 式.
            block = slots[i:i+5]
            if (len(block) != 5 or audit.get('no_donor') is not True
                    or set(audit) != {'note','regions','intervening','parts','no_donor'}
                    or not pinned_columns(block, audit, page)
                    or not verified_middle(block[2:], audit['intervening'], page, records, candidates)
                    or entries[block[3]['index_id']]['row']['底本所在'] != first['row']['底本所在']):
                continue
            pair = block[:3] + block[4:]
        elif len(keys) == 3:
            pair = slots[i:i+3]
            if (len(pair) != 3 or 'intervening' in audit
                    or ('single_donor' in audit) == (audit.get('no_donor') is True)
                    or not pinned_columns(pair, audit, page)):
                continue
        elif 'intervening_columns' in audit:
            # Two 才 on scan 260 enclose 妻, 砦 and 財. Require a unique,
            # independently grounded match for every intermediate column.
            pins = audit['intervening_columns']
            block = slots[i:i+len(pins)+2]
            if (not pins or 'intervening' in audit or 'tier_continuation' in audit
                    or len(block)!=len(pins)+2
                    or not all(verified_middle(block[j:j+3],pin,page,records,candidates)
                               for j,pin in enumerate(pins))):
                continue
            pair = [block[0],block[-1]]
        elif 'intervening' in audit:
            if not verified_middle(slots[i:i+3],audit['intervening'],page,records,candidates):
                continue
            pair = [slots[i],slots[i+2]]
        else:
            pair = slots[i:i+2]
        # prepare_section separates distinct inference passages by two newlines.
        if tuple(s['index_id'] for s in pair) != keys:
            continue
        locations = [entries[k]['row']['底本所在'] for k in keys]
        if 'tier_continuation' in audit:
            if (len(keys) != 2 or 'intervening' in audit
                    or not tier_continuation(pair, audit['tier_continuation'], lineage, locations)):
                continue
        elif len(keys) == 2 and 'no_donor' in audit:
            # 玉緒 and だむ on 386 have no prior OCR entries. Their ruby
            # touches the adjacent column's padding, so pin every region.
            if (audit['no_donor'] is not True
                    or set(audit) != {'note', 'regions', 'parts', 'no_donor'}
                    or not locations[0] or len(set(locations)) != 1
                    or any(k in spec['checks'] for k in keys)
                    or not pinned_columns(pair, audit, page)):
                continue
        elif len(keys) == 2 and 'regions' in audit:
            # 出世 has one legacy match. Both 白む columns have their own
            # legacy matches. In either case require every region.
            expected = {'note', 'regions', 'parts'}
            if 'shared_donor' in audit:
                # The two 盆 on 543 have overlapping OCR padding. Pin every
                # region, then require the entire shared row (including 凡
                # and 梵) in check_partition_pairs and complete_pairs.
                expected.update(('shared_donor', 'partition_tail'))
                tail = audit.get('partition_tail')
                if (not audit['shared_donor'] or not tail
                        or tail != [s['index_id'] for s in slots[i+2:i+2+len(tail)]]
                        or any(k in spec['checks'] for k in (*keys, *tail))):
                    continue
            elif 'single_donor' in audit:
                expected.add('single_donor')
            else:
                checks = spec.get('checks', {})
                previous = [checks.get(k, {}).get('previous_id') for k in keys]
                if not all(previous) or len(set(previous)) != 2:
                    continue
            if (set(audit) != expected
                    or len(set(locations)) != 1 or not pinned_columns(pair, audit, page)):
                continue
        elif len(set(locations)) != 1 or (len(keys) == 2 and (
                pair[0]['category'] != pair[1]['category'] or not separate_columns(pair, audit, lineage))):
            continue
        if len(keys) == 2 and (pair[0]['end'] > pair[1]['start']
                or ('intervening' not in audit and 'intervening_columns' not in audit
                    and page['raw_text'][pair[0]['end']:pair[1]['start']] not in ('','\n\n'))
                or set(pair[0]['ocr_boxes']) & set(pair[1]['ocr_boxes'])):
            continue
        if any(len(r['source_segments']) != 1 for r in group):
            continue
        group.sort(key=lambda r:r['source_segments'][0]['char_start'])
        if len({r['raw_text'] for r in group}) != len(keys):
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
        if len(evidence) != len(keys) or evidence != audit['parts']:
            continue
        if len(keys) > 2 and audit.get('no_donor') and any(k in spec['checks'] for k in keys):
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


def complete_shared_partition(pair, present, pairs):
    """Check all destinations on first import and on replay, including e.g. 沼 and 寐 after ぬ."""
    heads = [p['index_id'] for p in pair['parts']]
    tail = pair.get('partition_tail', [])
    keys = heads + tail
    if (len(heads) != 2 or len(set(keys)) != len(keys)
            or any(pairs.get(k) != pair for k in heads) or any(k in pairs for k in tail)
            or not all(k in present for k in keys)):
        return False
    members = [present[k] for k in keys]
    corrections = [m['detail'].get('machine_extraction', {}).get('image_correction') for m in members]
    audit = corrections[0]
    return (bool(audit) and audit.get('previous_id') == pair['shared_donor']
            and audit.get('parts') == keys and 'transfer' not in audit
            and [t['id'] for t in audit.get('targets', [])] == [m['detail']['id'] for m in members]
            and all(c == audit for c in corrections)
            and members[0].get('redirect', audit) == audit
            and not any('redirect' in m for m in members[1:]))


def complete_pairs(items, pairs, hold):
    present = {item['detail']['headword_index']['entry_id']:item for item in items}
    rejected = set()
    for key, pair in pairs.items():
        if ('shared_donor' in pair and key == pair['parts'][0]['index_id']
                and not complete_shared_partition(pair, present, pairs)):
            rejected.update(p['index_id'] for p in pair['parts'])
            rejected.update(pair.get('partition_tail', []))
    result = []
    for item in items:
        key = item['detail']['headword_index']['entry_id']
        if key in rejected:
            hold(item['record'], 'incomplete_ordered_pair')
            continue
        if key in pairs:
            members = [present.get(p['index_id']) for p in pairs[key]['parts']]
            moves = [m['redirect'] for m in members if m and 'redirect' in m]
            if 'shared_donor' in pairs[key]:
                valid = pairs.get(pairs[key]['parts'][0]['index_id']) == pairs[key]
            elif pairs[key].get('no_donor') is True:
                valid = len(members) in (2, 3, 4) and not moves and not any(
                    m and ('partition' in m or 'indexed_transfer' in m) for m in members)
            elif 'single_donor' in pairs[key]:
                # The second column can have no legacy OCR entry at all.
                expected = pairs[key]['single_donor']
                moved = [dict(index_id=m['detail']['headword_index']['entry_id'],
                              previous_id=m['redirect']['previous_id'])
                         for m in members if m and 'redirect' in m]
                field = 'ordered_triple' if len(members) == 3 else 'ordered_pair'
                valid = moved == [expected] or (not moves and all(
                    m and m['detail'].get('machine_extraction', {}).get('index_binding', {}).get(
                        field) == pairs[key] for m in members))
            else:
                valid = not moves or (len({m['previous_id'] for m in moves}) == 2
                                      and len({m['audit_sha256'] for m in moves}) == 1)
                if any('disjoint_homonyms' in move for move in moves):
                    valid = valid and all(
                        move.get('disjoint_homonyms') == [other['previous_id']]
                        for move, other in zip(moves, reversed(moves)))
            if 'intervening' in pairs[key] and pairs[key]['intervening']['index_id'] not in present:
                valid = False
            if any(p['index_id'] not in present for p in pairs[key].get('intervening_columns',[])):
                valid = False
            if None in members or not valid:
                hold(item['record'], 'incomplete_ordered_pair')
                continue
        result.append(item)
    return result
