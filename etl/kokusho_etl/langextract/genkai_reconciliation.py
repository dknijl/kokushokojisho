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


def interval_review(page):
    """Keep published spread audits frozen when a held interval is read again."""
    ref=page.get('lineage',{})
    if 'parent_interval' in ref:
        slot,=ref['slots']
        if 'reread' in slot:
            key=slot['index_id']
            path=Path('config/extraction')/f"genkai-{page['page']}-entry-{key[7:]}-reconciliation.json"
            if not path.is_file():
                return {}
            spec=json.loads(path.read_bytes())
            if set(spec['checks'])!={key} or key in review_spec(page['page']).get('checks',{}):
                raise ValueError('Conflicting single-entry review')
            return spec
    return review_spec(page['page'])


def margin_spec(number, key):
    if len(key)!=13 or not key.startswith('GENKAI:') or not key[7:].isdecimal():
        raise ValueError('Invalid Genkai identity')
    path=Path('config/extraction')/f'genkai-{number}-entry-{key[7:]}-reconciliation.json'
    spec=json.loads(path.read_bytes())
    if (set(spec['checks'])!={key} or key in review_spec(number)['checks']
            or spec['page']!=number or spec['source_id']!='992954' or spec['status']!='ai_unreviewed'
            or sum(bool(spec['checks'][key].get(k)) for k in ('end_margins','next_opening'))!=1):
        raise ValueError('Expected one separately inspected end-of-scan correction')
    return spec


def select_margin_record(snapshot, release, key):
    """Only reopen the exact unpublished prediction from the original run."""
    page,=snapshot['pages']
    spec=margin_spec(page['page'],key)
    pin=spec['checks'][key]
    prior=pin['previous_id']
    if (release['status']!='published' or not release['database_written']
            or snapshot['parameters']['profile']['dictionary']!='genkai'
            or snapshot['id']!=release['import_id'] or prior in release['entry_ids']
            or release['run_id']!=snapshot['parameters']['run_id'] or release['run_id']!=spec['run_id']):
        raise ValueError('Wrong source release')
    error,=[e for e in release['errors'] if e['reason']=='existing_publication_conflict'
            and e.get('existing_ids')==[prior]]
    record,=[r for r in snapshot['records'] if r['source_entry_key']==error['source_entry_key']]
    if record['record_sha256']!=pin['record_sha256'] or digest(record['raw_text'].encode())!=pin['quote_sha256']:
        raise ValueError('Held prediction changed')
    return dict(snapshot,records=[record],margin_review=spec)


def end_margins_match(old, page, spec, key):
    """A final entry can include the running heads on both sides of a page turn."""
    from .corpus import load_profile, source_pages
    from .printed_layout import prepare
    n=page['page']
    check=spec['checks'][key]
    pins=check['end_margins']
    index=old.get('headword_index', {})
    if 'index_only_id' in check:
        # An OCR-only row can be retired into the exact TSV identity. Never
        # redirect an already indexed entry or discard any part of its body.
        target=str(int(digest(('ninjal:'+key).encode())[:15],16))
        if 'headword_index' in old or check['index_only_id']!=target or old['id']==target:
            return False
    elif index.get('entry_id')!=key or 'header_binding' in index:
        return False
    if ('parent_interval' in page['lineage'] or len(pins)!=2
            or len(old['senses'])!=1
            or check['previous_id']!=old['id'] or digest(canonical(old))!=check['previous_sha256']):
        return False
    profile=load_profile('genkai')
    first,second=source_pages(profile,[n,n+1])
    _,scans=prepare(profile,[first,second])
    full=page['lineage']
    last=full['slots'][-1]
    if (last['index_id']!=key or last['hold'] or last['end']!=len(page['raw_text'])
            or full['image_sha256']!=spec['image_sha256']
            or digest(page['raw_text'][last['start']:].encode())!=check['quote_sha256']):
        return False
    sense,=old['senses']
    citations=sense['citations']
    body=citations[:-2]
    if not body or len(body)!=len(last['ocr_ranges']):
        return False
    # Validate provisional status, exact source substrings and every body box
    # before allowing the two terminal margin citations to be removed.
    prior=dict(old,senses=[dict(sense,citations=body)])
    if 'index_only_id' in check and [
            (c['span_start'],c['span_end']) for c in body
    ] != [(r['char_start'],r['char_end']) for r in last['ocr_ranges']]:
        return False
    if legacy_ranges(prior,full,spec)!={(r['char_start'],r['char_end']) for r in last['ocr_ranges']}:
        return False
    for num,scan,pin,c in zip((n,n+1),scans,pins,citations[-2:],strict=True):
        ref=scan['printed_layout']
        box=pin['box']
        if (pin['page']!=num or c['page']!=num or c['source_id']!=spec['source_id']
                or box not in ref['excluded'] or pin['image_sha256']!=ref['image_sha256']
                or pin['ocr_sha256']!=ref['ocr_sha256'] or not pin['note'].strip()):
            return False
        a,b,x,y,u,v=ref['ocr_regions'][box]
        if ([x,y,u,v]!=pin['xyxy'] or c['bbox']!=[x,y,u-x,v-y]
                or (a,b)!=(c['span_start'],c['span_end']) or ref['ocr'][a:b]!=c['quote']
                or c['quote']!=pin['quote'] or not (u<ref['leaves'][-1][0] if num==n
                                                   else x>ref['leaves'][0][1])):
            return False
    return True


def following_entries_match(old, page, check):
    """Verify a complete final slot followed by a running head and separate entries."""
    from .importer import prepare_import

    ref = page['lineage']
    last = ref['slots'][-1]
    pin = check['next_opening']
    key = last['index_id']
    if (last['hold'] or last['end'] != len(page['raw_text'])
            or check.get('index_only_id') != str(int(digest(('ninjal:'+key).encode())[:15],16))
            or 'headword_index' in old or old['id'] == check['index_only_id']
            or not old.get('extraction_id','').startswith('992954_')
            or digest(page['raw_text'][last['start']:].encode()) != check['quote_sha256']
            or pin['margin'] not in ref['excluded'] or not pin['next_entries']):
        return False

    # Preserve all OCR positions in the new record. The old parser can have
    # skipped small ruby alongside the final column (魚, 444).
    current = {(r['char_start'], r['char_end']) for r in last['ocr_ranges']}
    extra = checked_additions(check, ref, current)
    if extra is None or not current - extra:
        return False
    for fragment in check.get('additional_boxes', []):
        x, y, u, v = fragment['xyxy']
        anchor = fragment.get('main_box')
        if anchor not in last['ocr_boxes'] or anchor in ref['excluded']:
            return False
        a, b, l, top, r, bottom = ref['ocr_regions'][anchor]
        # Each ナ lies beside a different 魚 column. Verify that both the
        # source character and its reading survive the split.
        if not (all('ァ' <= ch <= 'ヶ' for ch in fragment['quote'])
                and ''.join(chr(ord(ch)-96) for ch in fragment['quote']) == last['reading'][0]
                and last['headword'] in ref['ocr'][a:b]
                and 0 < u-x <= 40 and 0 < v-y <= 55 and top <= y < v <= bottom
                and l < x < r < u and 3*(u-x) <= 2*(r-l)):
            return False
    body = [r['box'] for r in last['ocr_ranges'] if (r['char_start'],r['char_end']) not in extra]
    if body[0] != last['ocr_boxes'][0] or body[-1] != last['ocr_boxes'][-1]:
        return False

    snapshot = prepare_import(pin['run_id'])
    if len(snapshot['pages']) != 1:
        return False
    following, = snapshot['pages']
    other = following['lineage']
    if (following['source_id'] != page['source_id'] or following['page'] != page['page']+1
            or other['image_sha256'] != pin['image_sha256'] or other.get('leading_fragment')
            or 'parent_interval' in other or len(pin['next_entries']) > len(other['slots'])):
        return False
    cited = []
    for slot, proof in zip(other['slots'], pin['next_entries']):
        records = [r for r in snapshot['records'] if r['record_sha256'] == proof['record_sha256']]
        if (slot['hold'] or len(records) != 1 or proof['index_id'] != slot['index_id']
                or proof['boxes'] != slot['ocr_boxes'] or not records[0]['fields'].get('definition')
                or len(records[0]['source_segments']) != 1
                or records[0]['source_segments'][0]['ocr_ranges'] != slot['ocr_ranges']
                or records[0]['raw_text'] != following['raw_text'][slot['start']:slot['end']]
                or digest(records[0]['raw_text'].encode()) != proof['quote_sha256']):
            return False
        cited.extend(slot['ocr_boxes'])
    # The historical text may start partway through the first entry, but
    # never skip an intervening box or borrow text from a later entry.
    if (not pin['cited'] or pin['cited'][0] not in other['slots'][0]['ocr_boxes']
            or cited[-len(pin['cited']):] != pin['cited']):
        return False
    following_boxes = pin['cited'].copy()
    if 'page_number' in pin:
        # On 468 the legacy citation includes 二 from the printed page
        # number 七八二 between two columns of 寐起. Reconstruct that
        # citation only. Neither entry's OCR ranges include the margin.
        number = pin['page_number']
        box, anchor = number['box'], number['after_box']
        if (following_boxes != cited or box not in other['excluded']
                or anchor not in following_boxes[:-1] or not number['note'].strip()
                or number['ocr_sha256'] != other['ocr_sha256']):
            return False
        a,b,x,y,u,v = other['ocr_regions'][box]
        pos = following_boxes.index(anchor) + 1
        left = other['ocr_regions'][following_boxes[pos]]
        right = other['ocr_regions'][anchor]
        if (number['xyxy'] != [x,y,u,v] or number['quote'] != other['ocr'][a:b]
                or len(number['quote']) != 1 or number['quote'] not in '一二三四五六七八九〇'
                or not (x < left[4] and left[2] < u < right[2])
                or v >= min(other['ocr_regions'][i][3] for i in cited)):
            return False
        following_boxes.insert(pos, box)
    expected = []
    for scan, boxes in [(page, body+[pin['margin']]), (following, following_boxes)]:
        source = scan['lineage']
        for box in boxes:
            a,b,x,y,u,v = source['ocr_regions'][box]
            expected.append((scan['page'],a,b,[x,y,u-x,v-y],source['ocr'][a:b]))
    senses = old['senses']
    if 'page_number' in pin:
        # Both provisional senses were split at the labels of the first
        # *following* entry. Reject changes to either definition or citation.
        if (len(senses) != 2 or senses[0]['citations'] != senses[1]['citations']
                or len(other['slots'][0]['definition']) != 2
                or [s.get('source_label') for s in senses] != ['一', '二']
                or any(s.get('extraction_status') != 'machine_extracted' for s in senses)):
            return False
        joined = ''.join(row[-1] for row in expected)
        prefix = last['reading'][0] + '(名)'
        start, end = other['ocr_regions'][anchor][:2]
        labels = other['ocr'][start:end]
        if (not labels.startswith('(一)') or '(二)' not in labels
                or joined.count('(一)') != 1 or joined.count('(二)') != 1
                or joined != old['original_text'].replace('\n', '') or not joined.startswith(prefix)
                or joined[len(prefix):].replace('(一)', '').split('(二)') != [
                    s['definition_original'].replace('\n', '') for s in senses]):
            return False
    elif len(senses) != 1:
        return False
    sense = senses[0]
    return (old.get('publication_status') == 'provisional' and not old.get('examples')
            and not old.get('machine_extraction') and not old.get('source_transcription')
            and all(s['review_status'] == 'provisional' and s['ocr_status'] == 'uncorrected'
                    and s.get('modernization_status') == 'not_created' and not s['definition_modern']
                    for s in senses)
            and all(c['source_id'] == '992954' for c in sense['citations'])
            and expected == [(c['page'],c['span_start'],c['span_end'],c['bbox'],c['quote'])
                             for c in sense['citations']])


def _numbered_before_join(old, page, check):
    """Check a numbered article whose last OCR gloss swallowed a whole two-scan entry."""
    from .importer import prepare_import
    from .genkai_continuation import matches_legacy_lines
    from .corpus import load_profile, source_pages
    from .image_page import prepare_section

    pin = check['next_opening']
    ref = page['lineage']
    first, last = ref['slots'][-2:]
    key = first['index_id']
    senses = old['senses']
    if (len(senses) != pin['previous_sense_count'] or not 2 <= len(senses) <= 9
            or len(first['definition']) != len(senses)
            or 'headword_index' in old or old['id'] == check.get('index_only_id')
            or check.get('index_only_id') != str(int(digest(('ninjal:'+key).encode())[:15],16))
            or not old.get('extraction_id','').startswith('992954_')
            or old.get('publication_status') != 'provisional' or old.get('examples')
            or old.get('machine_extraction') or old.get('source_transcription')
            or old.get('reading') != first['reading'][0].replace('-', '')
            or page['raw_text'][first['end']:last['start']] != '\n\n'
            or last['hold'] != '次コマへ続く' or check.get('additional_boxes')):
        return False
    joined = prepare_import(pin['run_id'])
    if (not joined['parameters']['profile'].get('continuation') or len(joined['records']) != 1
            or joined['errors'] or joined['uncovered'] or len(joined['pages']) != 2):
        return False
    record, = joined['records']
    image = record['image_reference']
    opening, rest = image['parts']
    if (record['record_sha256'] != pin['record_sha256'] or image['index_id'] != last['index_id']
            or opening['image_sha256'] != ref['image_sha256'] or opening['page'] != page['page']
            or opening['ocr_ranges'] != last['ocr_ranges']
            or opening['text'] != page['raw_text'][last['start']:]
            or rest['page'] != page['page'] + 1 or not rest['text']
            or digest(canonical(rest)) != pin['continuation_sha256']
            or record['raw_text'] != opening['text'] + rest['text']):
        return False
    profile = load_profile('genkai')
    _, (following,) = prepare_section(profile, source_pages(profile, [rest['page']]))
    other = following['lineage']
    if (other['image_sha256'] != rest['image_sha256'] or other['ocr_sha256'] != rest['ocr_sha256']
            or other.get('leading_fragment', {}).get('ocr_ranges') != rest['ocr_ranges']):
        return False
    expected = []
    for number, source, ranges in [(page['page'], ref, first['ocr_ranges'] + last['ocr_ranges']),
                                   (rest['page'], other, rest['ocr_ranges'])]:
        for span in ranges:
            box = span['box']
            a,b,x,y,u,v = source['ocr_regions'][box]
            if (a,b) != (span['char_start'],span['char_end']) or box in source['excluded']:
                return False
            expected.append((number,a,b,[x,y,u-x,v-y],source['ocr'][a:b]))
    if not matches_legacy_lines(old['original_text'], [c[-1] for c in expected]):
        return False
    raw = old['original_text'].replace('\n','')
    for label, sense in zip('一二三四五六七八九', senses):
        if (sense.get('source_label') != label or sense['review_status'] != 'provisional'
                or sense['ocr_status'] != 'uncorrected' or sense['definition_modern']
                or sense.get('modernization_status') != 'not_created'
                or any(c['source_id'] != '992954' for c in sense['citations'])
                or expected != [(c['page'],c['span_start'],c['span_end'],c['bbox'],c['quote'])
                                for c in sense['citations']]):
            return False
        prefix, marker, raw = raw.partition('('+label+')')
        if not marker or (label != '一' and prefix):
            return False
        gloss = sense['definition_original'].replace('\n','')
        if label == '一':
            gloss = gloss.removeprefix(prefix.partition(')')[2])
        if not gloss or not raw.startswith(gloss):
            return False
        raw = raw[len(gloss):]
    return not raw


def next_opening_matches(old, page, spec, key):
    """A complete entry can have swallowed the beginning of a cross-page entry.

    Require a separately extracted two-scan record that owns the entire tail.
    The old citation must cover the first slot and either the entire opening
    or one verified ruby of the opening. Only the first entry is updated here.
    """
    from .importer import prepare_import
    ref = page['lineage']
    check = spec['checks'][key]
    pin = check['next_opening']
    redirect = 'index_only_id' in check
    index = old.get('headword_index', {})
    if ('parent_interval' in ref or len(ref['slots']) < 2 or not pin.get('note')
            or spec['image_sha256'] != ref['image_sha256']
            or (redirect and 'headword_index' in old)
            or (not redirect and index.get('entry_id') != key)
            or 'header_binding' in index
            or check['previous_id'] != old['id'] or check['previous_sha256'] != digest(canonical(old))):
        return False
    if 'next_entries' in pin:
        return ref['slots'][-1]['index_id'] == key and following_entries_match(old, page, check)
    first, last = ref['slots'][-2:]
    if (first['index_id'] != key or first['hold'] or not last['hold']
            or last['index_id'] != pin['index_id'] or last['index_id'] == key
            or first['end'] > last['start'] or last['end'] != len(page['raw_text'])
            or digest(page['raw_text'][first['start']:first['end']].encode()) != check['quote_sha256']
            or pin['boxes'] != last['ocr_boxes']):
        return False
    if 'previous_sense_count' in pin:
        return _numbered_before_join(old, page, check)
    if len(old['senses']) != 1:
        return False
    def ranges(slot):
        return {(r['char_start'], r['char_end']) for r in slot['ocr_ranges']}
    body, tail = ranges(first), ranges(last)
    added = checked_additions(check, ref, body)
    moved = tail
    opening_text = page['raw_text'][last['start']:]
    # A complete unindexed citation can cover exactly the last two slots
    # (旅衣 on 383, 傀儡 on 421). Require all boxes and the independent
    # two-scan extraction, even if the opening ends in a printed character
    # rather than an editorial placeholder.
    continuation_text = None
    full_opening = redirect and set(pin) == {
        'index_id', 'boxes', 'run_id', 'record_sha256', 'note'}
    if full_opening:
        if (check['index_only_id'] != str(int(digest(('ninjal:'+key).encode())[:15],16))
                or old['id'] == check['index_only_id'] or added != set()
                or page['raw_text'][first['end']:last['start']] != '\n\n'
                or not old.get('extraction_id','').startswith('992954_')):
            return False
        if not opening_text.endswith('〓'):
            from .genkai_continuation import READINGS
            reading = json.loads(READINGS.read_bytes()).get(str(page['page']+1), {})
            if (set(reading) != {'index_id','transcription','join_verified','note'}
                    or reading['index_id'] != last['index_id'] or not reading['join_verified']
                    or not reading['transcription'] or not opening_text or '〓' in opening_text
                    or not pin['boxes'] or len(old['senses'][0]['citations']) != len(body | tail)):
                return False
            lo, hi = ref['ocr_regions'][pin['boxes'][-1]][:2]
            if not ref['ocr'][lo:hi].endswith(opening_text[-1]):
                return False
            continuation_text = reading['transcription']
    if redirect and not full_opening:
        # 258: the unindexed OCR row merges ごろつく, the opening of
        # コロツプ (except its two ruby), and the running head outside the rule.
        if (page['page'] != 258 or key != 'GENKAI:013933' or pin['index_id'] != 'GENKAI:013934'
                or old['id'] != '242132707630793575' or check['index_only_id'] != '731120223061180718'
                or first['ocr_boxes'] != [329,330,331,332] or added != set()
                or pin['boxes'] != [336,334,335,337,333,338,339] or 'borrowed_ruby' in pin
                or [p['box'] for p in pin.get('omitted_ruby',[])] != [333,338]
                or pin.get('margin',{}).get('box') != 340 or 340 not in ref['excluded']):
            return False
        omitted = checked_additions(dict(additional_boxes=pin['omitted_ruby']),ref,tail)
        margin = checked_additions(dict(additional_boxes=[pin['margin']]),ref,
                                   {tuple(ref['ocr_regions'][340][:2])})
        if not omitted or not margin or (body | tail) & margin:
            return False
        moved = (tail - omitted) | margin
    elif 'borrowed_ruby' in pin:
        from .genkai_continuation import aligned_ruby, READINGS, numbered_parts
        ruby = pin['borrowed_ruby']
        moved = checked_additions({'additional_boxes':[ruby]}, ref, tail)
        # The second sense starts after the page turn. Its printed number
        # stays on the first scan, but the editorial placeholder does not.
        reading = json.loads(READINGS.read_bytes()).get(str(page['page']+1), {})
        if (not moved or added or not tail - moved or ruby.get('main_box')!=pin['boxes'][0]
                or ruby['box'] not in pin['boxes'][1:] or ruby['box'] in ref['excluded']
                or not aligned_ruby(ref['ocr_regions'],pin['boxes'],ruby)
                or reading.get('index_id')!=last['index_id'] or not reading.get('join_verified')
                or not reading.get('numbered',{}).get('trailing_marker')):
            return False
        opening_text,_ = numbered_parts(opening_text,last['expected_fields']['definition'],reading)
    elif opening_text.endswith('〓') or any(
            s.endswith('〓') for s in last['expected_fields'].get('definition', [])):
        # A held opening can end with an editorial marker after the last
        # printed character. Require the same pin as the two-scan extraction.
        from .genkai_continuation import READINGS, opening_reading
        reading = json.loads(READINGS.read_bytes()).get(str(page['page']+1), {})
        marker = reading.get('end_placeholder', {})
        if (not reading.get('join_verified') or reading.get('index_id') != last['index_id']
                or not pin['boxes'] or marker.get('box') != pin['boxes'][-1]
                or marker.get('image_sha256') != ref['image_sha256']
                or marker.get('quote_sha256') != digest(opening_text.encode())
                or 'numbered' in reading or 'trailing_ruby' in marker):
            return False
        lo, hi = ref['ocr_regions'][marker['box']][:2]
        if len(opening_text) < 2 or not ref['ocr'][lo:hi].endswith(opening_text[-2]):
            return False
        opening_text, _ = opening_reading(opening_text, last['expected_fields'], reading)
    if (not tail or body & tail or added is None or not body - added
            or legacy_ranges(old, ref, spec) != (body - added) | moved):
        return False
    joined = prepare_import(pin['run_id'])
    if not joined['parameters']['profile'].get('continuation') or len(joined['records']) != 1:
        return False
    record, = joined['records']
    image = record['image_reference']
    opening, rest = image['parts']
    return (record['record_sha256'] == pin['record_sha256']
            and image['index_id'] == last['index_id']
            and opening['page'] == page['page'] and rest['page'] == page['page'] + 1
            and opening['image_sha256'] == ref['image_sha256']
            and opening['ocr_ranges'] == last['ocr_ranges']
            and opening['text'] == opening_text
            and (continuation_text is None or rest['text'] == continuation_text)
            and bool(rest['text']) and record['raw_text'] == opening['text'] + rest['text'])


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


def gutter_neighbors(spec, lineage, move):
    """Check a legacy OCR join across facing pages, independent of reading order."""
    donor, receiver = move['keys']
    fields = {'keys','box','note','quote','xyxy','gutter_neighbor'}
    if 'companions' in move:
        # On scan 300 the final column was segmented into the text and its
        # Chinese equivalent. Only the top box faces the short opposite stub.
        if len(move['companions']) != 1:
            return False
        fields.add('companions')
    if (donor == receiver or set(move) != fields
            or any(k not in spec['checks'] for k in (donor, receiver))):
        return False
    neighbor = move['gutter_neighbor']
    target, anchor = move['box'], neighbor['box']
    slots = lineage['slots']
    for box, owner in ((target, receiver), (anchor, donor)):
        if (not 0 <= box < len(lineage['ocr_regions']) or box in lineage['excluded']
                or [s['index_id'] for s in slots if box in s['ocr_boxes']] != [owner]):
            return False
    tail = [target]
    if 'companions' in move:
        fragment, = move['companions']
        other = fragment['box']
        if (not 0 <= other < len(lineage['ocr_regions']) or other in lineage['excluded']
                or [s['index_id'] for s in slots if other in s['ocr_boxes']] != [receiver]):
            return False
        a,b,x,y,x2,y2 = lineage['ocr_regions'][other]
        _,_,u,_,u2,v2 = lineage['ocr_regions'][target]
        if (not fragment['note'] or fragment['quote'] != lineage['ocr'][a:b]
                or fragment['xyxy'] != [x,y,x2,y2] or max(x,u) >= min(x2,u2)
                or not 0 <= y-v2 <= max(x2-x,u2-u)):
            return False
        tail.append(other)
    if not any(s['index_id'] == receiver and len(s['ocr_boxes']) > len(tail)
               and s['ocr_boxes'][-len(tail):] == tail for s in slots):
        return False
    a,b,*coords = lineage['ocr_regions'][anchor]
    if (not neighbor['note'] or neighbor['xyxy'] != coords or neighbor['quote'] != lineage['ocr'][a:b]
            or any(f['box'] == anchor for f in spec['checks'][donor].get('additional_boxes', []))):
        return False
    # Both characters must actually face each other at the inner edges of
    # the pinned spread. A matching text fragment elsewhere is insufficient.
    layout = json.loads(Path('config/extraction/printed-layout.json').read_bytes())[spec['source_id']]
    scan = str(spec['page'])
    if layout['images'][scan] != lineage['image_sha256']:
        return False
    right, left = layout['spreads'][scan]
    def column(box):
        _,_,x,y,x2,y2 = lineage['ocr_regions'][box]
        return (x+x2)/2, y, y2
    (lx,ly,lb), (rx,ry,rb) = sorted(map(column, (target,anchor)))
    top, bottom = max(ly,ry), min(lb,rb)
    if top >= bottom or not (left[0] <= lx <= left[1] < right[0] <= rx <= right[1]):
        return False
    for box in range(len(lineage['ocr_regions'])):
        x,y,y2 = column(box)
        if lx < x < rx and y < bottom and y2 > top and box not in lineage['excluded']:
            return False
    return True


_SUGOROKU_SCAN = '9197d580550d3ca4d97a768c23245697925e65afb8c0de93cd93b2278f9d7de1'


def tier_end_transfer(spec, lineage, move, key, old):
    """Check a lower-tier citation that jumped to the final upper-tier column."""
    if spec['page'] == 324:  # 無術 → 出京
        sha = '3f7e331b7f8aa15c47d9cf8653b47be055573c53bdd68725b216d1bd9e4970c6'
        columns = {
            'GENKAI:018422': ([215,216,217,214,218,219,220,221], '331050212548932815', [215,216,217,218,69], 1),
            'GENKAI:018389': ([66,67,65,68,69], '811252672244707867', [66,67,68], 1),
        }
        anchor, tail = 218, [69]
    elif spec['page'] == 332:  # 雌黃 → 白手, including the separate 白瓷器 box
        sha = 'a0505b7ac55f990e76008e2c994849b482b14cf2b0500a8824bfe11c31d886b5'
        columns = {
            'GENKAI:019071': ([166,167,168,169,170,171,244,245,246,247,248,249,250],
                              '225439075091875449', [166,167,168,169,48,49,244,245,246,248,249,250], 2),
            'GENKAI:019046': ([47,46,48,49], '223098172697147015', [47,46,50], 1),
        }
        anchor, tail = 169, [48,49]
    elif spec['page'] == 336:  # 凄 → 選 across the gutter
        sha = _SUGOROKU_SCAN
        columns = {
            'GENKAI:019312': ([300,301,176,175,177,178,179,180],
                              '1042541473108969507', [300,301,302,117,119,176,177,178,179,180], 1),
            'GENKAI:019287': ([114,115,113,116,117,118,119,121], '905327519605539002', [114,115,120,121], 1),
        }
        anchor, tail = 302, [117,119]
    elif spec['page'] == 337:  # 薄 → 賞翫 across the gutter
        sha = '1b9a8a6c87136eebf11811cb322295723716fdb29bee2811cd916465f340dd97'
        columns = {
            'GENKAI:019354': ([250,251,252,253,254,146,147,149,148],
                              '669015035918019994', [250,251,254,255,89,90,147,149,148], 1),
            'GENKAI:019337': ([83,82,84,85,86,87,88,89,90,93,94],
                              '722126221009692075', [83,84,85,86,88], 1),
        }
        anchor, tail = 255, [89,90]
    elif spec['page'] == 338:  # 啜 → 雀, last line of the right middle tier
        sha = '1eacf790ab32ff7403f1519b1bb8a69febc79b714f08794f73c49671e1528d37'
        columns = {
            'GENKAI:019412': ([264,265,263,165,164,166,167,168],
                              '633016697375460187', [264,265,266,267,110,165,167,168], 2),
            'GENKAI:019392': ([104,105,106,107,108,109,110], '543097071545877793', [104,105,106,107,108,109], 1),
        }
        anchor, tail = 267, [110]
    elif spec['page'] == 375:  # 貯 → 綰, from the left running head across the gutter
        sha = '47d0bddc7ff8c0c918255de39ddf8cb494ae738481addc8b2b9de319d670e163'
        columns = {
            'GENKAI:022208': ([258,259,260,261,262,263,264,265],
                              '115356479134119070', [258,259,260,261,262,263,265,266,267,139,140], 1),
            'GENKAI:022184': ([133,134,137,135,136,139,138,141,140,*range(144,157)],
                              '511754769611369829', [133,134,137,142,143,146,147,150,151,152,154,155,156], 3),
        }
        anchor, tail = 267, [139,140]
    elif spec['page'] == 376:  # 唾壺 → 竹子, which continues at the top of the left leaf
        sha = '94e19e43f5873cbf3e6678cf9ad0540706a6007b990c7e583de6b67087dd2409'
        columns = {
            'GENKAI:022286': ([286,287,288,289], '580756208729714442', [286,287,288,289,290,170], 1),
            'GENKAI:022264': ([169,168,170,175,176,177], '163647099727944119', [169,175,176,177], 1),
        }
        anchor, tail = 290, [170]
    else:
        return False
    fields = {'keys','box','note','quote','xyxy','tier_end'}
    if len(tail) > 1:
        fields.add('companions')
    if (lineage['image_sha256'] != sha or key not in columns or set(move) != fields
            or move['keys'] != list(columns) or move['tier_end'] != anchor
            or [move['box'], *(c['box'] for c in move.get('companions', []))] != tail
            or 'headword_index' in old):
        return False
    slots = {s['index_id']: s for s in lineage['slots'] if s.get('index_id') in columns}
    tiers = ('左頁上段','右頁中段') if spec['page'] in (336,337,338,375) else ('右頁下段','右頁上段')
    if spec['page'] == 376:
        tiers = ('左頁中段','右頁下段')
    for k, tier in zip(columns, tiers, strict=True):
        if (k not in spec['checks'] or k not in slots or slots[k]['category'] != tier
                or slots[k]['ocr_boxes'] != columns[k][0] or slots[k]['hold']):
            return False
    _, previous, cited, count = columns[key]
    expected = [tuple(lineage['ocr_regions'][i][:2]) for i in cited]
    return (old['id'] == previous and len(old['senses']) == count and
            all([(c['span_start'], c['span_end']) for c in s['citations']] == expected
                for s in old['senses']))


def split_tail_transfer(spec, lineage, move, old, *, donor):
    """On 327 OCR inserted 食中 between 殖民's two printed tiers."""
    if (spec['page'] != 327 or lineage['image_sha256'] !=
            '449d1fc6d31075d3b14bc75863dfc75e3517e996b78634dc5c77ee8b76010aa6'
            or move['keys'] != ['GENKAI:018710','GENKAI:018675']
            or move['recipient_part'] != 'GENKAI:018676' or move['box'] != 151
            or set(move) != {'keys','box','note','quote','xyxy','recipient_part'}
            or 'headword_index' in old or len(old['senses']) != 1):
        return False
    slots = {s['index_id']: s for s in lineage['slots']}
    for key, boxes in zip([*move['keys'], move['recipient_part']],
                          ([292,291,295], [145,146], [147,148,149,150,151,154,155]), strict=True):
        if key not in slots or slots[key]['hold'] or slots[key]['ocr_boxes'] != boxes:
            return False
    previous, cited = (('92554902590414274', [292,151,295]) if donor
                       else ('1056005109743057638', [145,146,147,148,149,150]))
    return (old['id'] == previous and
            [(c['span_start'], c['span_end']) for c in old['senses'][0]['citations']]
            == [tuple(lineage['ocr_regions'][i][:2]) for i in cited])


def transferred_box(spec,lineage,key,old,regions,current):
    """Reassign one inspected overlap, requiring both resulting records."""
    for move in spec.get('transfers',[]):
        left,right=move['keys']
        if key not in (left,right):
            continue
        ids=[s.get('index_id') for s in lineage['slots']]
        donors=move.get('donor_parts',[left])
        if (not donors or donors[0]!=left or not move['note'] or left not in ids or right not in ids
                or not 0<=move['box']<len(lineage['ocr_regions'])):
            return None
        if 'gutter_neighbor' in move:
            if 'headword_index' in old or not gutter_neighbors(spec, lineage, move):
                return None
        elif 'recipient_part' in move:
            if key != left or not split_tail_transfer(spec,lineage,move,old,donor=True):
                return None
        elif 'tier_end' in move:
            if not tier_end_transfer(spec, lineage, move, key, old):
                return None
        elif ids[ids.index(left):ids.index(right)]!=donors:
            return None
        if 'headword_index' in old:
            index=old['headword_index']
            if index.get('entry_id')!=key or 'header_binding' in index:
                return None
            # A single indexed donor keeps its own ID. The adjacent OCR
            # recipient must absorb precisely the inspected marginal reading.
            if key==left:
                if (len(donors)!=1 or not old.get('id') or move.get('indexed_donor')!=old['id']
                        or right not in spec['checks']):
                    return None
            elif len(donors)<2:
                if (not old.get('id') or move.get('indexed_recipient') != old['id']
                        or left not in spec['checks'] or 'indexed_donor' in move):
                    return None
        a,b,*coords=lineage['ocr_regions'][move['box']]
        if coords!=move['xyxy'] or lineage['ocr'][a:b]!=move['quote']:
            return None
        if key not in spec['checks']:
            # A merged recipient is checked against all its columns below.
            continue
        fragments=[move,*move.get('companions',[])]
        if len(fragments)>1 and (len(donors)!=1 or 'headword_index' in old
                                or any(k not in spec['checks'] for k in (left,right))):
            return None
        if any(f['box'] in lineage.get('excluded',[]) for f in fragments):
            return None
        moved=checked_additions({'additional_boxes':fragments},lineage,
                                regions if key==left else current)
        extras=checked_additions(spec['checks'][key],lineage,current)
        if not moved or extras is None or extras&regions or moved&extras:
            return None
        current=current-extras
        before,after=(regions,current) if key==left else (current,regions)
        if after and not moved&after and before==after|moved:
            return move
    return None


def _draft_transfer(old, record, slot, page, check):
    """Require a reviewed source interval and retain each draft in sense order."""
    from ..genkai_drafts import image_drafts, inflections
    key = slot['index_id']
    ref = page['lineage']
    if (record['source_segments'][0]['ocr_ranges'] != slot['ocr_ranges']
            or record['raw_text'] != page['raw_text'][slot['start']:slot['end']]):
        return False
    row = image_drafts(page['page']).get('entries', {}).get(key)
    if (not row or digest(canonical(row)) != check['draft_transfer']
            or row['quote'] != record['raw_text'] or len(row['senses']) != len(old['senses'])
            or any(not new['modern'].startswith(prior['definition_modern'])
                   for new, prior in zip(row['senses'], old['senses']))):
        return False
    ocr = ref['ocr']
    if page['page'] == 553 and key in ('GENKAI:034049', 'GENKAI:034050'):
        # Two まどふ columns share their endings but have different senses.
        # Only 償 has an example. Its OCR missed the dakuten of ツグノフ.
        boxes, head, pos, start, end, lo, hi, sha = {
            'GENKAI:034049': ([13,14,15], '惑', '自動・規・一', 114,159,137,159,
                              'ec6cd16b518a346662f1238fb391351c09554af7b8c705bd60868591d985cba0'),
            'GENKAI:034050': ([16,17,18,19], '償', '他動・規・一', 159,228,185,199,
                              '09f488cb0392a96b39de6ca232f58b18cad73b83ee2327a86a4555f3f1da7b35'),
        }[key]
        if (ref['image_sha256'] != '5470c28ffae208ac6dd5d4a32ccc3cd386cbdf5ea84936f74e13ae52b77371a1'
                or ref['ocr_sha256'] != '8906a41a656d979ba2c8158fa92ecc0acdb8d20d7c0a102a575d3e40eca094f9'
                or digest(canonical(old)) != sha or slot['ocr_boxes'] != boxes
                or slot['headword'] != head or slot['expected_fields']['part_of_speech'] != [pos]
                or old['original_text'].replace('\n','') != ocr[start:end]):
            return False
        prior, = old['senses']
        draft, = row['senses']
        corrected = ocr[lo:end] if head == '惑' else ocr[lo:end].replace('ツクノフ', 'ツグノフ', 1)
        return (prior['definition_original'] == ocr[lo:hi]
                and slot['definition'] == [draft['original']] == [corrected]
                and draft['modern'] == prior['definition_modern']
                and [v['text'] for v in inflections(row, old['reading'], {})]
                    == ['まどへ','まどは','まどひ'])
    if (page['page'], key) == (551, 'GENKAI:033981'):
        # The adjacent まづし (不味) has キ, not シキ. The older 貧
        # draft stops before 貧窮, whose final ナリ was misread as す.
        if (ref['image_sha256'] != '6423d911ca44ec05441f990b31e60e9c5e59080eff9e170b684901a5a59244d0'
                or ref['ocr_sha256'] != '3137caf4c001c139eef25e90acc074493fc29a99a60bcf7f4bca1e47f4c953fe'
                or digest(canonical(old)) != '1efbb30c70483a281552f493d25820b55ae53693c5f8c4c737807e64b6d88537'
                or slot['ocr_boxes'] != [210,211,212,213]
                or old['original_text'].replace('\n','') != ocr[2056:2108]):
            return False
        prior, = old['senses']
        draft, = row['senses']
        return (prior['definition_original'] == ocr[2076:2104]
                and ocr[2104:2108] == '貧窮す。'
                and slot['definition'] == [draft['original']] == [ocr[2076:2106] + 'ナリ。']
                and draft['modern'] == prior['definition_modern']
                and [v['text'] for v in inflections(row, old['reading'], {})]
                    == ['まづしき','まづしけれ','まづしく'])
    if (page['page'], key) == (487, 'GENKAI:029736'):
        # 果 and 泊 have identical kana and endings. Only 果 has these
        # two numbered senses. Keep both drafts while restoring the
        # examples, the ヌ of 死ヌ, and the final printed gloss 死.
        if (ref['image_sha256'] != '3db479c5d8123fec3eeb7b6d11d2a14f9e179751a97ec475a8646fbc85503fff'
                or ref['ocr_sha256'] != 'c3c9456dc8c4f185e045ee8bf83bdc34456506648d2d1161e9aecb45e8e7da65'
                or digest(canonical(old)) != '50edc84729851e3b937a6e5821f8b4ecc5873fac4ca44030bfc0fa254f342c0c'
                or slot['ocr_boxes'] != [61,62,60,63,64,65]
                or old['original_text'].replace('\n','') != ocr[665:755]
                or [s['original'] for s in row['senses']] != slot['definition']
                or [v['text'] for v in inflections(row, old['reading'], {})]
                   != ['はつる','はつれ','はて','はてよ']):
            return False
        first, second = old['senses']
        return (first['definition_original'] == ocr[694:711]
                and second['definition_original'] == ocr[729:732] == '死ス。'
                and slot['definition'] == [ocr[694:726].replace('年-', '年ー'),
                                           '死ヌ。' + ocr[732:754] + '死'])
    if (page['page'], key) == (483, 'GENKAI:029505'):
        # The third printed sense restores a stop absent from the OCR.
        if (ref['image_sha256'] != '40cc4a80fd7dc7c46fee792a9ab668b3999bb2c427fa92a579cfee26e2e6d23c'
                or ref['ocr_sha256'] != 'a71d95f7a57cae2fa76ff0d8bed35ca10ed45242abe4329576d6396c6f9be0c1'
                or digest(canonical(old)) != 'cc5c438f502a8c8656a94f95154353543d82171803fa050f3809a08bb41c5468'
                or slot['ocr_boxes'] != [*range(113,121),*range(122,139)]
                or old['original_text'].replace('\n','') != ocr[1061:1173]+ocr[1176:1495]
                or [s['original'] for s in row['senses']] != slot['definition']
                or [v['text'] for v in inflections(row, old['reading'], {})]
                   != ['はしたなき','はしたなけれ','はしたなく']):
            return False
        for i,(sense, new) in enumerate(zip(old['senses'], row['senses'], strict=True)):
            cited = ''.join(ocr[c['span_start']:c['span_end']] for c in sense['citations'])
            if cited != sense['definition_original']:
                return False
            if i == 2:
                cited = cited.replace('不都合ナリアサマシ', '不都合ナリ。アサマシ')
            if not new['original'].startswith(cited):
                return False
        return True
    if (page['page'] != 479 or key != 'GENKAI:029241'
            or ref['image_sha256'] != 'd91a3db9587384894fd487d8553bc101d021cdaf49b8cc0a8f2e51a862258ec5'
            or ref['ocr_sha256'] != '13ebcbf471709899103a770555471695dcc34be1545fcc9dc1f3319776be8fb2'
            or digest(canonical(old)) != '1e736317b31ca85d25bdbfc69a800a8a152555b8dbeeee7c934de681aad97945'
            or slot['ocr_boxes'] != list(range(37,43))):
        return False
    sense, = old['senses']
    added, = row['senses']
    return (old['original_text'].replace('\n','') == ocr[388:432]
            and sense['definition_original'] == ocr[404:419]
            and added['original'] == ocr[404:432].replace('〓','ヿ')
            and added['original'].endswith('○ハカナクナル。死ヌ。'))


def _reread_prefix(old, page, record, check):
    """Reopen the held head only after rechecking the original two-column split."""
    from .importer import prepare_import
    ref = page['lineage']
    tail = check['published_tail']
    if (page['page'] != 478 or tail['index_id'] != 'GENKAI:029212'
            or 'parent_interval' not in ref or len(ref['slots']) != 1):
        return False
    proof = review_spec(page['page'])['retained_prefixes'][tail['index_id']]
    slot, = ref['slots']
    if (not slot.get('reread') or slot['index_id'] != proof['held']['index_id']
            or slot['ocr_boxes'] != proof['held']['boxes']
            or tail['record_sha256'] != proof['record_sha256']
            or record['raw_text'] != page['raw_text']
            or record['source_segments'][0]['ocr_ranges'] != slot['ocr_ranges']):
        return False
    parent = prepare_import(tail['run_id'])
    full, = parent['pages']
    first, = [s for s in full['lineage']['slots'] if s['index_id'] == slot['index_id']]
    second, = [r for r in parent['records'] if r['record_sha256'] == tail['record_sha256']]
    return (ref['parent_interval'] == dict(start=first['start'],end=first['end'],
                sha256=full['input_sha256'], version=parent['parameters']['profile']['version'])
            and first['ocr_ranges'] == slot['ocr_ranges']
            and retained_prefix_matches(full, second, tail['index_id'], old))


def verified_held_suffix(page, old, slot, record, check, regions):
    """Account for a neighbouring held heading inside a single old OCR row.

    The redirect follows the first printed heading. The full old row remains
    archived and all the second heading's boxes stay on its own held slot.
    """
    ref = page['lineage']
    slots = ref['slots']
    i = slots.index(slot)
    if (not regions or 'parent_interval' in ref or 'headword_index' in old or old.get('forms')
            or len(old['senses']) != 1 or i+1 >= len(slots)
            or not old['extraction_id'].startswith(f"992954_{page['page']}_")
            or set(check) != {'previous_id','previous_sha256','quote_sha256','headword',
                              'record_sha256','held_suffix','margin'}
            or record['record_sha256'] != check['record_sha256']
            or record['raw_text'] != page['raw_text'][slot['start']:slot['end']]
            or record['source_segments'][0]['ocr_ranges'] != slot['ocr_ranges']):
        return False
    tail = slots[i+1]
    pin = check['held_suffix']
    if (not tail['hold'] or pin['reason'] != tail['hold'] or not pin['note'].strip()
            or pin['index_id'] != tail['index_id'] or tail['headword'] != pin['headword']
            or tail['headword'] == slot['headword'] or tail['category'] != slot['category']
            or tail['start'] != slot['end']+2 or page['raw_text'][slot['end']:tail['start']] != '\n\n'
            or pin['quote_sha256'] != digest(page['raw_text'][tail['start']:tail['end']].encode())
            or pin['boxes'] != tail['ocr_boxes']):
        return False
    boxes = slot['ocr_boxes'] + tail['ocr_boxes']
    if (not slot['ocr_boxes'] or not tail['ocr_boxes'] or len(set(boxes)) != len(boxes)
            or set(boxes).intersection(ref['excluded'])
            or any(m['box'] not in ref['excluded'] for m in check['margin'])):
        return False
    spans = slot['ocr_ranges'] + tail['ocr_ranges']
    if [s['box'] for s in spans] != boxes or any(
            (s['char_start'], s['char_end']) != tuple(ref['ocr_regions'][s['box']][:2]) for s in spans):
        return False
    body = {(s['char_start'], s['char_end']) for s in spans}
    first_cite = old['senses'][0]['citations'][0]
    if (first_cite['span_start'],first_cite['span_end']) != tuple(ref['ocr_regions'][boxes[0]][:2]):
        return False
    margin = checked_additions({'additional_boxes':check['margin']}, ref, regions)
    if 'cited_pos' in pin:
        # On scan 548 the legacy quote took only the parenthesized 名
        # from the next column. Do not credit it with the heading or gloss.
        if (page['page'] != 548 or slot['index_id'] != 'GENKAI:033809'
                or tail['index_id'] != 'GENKAI:033810' or tail['hold'] != '次コマへ続く'
                or tail['ocr_boxes'] != [338,339,340,341,342]
                or tail['expected_fields'].get('part_of_speech') != ['名']
                or slot['ocr_boxes'] != [329,330,331,327,328,334,332,333,335,336,337]
                or ref['image_sha256'] != '4002e34f680d5e4aeafd9b167e37e03bcb35e0e08ca21c71ffb6471678583069'
                or ref['ocr_regions'][339] != [3331,3335,831,2340,873,2416]
                or pin['cited_pos']['box'] != 339 or margin != set()
                or [v['box'] for v in pin.get('ruby', [])] != [327,328,332,333]):
            return False
        main = {tuple(ref['ocr_regions'][i][:2]) for i in slot['ocr_boxes']}
        pos = checked_additions({'additional_boxes':[pin['cited_pos']]}, ref, regions)
        ruby = checked_additions({'additional_boxes':pin['ruby']}, ref, main)
        return (pos is not None and ruby is not None and len(body) == len(boxes)
                and regions == (main - ruby) | pos)
    # The old ほん citation joined 品 and 本 but omitted the two tiny
    # readings beside 位 and 本. Keep both in their respective image spans.
    ruby = set()
    if 'ruby' in pin:
        if (page['page'] != 542 or slot['index_id'] != 'GENKAI:033456'
                or tail['index_id'] != 'GENKAI:033457' or tail['hold'] != '次コマへ続く'
                or slot['ocr_boxes'] != [343,344,342,345,346,347]
                or tail['ocr_boxes'] != [349,348,350]
                or [b['box'] for b in pin['ruby']] != [342,348]
                or ref['ocr_regions'][342] != [3191,3192,1120,2808,1152,2841]
                or ref['ocr_regions'][348] != [3252,3255,929,2755,958,2803]):
            return False
        ruby = checked_additions({'additional_boxes':pin['ruby']}, ref, body)
        if ruby is None:
            return False
    return (margin is not None and body.isdisjoint(margin) and regions == (body - ruby) | margin
            and len(body) == len(boxes))


def reviewed_overlap(old, record, entry, page, *, margin_review=None):
    """A correction must cover exactly the same NDL boxes as the previous OCR."""
    if not page or 'lineage' not in page or len(record['source_segments']) != 1:
        return None
    # The header publisher pins both the original OCR row and its indexed
    # sense. Reject the correction during preview, before the DB trigger.
    if 'header_binding' in old.get('headword_index', {}):
        return None
    spec=margin_review or interval_review(page)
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
    if 'held_suffix' in check:
        return audit if verified_held_suffix(page, old, slot, record, check, regions) else None
    if 'published_tail' in check:
        return audit if _reread_prefix(old, page, record, check) else None
    if 'draft_transfer' in check:
        return audit if _draft_transfer(old, record, slot, page, check) else None
    if 'end_margins' in check:
        return audit if end_margins_match(old,page,spec,entry['key']) else None
    if 'next_opening' in check:
        return audit if margin_review and next_opening_matches(old,page,spec,entry['key']) else None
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
        if regions-removed==current-additions:
            return audit
        move=transferred_box(spec,lineage,entry['key'],old,regions-removed,current)
        # A recipient can also end at a printed rule (京 → 卿, scan 201).
        # Only excluded running heads have been removed. Require both sides
        # of the single transfer in finalize_transfers before redirecting.
        if move and not move.get('donor_parts'):
            return {**audit,'transfer':move}
        return None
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


def retained_prefix_matches(page, record, key, old):
    """Verify later heads independently without redirecting the held first one."""
    if not page or 'headword_index' in old or len(record['source_segments']) != 1:
        return False
    ref = page['lineage']
    spec = interval_review(page)
    if page['page'] == 475 and key == 'GENKAI:028964':
        pin = spec.get('retained_prefix')
        image = 'f8a4d9e313099f50bac33f43da8a10d9987d62ba6672ebde88dc13b09612890c'
        ocr = '56798534ab8664614274fc3b0e3b48ce664ff8a9f5c3b55c3f3389a4a5a416e8'
        previous, count, pos = '81855455089997988', 1, 81
        head, reading = '貝多羅葉', 'バイタラ-えふ'
        prefix, body = list(range(307,313)), [*range(313,321),322]
        added = 322
    elif page['page'] == 501 and key == 'GENKAI:030626':
        pin = spec.get('retained_prefixes', {}).get(key)
        image = '18223cadedfe8d6022c59501b8445896fcb973d4114a22d150f43ac1b94cb3f4'
        ocr = 'c55a837d67f139b490f0603cb5932d0b8463766f37c7a83dbe9f92984e6ced41'
        previous, count, pos = '521759825051214221', 1, 11
        head, reading = 'ヒイホン', 'ヒイホン'
        prefix, body, added = [70,71], [73,74,75,72], 72
    elif page['page'] == 532 and key in ('GENKAI:032782', 'GENKAI:032783'):
        pin = spec.get('retained_prefixes', {}).get(key)
        image = 'b9fa440edb2913caef00aa1973f5b49802995068b2b6e8a4f3dc0b986274e021'
        ocr = 'a0fd05f45a9a6bbe1995ad15669c7ad4c11635f484821fcd5bb32412f2e4c798'
        previous, count, pos = '424576994916644815', 2, 69
        prefix = [275,276,277,274,278]
        head, reading, body = {
            'GENKAI:032782': ('平方', 'へい-はう', [279,280,281,282]),
            'GENKAI:032783': ('兵法', 'へい-はふ', [283,284,285,286,287]),
        }[key]
        added = None
    elif page['page'] == 478 and key in ('GENKAI:029212', 'GENKAI:029232'):
        pin = spec.get('retained_prefixes', {}).get(key)
        image = 'cce1f2490d427e69582d474ef7e47e2ef396a8c3c62f6a5cba35fb46d657b64b'
        ocr = 'fb3f5050d1101e6854a32952e9adb02672b26f023fc79d22abdce45c507d186f'
        if key == 'GENKAI:029212':
            previous, count, pos = '548349953161075210', 2, 47
            head, reading = '馬鹿', 'バカ'
            prefix, body = [253,254,255], list(range(256,268))
            added = 256  # the small mark above バカ was absent from both old citations
        else:
            previous, count, pos = '829782733193037200', 3, 67
            head, reading = '博士', 'はか-せ'
            prefix, body = list(range(353,357)), list(range(357,366))
            added = None
    else:
        return False
    if (not pin or not pin['note'] or 'parent_interval' in ref
            or old['id'] != previous or len(old['senses']) != count
            or spec['status'] != 'ai_unreviewed' or spec['source_id'] != '992954'
            or spec['page'] != page['page'] or pin['previous_id'] != old['id']
            or digest(canonical(old)) != pin['previous_sha256']
            or record['record_sha256'] != pin['record_sha256']
            or ref['image_sha256'] != spec['image_sha256']
            or ref['image_sha256'] != image or ref['ocr_sha256'] != ocr
            or len(ref['slots']) <= pos + 2):
        return False
    block = ref['slots'][pos:pos+3]
    first, second, third = block
    index = 1
    original_boxes = [i for i in prefix+body if i != added]
    if page['page'] == 532:
        # Both old citations include all of 平方, then only the POS of
        # the following head. Check both complete columns in print order.
        if (len(ref['slots']) <= pos+3 or first['index_id'] != 'GENKAI:032781'
                or [s['index_id'] for s in block[1:]] != ['GENKAI:032782','GENKAI:032783']
                or [s['ocr_boxes'] for s in block[1:]] != [[279,280,281,282],[283,284,285,286,287]]
                or any(s['category'] != '左頁下段' for s in block)
                or any(s['hold'] for s in block[1:]) or not pin.get('adjacent')
                or not first['end'] <= second['start'] < second['end'] == third['start']
                or not third['start'] < third['end'] <= ref['slots'][pos+3]['start']):
            return False
        index = 1 if key == second['index_id'] else 2
        original_boxes = [275,276,277,278,279,281,282,280,284]
    target, after = ref['slots'][pos+index:pos+index+2]
    proofs = [(first, pin['held']), (target, pin['target'])]
    if page['page'] == 532:
        proofs.append((block[3-index], pin['adjacent']))
    span, = record['source_segments']
    number = int(key[7:])
    if (first['index_id'] != f'GENKAI:{number-index:06d}' or not first['hold']
            or first['hold'] != pin['held']['reason'] or target['hold']
            or first['reading'][0].replace('-', '') != old['reading']
            or target['index_id'] != key or target['headword'] != head
            or target['reading'] != [reading] or after['index_id'] != f'GENKAI:{number+1:06d}'
            or not first['end'] <= target['start'] < target['end'] <= after['start']
            or first['ocr_boxes'] != prefix or target['ocr_boxes'] != body
            or span['ocr_ranges'] != target['ocr_ranges']
            or (span['char_start'],span['char_end']) != (target['start'],target['end'])
            or span['evidence_kind'] != 'image_transcription_unreviewed'
            or record['raw_text'] != page['raw_text'][target['start']:target['end']]):
        return False
    regions = ref['ocr_regions']
    for slot, proof in proofs:
        text = page['raw_text'][slot['start']:slot['end']]
        if (slot['index_id'] != proof['index_id'] or slot['ocr_boxes'] != proof['boxes']
                or digest(text.encode()) != proof['quote_sha256']
                or [(r['box'],r['char_start'],r['char_end']) for r in slot['ocr_ranges']]
                   != [(i,*regions[i][:2]) for i in slot['ocr_boxes']]):
            return False
    original = [tuple(regions[i][:2]) for i in original_boxes]
    if (legacy_ranges(old, ref, spec) != set(original)
            or any([(c['span_start'],c['span_end']) for c in sense['citations']] != original
                   for sense in old['senses'])):
        return False
    if added is None:
        return 'completion' not in pin
    extra = {tuple(regions[added][:2])}
    mark = pin.get('completion')
    # The omitted ruby フ sits alongside 被風, not at the end of the gloss.
    ruby = (page['page'] == 501 and added == 72 and regions[72] == [756,757,3663,1539,3693,1572]
            and ref['ocr'][756:757] == 'フ' and record['raw_text'] == 'ヒイホン(名)被風ノ唐音。')
    return bool(mark and mark['box'] == added
                and checked_additions({'additional_boxes':[mark]}, ref, extra) == extra
                and (ruby or added == body[0] or record['raw_text'].endswith(mark['quote'])))


def separate_kana_entry(page, record, key, namesakes, records):
    """A kana abbreviation can share a reading with several kanji headings.

    Each earlier OCR citation must belong to a different, fully checked
    printed heading. This proof does not authorize editing any namesake.
    """
    if not page or 'lineage' not in page or not namesakes:
        return False
    spec = interval_review(page)
    pin = spec.get('kana_homonyms', {}).get(key)
    if (not pin or not pin['note'] or sorted(namesakes) != sorted(pin['owners'])
            or pin['record_sha256'] != record['record_sha256']):
        return False
    ref = page['lineage']
    slots = {s['index_id']: s for s in ref['slots']}
    slot = slots.get(key)
    span, = record['source_segments']
    if (not slot or slot['hold'] or slot['ocr_ranges'] != span.get('ocr_ranges')
            or slot['ocr_boxes'] != pin['boxes'] or not slot['ocr_boxes']
            or (slot['start'],slot['end']) != (span['char_start'],span['char_end'])
            or record['raw_text'] != page['raw_text'][slot['start']:slot['end']]
            or slot['headword'] != record['fields']['reading'][0]['text']
            or not all('ぁ' <= ch <= 'ゖ' for ch in slot['headword'])):
        return False
    seen = set(slot['ocr_boxes'])
    margins = pin.get('owner_margins', {})
    # The unframed shell name ばい has three separately framed namesakes.
    # An unpublished sibling can prove separation only through its original
    # complete citation. It must never become a redirect or supply a gloss.
    held = pin.get('held_owner')
    if held and (page['page'] != 475 or key != 'GENKAI:028886'
                 or spec['image_sha256'] != ref['image_sha256']
                 or held['previous_id'] != '208668956335741774'
                 or held['index_id'] != 'GENKAI:028888' or held['boxes'] != [33,34,35]
                 or pin['owners'].get(held['previous_id']) != held['index_id']
                 or set(pin['owners'].values()) != {'GENKAI:028887','GENKAI:028888','GENKAI:028889'}
                 or margins):
        return False
    if not set(margins) <= set(namesakes):
        return False
    for previous, owner in pin['owners'].items():
        old = namesakes[previous]
        sibling = slots.get(owner)
        if (not sibling or 'headword_index' in old
                or sibling['headword'] == slot['headword'] or not sibling['ocr_boxes']
                or seen.intersection(sibling['ocr_boxes'])):
            return False
        if held and previous == held['previous_id']:
            text = page['raw_text'][sibling['start']:sibling['end']]
            if (owner in records or not sibling['hold'] or sibling['hold'] != held['reason']
                    or sibling['ocr_boxes'] != held['boxes'] or sibling['reading'] != ['ばい']
                    or digest(text.encode()) != held['quote_sha256']
                    or old['id'] != previous or digest(canonical(old)) != held['previous_sha256']
                    or legacy_ranges(old, ref, spec) != {tuple(ref['ocr_regions'][i][:2]) for i in held['boxes']}):
                return False
            seen.update(sibling['ocr_boxes'])
            continue
        if owner not in records:
            return False
        audit = reviewed_overlap(old, records[owner], {'key':owner}, page)
        if not audit or 'transfer' in audit:
            return False
        # 鳴 on 455 includes a running head between its two tiers. Require
        # independent pins for exactly the discarded margin, never body text.
        if previous in margins:
            margin = audit.get('margin')
            if (not margin or margins[previous] != margin or audit.get('additional_boxes')
                    or audit.get('box_review') != margin
                    or any(b['box'] not in ref['excluded'] or b['box'] in seen for b in margin)):
                return False
            seen.update(b['box'] for b in margin)
        elif audit.get('margin'):
            return False
        seen.update(sibling['ocr_boxes'])
    return True


def finalize_transfers(items,hold):
    """A donor must be the recipient's only extra overlap. Archive both or neither."""
    by_key={i['detail']['headword_index']['entry_id']:i for i in items}
    if len(by_key)!=len(items):
        raise ValueError('Duplicate index identity in transfer plan')
    rejected=set()
    for key,item in by_key.items():
        audit=item.get('redirect',item.get('indexed_transfer',{}))
        if 'transfer' not in audit:
            continue
        left,right=audit['transfer']['keys']
        source=by_key.get(left,{})
        donor=source.get('redirect',source.get('indexed_transfer',{}))
        receiver=by_key.get(right,{})
        recipient=receiver.get('redirect',receiver.get('indexed_transfer',{}))
        if (donor.get('transfer')!=audit['transfer'] or recipient.get('transfer')!=audit['transfer']
                or ('indexed_recipient' in audit['transfer'] and (
                    'indexed_transfer' not in receiver or 'redirect' not in source
                    or audit['transfer']['indexed_recipient']!=recipient['previous_id']
                    or receiver['detail']['id']!=recipient['previous_id']))
                or ('indexed_donor' in audit['transfer'] and (
                    'indexed_transfer' not in source or 'redirect' not in receiver
                    or audit['transfer']['indexed_donor']!=donor['previous_id']
                    or source['detail']['id']!=donor['previous_id']))
                or donor.get('parts',[left])!=audit['transfer'].get('donor_parts',[left])
                or donor.get('transfer_sha256',donor['audit_sha256'])!=recipient.get('transfer_sha256',recipient['audit_sha256'])
                or donor['previous_id']==recipient['previous_id']
                or by_key.get(audit['transfer'].get('recipient_part',right),{}).get('overlaps')
                   != [donor['previous_id']]):
            # Either side may be split. Reject it together with all its children.
            for child in audit.get('parts',[key]):
                rejected.add(child)
                hold(by_key[child]['record'],'incomplete_ocr_transfer',[audit['previous_id']])
    return [item for key,item in by_key.items() if key not in rejected]


_SUGIHARA_SCAN = '9052fd3931cb630741f841f3c8738c0b4fcbfac9fab7addfb3200b17a3eede1c'
_SUGIHARA_PARTS = [[68,69,70,71,72], [58,59,60,61,63,64,65,66,67]]
_SUGIHARA_CITED = [68,67,69,70,71,72]


def _sugihara_transfer(spec, lineage, move, old, donor):
    """Column 61 interrupts 好. Its continuation 67 was cited under 透額."""
    lower = [f'GENKAI:{n:06}' for n in range(19240,19244)]
    upper = ['GENKAI:019223','GENKAI:019222']
    if (spec['source_id'] != '992954' or spec['status'] != 'ai_unreviewed'
            or spec['image_sha256'] != _SUGIHARA_SCAN or lineage['image_sha256'] != _SUGIHARA_SCAN
            or set(move) != {'keys','donor_parts','recipient_parts','recipient_part','box',
                             'note','xyxy','quote','companions'}
            or move['keys'] != [lower[0],upper[0]] or move['donor_parts'] != lower
            or move['recipient_parts'] != upper or move['recipient_part'] != upper[1]
            or move['box'] != 61 or move['companions'] != []
            or 'headword_index' in old or len(old['senses']) != 1):
        return False
    slots = [s for s in lineage['slots'] if s.get('index_id') in upper + lower]
    if ([s['index_id'] for s in slots] != upper[::-1] + lower or any(s['hold'] for s in slots)
            or [s['category'] for s in slots] != ['右頁上段','右頁中段','右頁下段'] + ['左頁上段']*3
            or [s['ocr_boxes'] for s in slots] != _SUGIHARA_PARTS[::-1] + [
                [166,167,165,168,169,170,171,172,173,175,177,176],
                [178,179,181,180,182,183,184],
                [186,187,189,185,188,190,191,193,194,192,195,197,198,196,199,200,201],
                [203,204,202,205,206,207,208]]):
        return False
    if donor:
        previous = '51069066132582308'
        boxes = [166,167,169,170,171,61,175,177,176,179,181,182,183,184,187,189,
                 190,191,193,194,195,197,198,199,200,201,203,202,206,207,208]
    else:
        previous, boxes = '811582306456368177', _SUGIHARA_CITED
    return (old['id'] == previous and
            [(c['span_start'],c['span_end']) for c in old['senses'][0]['citations']]
            == [tuple(lineage['ocr_regions'][i][:2]) for i in boxes])


def _sugoroku_transfer(spec, lineage, move, old, donor):
    """The left lower tier continues 雙六, not the facing page's 助郷."""
    right, left, game = 'GENKAI:019297', 'GENKAI:019322', 'GENKAI:019323'
    tail = [303,304,305,306,307,308,310,311,312,313,314,315,316,317]
    if (spec['source_id'] != '992954' or spec['status'] != 'ai_unreviewed'
            or spec['image_sha256'] != _SUGOROKU_SCAN or lineage['image_sha256'] != _SUGOROKU_SCAN
            or set(move) != {'keys','donor_parts','recipient_parts','recipient_part','box',
                             'note','xyxy','quote','companions'}
            or move['keys'] != [right,left] or move['donor_parts'] != [right]
            or move['recipient_parts'] != [left,game] or move['recipient_part'] != game
            or [move['box'], *(c['box'] for c in move['companions'])] != tail
            or 'headword_index' in old or len(old['senses']) != 1):
        return False
    slots = [s for s in lineage['slots'] if s.get('index_id') in (right,left,game)]
    if ([s['index_id'] for s in slots] != [right,left,game] or any(s['hold'] for s in slots)
            or [s['category'] for s in slots] != ['右頁下段','左頁中段','左頁中段']
            or [s['ocr_boxes'] for s in slots] != [
                [171,172,173,174], [229,230,228,231],
                [232,233,234,235,303,304,305,306,308,307,310,309,311,312,313,314,315,316,317]]):
        return False
    previous, boxes = (('1010504961986851825', [171,172,173,174] + tail) if donor
                       else ('930227966434234084', range(229,237)))
    return (old['id'] == previous and
            [(c['span_start'],c['span_end']) for c in old['senses'][0]['citations']]
            == [tuple(lineage['ocr_regions'][i][:2]) for i in boxes])


_SUMU_SCAN = 'd3b8f1255e886e578c9ca8c70310b29fe33ba367f8c751b6e848ee76202cea44'
_SUMU_PARTS = [[160,161,162,163,164,165,167,166,168,169,170,171,172,173,174,176,175,177,178,179,180],
               [55,56,57,59,60]]
_SUMU_CITED = [160,161,162,163,164,166,167,168,170,171,172,173,174,56,57,179,180]


_GENKAI_438_SCAN = '830dd240be88cc141b6cb01757673b6303094b99f8fbef325ea7f7656d2b6bd8'


def _column_transfer(spec, lineage, move, old, donor):
    """Check the original citations on both sides of a column transfer."""
    if spec['page'] == 438:
        # The continuation of 問屋 was cited between 茶蘼 and 問合.
        sha = _GENKAI_438_SCAN
        first, second, source = 'GENKAI:026454', 'GENKAI:026431', 'GENKAI:026430'
        target, moved = first, [178]
        order = [source, second, first]
        tiers = ['右頁中段', '右頁下段', '左頁上段']
        regions = [list(range(102,111)), list(range(112,117)),
                   [298,299,300,296,297,301,178,179,180,181,182]]
        previous, count, boxes = (
            ('254080564241429331', 1, [102,103,105,106,107,110,178,115,116])
            if donor else ('449759605893130560', 1, [298,299,300,301,302,180,181,182]))
    elif spec['page'] == 343:
        # The last column of 磨臼 was merged into the five senses of 擦.
        sha = '48d87bea272330bdb1645a4257cff9330c3f2b78acd90438fdda47e2f8ed5b54'
        first, second, source = 'GENKAI:019694', 'GENKAI:019716', 'GENKAI:019715'
        target, moved = first, [52]
        order = [first, source, second]
        tiers = ['右頁上段','右頁下段','左頁上段']
        regions = [[*range(44,53),54,56,55], list(range(161,177)), [177,178,179]]
        previous, count, boxes = (
            ('1125895364589679490', 1, [*range(161,169),52,*range(173,180)])
            if donor else ('73982367393794578', 1, [44,45,46,50,51,53,54,56]))
    elif spec['page'] == 342:
        sha = _SUMU_SCAN
        first, second, source = 'GENKAI:019643', 'GENKAI:019629', 'GENKAI:019672'
        target, moved = first, [176,178]
        order = [second, first, source]
        tiers = ['右頁上段','右頁下段','左頁中段']
        regions = [*_SUMU_PARTS[::-1], [296,297,298,299,300,301]]
        previous, count, boxes = (
            ('460127179376770552', 1, [296,297,298,299,301,302,176,178])
            if donor else ('619669185219069848', 5, _SUMU_CITED))
    else:
        sha = 'c4d5b169712f7f543acea6a0c467e61689d172ce8df2b390130df8bf22649b9b'
        first, second, source = 'GENKAI:019579', 'GENKAI:019580', 'GENKAI:019597'
        target, moved = second, [120,121]
        order = [first, second, source]
        tiers = ['右頁中段','右頁中段','左頁上段']
        regions = [[115,116,117], [119,118,120,121],
                   [271,272,273,275,274,276,180,181,179,182,183,184,185,186,187]]
        previous, count, boxes = (
            ('985574766747227410', 3, [271,272,273,275,276,277,278,120,121,180,181,182,183,184,186,187])
            if donor else ('510019039375648792', 1, [115,116,117,119]))
    donors, recipients = ([source, second], [first]) if spec['page'] in (343,438) else ([source], [first, second])
    if (spec['source_id'] != '992954' or spec['status'] != 'ai_unreviewed'
            or spec['image_sha256'] != sha or lineage['image_sha256'] != sha
            or set(move) != {'keys','donor_parts','recipient_parts','recipient_part','box',
                             'note','xyxy','quote','companions'}
            or move['keys'] != [source, first] or move['donor_parts'] != donors
            or move['recipient_parts'] != recipients or move['recipient_part'] != target
            or [move['box'], *(c['box'] for c in move['companions'])] != moved
            or 'headword_index' in old):
        return False
    slots = [s for s in lineage['slots'] if s.get('index_id') in order]
    if ([s['index_id'] for s in slots] != order or any(s['hold'] for s in slots)
            or [s['category'] for s in slots] != tiers
            or [s['ocr_boxes'] for s in slots] != regions):
        return False
    expected = [tuple(lineage['ocr_regions'][i][:2]) for i in boxes]
    return (old['id'] == previous and len(old['senses']) == count and all(
        [(c['span_start'], c['span_end']) for c in s['citations']] == expected for s in old['senses']))


def split_tier_transfer(spec, lineage, move, old, *, donor):
    """Validate both split groups when a column was cited under another tier."""
    if spec['page'] in (341, 342, 343, 438):
        return _column_transfer(spec, lineage, move, old, donor)
    if spec['page'] == 335:
        return _sugihara_transfer(spec, lineage, move, old, donor)
    if spec['page'] == 336:
        return _sugoroku_transfer(spec, lineage, move, old, donor)
    lower = ['GENKAI:019129', 'GENKAI:019130']
    upper = ['GENKAI:019107', 'GENKAI:019108', 'GENKAI:019109']
    if (spec['page'] != 333 or spec['source_id'] != '992954'
            or lineage['image_sha256'] != '19147925926be07a99e43a9306fa58b0445d3e5339bb5e09f660c0a15d8541c3'
            or spec['image_sha256'] != lineage['image_sha256'] or spec['status'] != 'ai_unreviewed'
            or set(move) != {'keys','donor_parts','recipient_parts','recipient_part','box',
                             'note','xyxy','quote','companions'}
            or move['keys'] != [lower[0], upper[0]] or move['recipient_part'] != upper[1]
            or move['donor_parts'] != lower or move['recipient_parts'] != upper
            or [move['box'], *(c['box'] for c in move['companions'])] != [174,175]
            or 'headword_index' in old or len(old['senses']) != 1):
        return False
    slots = [s for s in lineage['slots'] if s.get('index_id') in upper + lower]
    if ([s['index_id'] for s in slots] != upper + lower or any(s['hold'] for s in slots)
            or [s['category'] for s in slots] != ['右頁上段','右頁上段','右頁中段','右頁下段','右頁下段']
            or [s['ocr_boxes'] for s in slots] != [
                list(range(160,168)), list(range(168,176)), [20,18,19,21,22,23,24,25,26,27,28,29],
                [143,144,145], [146,147,148,149,150,151,152,303,304,305]]):
        return False
    if donor:
        previous, boxes = '871754634253748439', [143,144,145,147,174,175,303,305]
    else:
        previous = '734070361651067800'
        boxes = [160,161,162,163,165,166,167,168,169,170,171,172,173,17,19,20,21,22,24,26,28,29]
    return (old['id'] == previous and
            [(c['span_start'],c['span_end']) for c in old['senses'][0]['citations']]
            == [tuple(lineage['ocr_regions'][i][:2]) for i in boxes])


def _alternating_hi_columns(page, old, group, positions):
    """The old 梭 citation extends over two held columns and a second 楲."""
    ref = page['lineage']
    if (page['page'] != 500 or old['id'] != '557035729697632857'
            or ref['image_sha256'] != '904876c967df1c20397df8a5892a6fea441fdd304e0a2d89cbbfb27cf15fbe2b'
            or ref['ocr_sha256'] != '924dc030b33473c5959b1ec14c196c976ca7b0dcac1629cade6c0350f6cff376'
            or positions != [42, 44] or len(old['senses']) != 2 or group['margin']
            or [b['box'] for b in group['additional_boxes']] != [205, 210]):
        return None
    original = [206,207,208,209,211,212,213,214,215,217,218,219,223,224,*range(225,243)]
    regions = ref['ocr_regions']
    expected = [tuple(regions[i][:2]) for i in original]
    if any([(c['span_start'], c['span_end']) for c in sense['citations']] != expected
           for sense in old['senses']):
        return None
    boxes = [[206,207,208,209,205,211,210], [212,213,214,215,217,216,218,219,223,220,221,222,224],
             list(range(225,231)), list(range(231,243))]
    slots = ref['slots'][42:46]
    if (len(slots) != 4 or [s['hold'] for s in slots] != ['', '和名抄の引用を再確認', '', '本文保留']
            or [s['headword'] for s in slots] != ['梭','楲','楲','樋']
            or any(a['end'] + 2 != b['start'] for a,b in zip(slots,slots[1:]))):
        return None
    held, retained = [], set()
    for n, (slot, ids) in enumerate(zip(slots, boxes, strict=True), 30593):
        if (slot['index_id'] != f'GENKAI:{n:06d}' or slot['category'] != '左頁中段'
                or slot['reading'] != ['ひ'] or slot['ocr_boxes'] != ids
                or [(r['box'],r['char_start'],r['char_end']) for r in slot['ocr_ranges']]
                != [(i,*regions[i][:2]) for i in ids]):
            return None
        if slot['hold']:
            text = page['raw_text'][slot['start']:slot['end']]
            held.append(dict(index_id=slot['index_id'], boxes=ids, reason=slot['hold'],
                             quote_sha256=digest(text.encode())))
            retained.update(tuple(regions[i][:2]) for i in ids if i in original)
    return retained if held == group['held_interval'] else None


def _held_interval(page, old, group, positions):
    """Keep the separately pinned column of a reviewed merge on hold."""
    ref = page['lineage']
    if set(group) != {'parts','note','previous_sha256','additional_boxes','margin','held_interval'}:
        return None
    if page['page'] == 500:
        return _alternating_hi_columns(page, old, group, positions)
    if page['page'] == 525:
        # Both 藤 senses have the same whole-column citations in the OCR.
        # The final five ranges belong to the next, independently held head.
        if (old['id'] != '755507801449534270' or positions != [37]
                or ref['image_sha256'] != 'd18f5dbb19aa86a1516b609560771fb92113d511c8de402343e1d60f995ff32c'
                or ref['ocr_sha256'] != 'f25041d0ec179ce5ef6bd80479e2cb29ab794f9ef54f0f05eabe0f922b490a4b'
                or old['reading'] != 'ふぢ' or len(old['senses']) != 2
                or old['senses'][0]['citations'] != old['senses'][1]['citations']
                or group['margin'] or [b['box'] for b in group['additional_boxes']] != [175]):
            return None
        start, category = 32231, '左頁上段'
        readings = [['ふぢ'], ['ぶち']]
        boxes = [[176,177,175,*range(178,189)], [190,189,191,192,193,194]]
        original = [*range(176,189), *range(190,195)]
    elif len(old['senses']) != 1:
        return None
    elif page['page'] == 536:
        # The OCR row for へを continues across the gutter into the section
        # heading and three kana articles. Only ほ has an unresolved example.
        if (old['id'] != '350816924729520438' or positions != [37,39,40]
                or ref['image_sha256'] != '4d97527cd94af49abd3f0ad896f33d3a1deea0868f112d5efef17a8fc5d5a0a4'
                or ref['ocr_sha256'] != 'c6a5bf82d276074db48f7ef7583f9c0bf2214e73659c4a90ca0057705fad4a8e'
                or old['reading'] != 'へを' or group['additional_boxes']
                or [m['box'] for m in group['margin']] != [311,312,313]
                or not {311,312,313}.issubset(ref['excluded'])
                or group['held_interval'].get('quote_sha256') !=
                '733d8138365d6668882bbe4b5acb5047cc620d36b6c7b5ac05d4d18e2cec0e6f'):
            return None
        start, category = 33054, '左頁上段'
        readings = [['へを'], ['ほ'], ['ぼ'], ['ぽ']]
        boxes = [[160,161,162], [314,315,316], [317], [318]]
        original = [160,161,162,*range(311,319)]
    elif page['page'] == 534:
        # 邊波 ends on the right leaf. The old row crosses the gutter into
        # 隔, then picks up only the gloss シロキモノ beside 白粉 in へに.
        if (old['id'] != '511329182584803181' or positions != [37,38]
                or ref['image_sha256'] != 'ce06b5a40da18610d78caf2325732e9d424dd92cbc4c852f9d8d4a338f4c46d6'
                or ref['ocr_sha256'] != 'd15be1aea5d7eaf1edc0ebf6be415fa1e7ffead6547d6c417101853e7222909b'
                or group['margin'] or group['additional_boxes'] or old['reading'] != 'へなみ'
                or group['held_interval'].get('quote_sha256') !=
                'ad66603575d50e5a1213c6d3945f36a11735fbd5576877ab1e6f923d5915bc26'):
            return None
        start, category = 32910, '左頁上段'
        readings = [['へ-なみ'],['へ-な-る'],['へ-に']]
        boxes = [[167,168,169,170,171],[173,174,175,176],[180,181,177,178,182,179,183,184,185]]
        original = boxes[0] + boxes[1] + [179]
    elif page['page'] == 531:
        # The old first citation includes the next heading after 肩過ギヌ.
        # Both columns are complete, so the held suffix must be exactly 4–9.
        if (old['id'] != '454338642195731893' or positions != [0]
                or ref['image_sha256'] != '8f86f0bdd817fd542f7b4b44b9bb761233b2b293999290be09816850d91ec551'
                or ref['ocr_sha256'] != 'fa5cdcd825fbe8c3f7077437640a0738a7671a2dd72eca719126038ebc244f32'
                or old['reading'] != 'ふりわけがみ' or group['margin'] or group['additional_boxes']
                or group['held_interval'].get('quote_sha256') !=
                '8c8f954603187fb4ec08c1f9f4f821db8569a0d7686e88528a97f200d66a958c'):
            return None
        start, category = 32649, '右頁上段'
        readings = [['ふりわけ-がみ'], ['ふる']]
        boxes = [[1,2,3], [4,5,6,7,8,9]]
        original = boxes[0] + boxes[1]
    elif page['page'] == 470:
        # The four の entries include a running head and two omitted ruby.
        if (old['id'] != '91002505960070986' or positions != [40,42,43]
                or ref['image_sha256'] != 'b42b19404d9a3f6f27fff109ed677d3c5fd7bc0707d23fd5af7b1830b11ce73e'
                or ref['ocr_sha256'] != '9ae3ef94bbd5b2048d2ca418b76ef649f240246ff622211d163fe5914953770e'
                or [m['box'] for m in group['margin']] != [337]
                or [m['box'] for m in group['additional_boxes']] != [310,328]):
            return None
        start, category = 28588, '左頁上段'
        readings = [['の']] * 4
        boxes = [[311,313,310], [314,312,315], list(range(316,323)), list(range(323,337))]
        original = [311,313,314,315,*range(316,328),*range(329,338)]
    elif page['page'] == 474:
        # 麞 ends at 日本ニ產セズ. The next noun has a separate printed heading.
        if (old['id'] != '504549608465026052' or positions != [18]
                or ref['image_sha256'] != '388ef66cd4ff6dced0ca598b92c3f0ac6910abe1894f5a9a34b3ad0a87a98c1f'
                or ref['ocr_sha256'] != '67cc3e680c36385555124f1d4cc569ab8954b3e832b0a5bcedf59b0695411b21'
                or group['margin'] or group['additional_boxes'] or old['reading'] != 'のろ'):
            return None
        start, category = 28847, '右頁中段'
        readings = [['のろ'],['のろし']]
        boxes = [[97,98],[100,101,102,108,110]]
        original = boxes[0] + boxes[1]
    elif page['page'] == 477:
        # The previous OCR joined 芒種 and 寶珠頭 to the following column.
        if (old['id'] != '1006681423023787857' or positions != [26,27]
                or ref['image_sha256'] != 'b88e4c5aee12966c3aba8a022d1c2f6797bc17d812fb5b210fd4d20f8788c755'
                or ref['ocr_sha256'] != '288ebc22fa1863b06aef74e5e273c183b8ee1f91502bb510db157f4bf18b11b0'
                or group['margin'] or old['reading'] != 'ばうちゆ'
                or [m['box'] for m in group['additional_boxes']] != [130,134]):
            return None
        start, category = 29100, '右頁中段'
        readings = [['ばう-しゆ'], ['はうじゆ-がしら'], ['はう-じゆつ']]
        boxes = [[131,132,133,130], [134,135,136,137,138], [139,140,141,142]]
        original = [131,132,133,*range(135,143)]
    elif page['page'] == 485:
        # The old 膚着 citation skips the kana of はたく and includes
        # both OCR offsets of the same illegible third-sense marker.
        if (old['id'] != '581971643697861986' or positions != [12]
                or ref['image_sha256'] != '415372aaa9c73669b0e298f7256a09230610ed816c812118b8ed7448375e3a54'
                or ref['ocr_sha256'] != '6593cf19ca1120d09734cf3c88992fb973fbd317d7f467e0288538bca98a88b5'
                or group['margin'] or group['additional_boxes'] or old['reading'] != 'はだき'
                or group['held_interval'].get('quote_sha256') !=
                'ee824b5a4d2aaad1087f07e5131c2442ee2f74a22df453d4a80ac4969c798839'):
            return None
        start, category = 29624, '右頁上段'
        readings = [['はだ-ぎ'], ['はた-く']]
        boxes = [[54,55], [56,57,58,59,60,166,61]]
        original = boxes[0] + boxes[1][1:]
    else:
        return None
    slots = ref['slots'][positions[0]:positions[0]+len(boxes)]
    categories = [category] * len(boxes)
    if page['page'] in (534,536):
        categories[0] = '右頁下段'
    if ([s['index_id'] for s in slots] != [f'GENKAI:{start+i:06d}' for i in range(len(boxes))]
            or [s['category'] for s in slots] != categories
            or [s['reading'] for s in slots] != readings
            or [s['ocr_boxes'] for s in slots] != boxes
            or any(a['end'] > b['start'] for a,b in zip(slots,slots[1:]))):
        return None
    held, = [s for pos, s in enumerate(slots, positions[0]) if pos not in positions]
    text = page['raw_text'][held['start']:held['end']]
    pin = group['held_interval']
    if page['page'] == 485:
        if held['hold'] != '第三義冒頭の字を再確認' or '(三)〓破リ失フ。' not in text:
            return None
    elif page['page'] == 534:
        if held['hold'] != '和名抄引用の末字を再確認':
            return None
    elif page['page'] == 536:
        if held['hold'] != '第一用例の仮名と漢字を再確認':
            return None
    elif held['hold'] != '本文保留' or not text.endswith('〓'):
        return None
    if pin != dict(index_id=held['index_id'], boxes=held['ocr_boxes'],
                   reason=held['hold'], quote_sha256=digest(text.encode())):
        return None
    regions = ref['ocr_regions']
    if ([(c['span_start'],c['span_end']) for c in old['senses'][0]['citations']]
            != [tuple(regions[i][:2]) for i in original]
            or [(r['box'],r['char_start'],r['char_end']) for r in held['ocr_ranges']]
            != [(i,*regions[i][:2]) for i in held['ocr_boxes']]):
        return None
    return {tuple(regions[i][:2]) for i in held['ocr_boxes'] if i in original}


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
    if not positions:
        return None
    retained = set()
    if 'held_interval' in group:
        retained = _held_interval(page,old,group,positions)
        if not retained:
            return None
    elif 'cross_leaf_columns' in group:
        # The last columns of the upper tiers were read
        # straight across the gutter. Keep the redirect on the opening
        # head, even when the last fragment precedes it in printed order.
        inspected = {
            (323, '561014737289764752', 'GENKAI:018294', 'GENKAI:018327'): (
                [[70,71,69,72], [226,227,225,307,308,309,310,311]],
                ['右頁上段','右頁下段'], [], [70,71,69,72,307,308,309,310,311]),
            (323, '565971098419904347', 'GENKAI:018338', 'GENKAI:018339', 'GENKAI:018313'): (
                [[358,359], [360], [146,147,148,149,150,151]],
                ['左頁上段','左頁上段','右頁中段'], [361], [358,360,361,150,151]),
            (324, '596842760407898045', 'GENKAI:018439', 'GENKAI:018407'): (
                [[291,292], [143,144,226,142,227,147,148]],
                ['左頁上段','右頁中段'], [293], [291,292,293,144,226,142,227]),
            (325, '739114268624574907', 'GENKAI:018525', 'GENKAI:018526', 'GENKAI:018490'): (
                [[262,263,261,264,265], [267,266,268,269,273,274],
                 [50,51,52,53,54,55,56,57,58,60,61,62]],
                ['左頁上段','左頁上段','右頁中段'], [270,271],
                [262,263,264,265,267,268,269,270,271,58,273,274]),
            (326, '161263895673816689', 'GENKAI:018560', 'GENKAI:018588'): (
                [[56,57,58], [198,199,200,201,202,203,204,312]],
                ['右頁上段','右頁下段'], [], [56,57,58,312]),
            (328, '523189920701010757', 'GENKAI:018808', 'GENKAI:018778'): (
                [[285,286,287], [140,141,142,145,146,147,148,149]],
                ['左頁上段','右頁中段'], [288,289], [285,286,287,288,289,142]),
            (329, '511945384476128760', 'GENKAI:018888', 'GENKAI:018863'): (
                [[307,308,183,182], [112,113,114,179,115]],
                ['左頁上段','右頁中段'], [309], [307,308,309,115,183,182]),
            (335, '811582306456368177', 'GENKAI:019223', 'GENKAI:019222'): (
                _SUGIHARA_PARTS, ['右頁中段','右頁上段'], [], _SUGIHARA_CITED),
            (342, '672690037170427622', 'GENKAI:019656', 'GENKAI:019639'): (
                [[226,227,228,229,230],[117,118,116,119,120]],
                ['左頁上段','右頁中段'],[231],[226,227,228,229,230,231,119,120]),
            (342, '780416105586899019', 'GENKAI:019640', 'GENKAI:019657'): (
                [[123,121,124,122,*range(127,139)],[232,233,234,235,303,236]],
                ['右頁中段','左頁中段'],[],[123,124,232,233,234,235,303,236]),
            (342, '619669185219069848', 'GENKAI:019643', 'GENKAI:019629'): (
                _SUMU_PARTS, ['右頁下段','右頁上段'], [], _SUMU_CITED),
            # 道衆 runs into two margin boxes, then 唐獨樂 on the facing leaf.
            # Its final two citations have the same rectangle but distinct offsets.
            (371, '531701602601107597', 'GENKAI:021940', 'GENKAI:021914'): (
                [[350,351,352], [128,129,130,131,206]], ['左頁上段','右頁中段'],
                [353,354], [350,351,352,353,354,128,130,131,206]),
            # 常 continues at 65. Box 246 across the gutter belongs to 飛魚.
            (438, '729337475457941676', 'GENKAI:026422', 'GENKAI:026444'): (
                [[60,61,62,59,63,65], [173,174,175,176,177,246,247,248]],
                ['右頁上段','右頁下段'], [], [60,61,62,63,246]),
            # 土瀝青 continues at 112. The old last three spans are 土居
            # across the gutter, with its heading and ruby missing.
            (444, '1078349803484189642', 'GENKAI:026829', 'GENKAI:026852'): (
                [[106,107,108,109,110,112], [228,229,230,231,234,232,233]],
                ['右頁中段','左頁中段'], [], [106,107,108,109,110,229,231,234]),
        }.get((page['page'], old['id'], *keys))
        scans = {323: '79db3a922c28f9ad2953f0e9d50a64d4488e0a6678193380bd8c3686297e7e5d',
                 324: '3f7e331b7f8aa15c47d9cf8653b47be055573c53bdd68725b216d1bd9e4970c6',
                 325: '11352986d48c2e223037270faadc5560069ba01869c16bea1bb94fe48f2a5d57',
                 326: 'f091cc45c45f17cf26091e75b7e987bd1edbbbc383834e0cf68b455503ab04bc',
                 328: 'dc3704df2981560b1802c628fe0b12dd94aef80e50a19430450558d63ccc5747',
                 329: '73003364b8ec69a095285c959cce93eefb2c86a0fab6c73bd6286cb36c2c55d8',
                 335: _SUGIHARA_SCAN, 342: _SUMU_SCAN,
                 371: '0c2e50336bcf1526fc0e20860e4b63bb9353deafefe34fd52fe3f4f981a4ea45',
                 438: _GENKAI_438_SCAN,
                 444: '181fc12c509b07f084913aa3b035c2664b3c477383a5a3087daf2ae45149fc93'}
        sumu = page['page'] == 342 and old['id'] == '619669185219069848'
        if (not inspected or len(old['senses']) != (5 if sumu else 1)
                or (sumu and 'split_tier' not in group)
                or lineage['image_sha256'] != scans[page['page']]
                or len(positions) != len(keys) or 'cross_leaf_tail' in group
                or 'cross_tier_tails' in group or 'receives_box' in group or 'donates_box' in group):
            return None
        boxes, categories, margin, cited = inspected
        positions.sort(key=lambda i: keys.index(slots[i]['index_id']))
        if (group['cross_leaf_columns'] != cited
                or [slots[i]['category'] for i in positions] != categories
                or [slots[i]['ocr_boxes'] for i in positions] != boxes
                or [p['boxes'] for p in group['parts']] != boxes
                or [p['box'] for p in group['margin']] != margin
                or any([(c['span_start'], c['span_end']) for c in s['citations']]
                       != [tuple(lineage['ocr_regions'][i][:2]) for i in cited] for s in old['senses'])):
            return None
    elif 'cross_leaf_tail' in group:
        # OCR jumped from the running title to another column across the gutter.
        # Preserve the old URL on its opening entry (公卿 or 殺).
        inspected = {
            (207, '413446311643072441', 'GENKAI:010031', 'GENKAI:010009'): (
                [224,226,227,229,230,231,232,233,234,235], [118,119,120,121,116,117,122,125,126],
                [236,237], [224,226,227,230,231,232,233,235,236,237,122]),
            (295, '142224877103312540', 'GENKAI:016337', 'GENKAI:016311'): (
                list(range(331,342)), [187,188,189,190], [342], [331,332,333,341,342,190]),
        }.get((page['page'], old['id'], *keys))
        if not inspected or len(positions) != 2 or len(old['senses']) != 1:
            return None
        left, right, margin, cited_boxes = inspected
        if (group['cross_leaf_tail'] != cited_boxes[-1]
                or [m['box'] for m in group['margin']] != margin):
            return None
        positions.reverse()
        first, second = (slots[i] for i in positions)
        if (first['ocr_boxes'] != left or second['ocr_boxes'] != right
                or first['xyxy'][2] >= second['xyxy'][0]
                or first['xyxy'][3] >= second['xyxy'][1]
                or [p['boxes'] for p in group['parts']] != [first['ocr_boxes'],second['ocr_boxes']]):
            return None
        cited = [(c['span_start'], c['span_end']) for c in old['senses'][0]['citations']]
        if cited != [tuple(lineage['ocr_regions'][i][:2])
                     for i in cited_boxes]:
            return None
    elif 'cross_tier_tails' in group:
        # The old row jumped from the last column of the upper tier to
        # the opposite leaf. Its real continuation was cited under 腰.
        if (page['page'] != 244 or keys != ['GENKAI:012887', 'GENKAI:012914']
                or old['id'] != '1129250176892060382' or len(positions) != 2
                or len(old['senses']) != 1 or group.get('receives_box') != 59
                or group['cross_tier_tails'] != [[59], [286, 285]]
                or 'donates_box' in group or group.get('margin')):
            return None
        first, second = (slots[i] for i in positions)
        expected = [[56, 57, 59], [204, 205, 206, 207, 202, 203, 200, 286, 285]]
        if ([first['ocr_boxes'], second['ocr_boxes']] != expected
                or [p['boxes'] for p in group['parts']] != expected
                or [first['category'], second['category']] != ['右頁上段', '右頁下段']
                or [m['box'] for m in group.get('additional_boxes', [])] != expected[1][:-2]):
            return None
        cited = [(c['span_start'], c['span_end']) for c in old['senses'][0]['citations']]
        if cited != [tuple(lineage['ocr_regions'][i][:2]) for i in (56, 57, 286, 285)]:
            return None
    elif positions != list(range(positions[0],positions[0]+len(keys))):
        return None
    if [slots[i]['index_id'] for i in positions]!=keys:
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
    audit={}
    if 'split_tier' in group:
        review = interval_review(page)
        moves = [m for m in review.get('transfers', []) if m['keys'] == group['split_tier']]
        if len(moves) != 1 or 'donates_box' in group or 'receives_box' in group:
            return None
        move, = moves
        donor = keys == move.get('donor_parts')
        if (not split_tier_transfer(review, lineage, move, old, donor=donor)
                or (not donor and keys != move['recipient_parts'])
                or [m['box'] for m in group['margin']] != (
                    {341:[277,278],342:[302]}.get(page['page'], []) if donor
                    else {333:[17], 336:[236], 343:[53], 438:[302]}.get(page['page'], []))):
            return None
        fragments = dict(additional_boxes=[move, *move['companions']])
        moved = checked_additions(fragments, lineage, original if donor else ranges)
        if not moved or moved & (ranges if donor else original | extras):
            return None
        if donor:
            ranges.update(moved)
        else:
            extras.update(moved)
        audit = dict(transfer=move, transfer_sha256=digest(canonical(review)))
    elif 'donates_box' in group:
        # The last OCR box of a merged entry can be the first marginal
        # reading of the next entry. Keep every body box in exactly one part.
        review=interval_review(page)
        moves=[m for m in review.get('transfers',[]) if m.get('donor_parts')==keys
               and m['box']==group['donates_box']]
        if (len(moves)!=1 or len(keys)<2 or 'receives_box' in group or group.get('margin')
                or positions[-1]+1>=len(slots)):
            return None
        move,=moves
        recipient=slots[positions[-1]+1]
        moved=checked_additions(dict(additional_boxes=[move]),lineage,original)
        if (not moved or moved & ranges or move['keys']!=[keys[0],recipient['index_id']]
                or move['box'] not in recipient['ocr_boxes'] or recipient['hold']):
            return None
        ranges.update(moved)
        audit=dict(transfer=move,transfer_sha256=digest(canonical(review)))
    if 'receives_box' in group:
        # One marginal reading from the preceding OCR row belongs to the
        # first printed head of this split. Pin both independent reviews.
        review=interval_review(page)
        box=group['receives_box']
        moves=[m for m in review.get('transfers',[]) if m['box']==box and m['keys'][1]==keys[0]]
        if len(moves)!=1 or group.get('margin'):
            return None
        move,=moves
        if 'recipient_part' in move:
            if (keys != [move['keys'][1], move['recipient_part']]
                    or not split_tail_transfer(review,lineage,move,old,donor=False)):
                return None
        elif box not in slots[positions[0]]['ocr_boxes']:
            return None
        extra=checked_additions(dict(additional_boxes=[move]),lineage,ranges)
        if not extra or extra & (original|extras):
            return None
        extras.update(extra)
        audit=dict(transfer=move,transfer_sha256=digest(canonical(review)))
    if ranges & retained or ranges | retained != original | extras:
        return None
    if retained:
        audit['held_interval'] = group['held_interval']
    return dict(previous_id=old['id'],previous_sha256=group['previous_sha256'],parts=keys,
                note=group['note'],audit_sha256=digest(canonical(spec)),review_status=spec['status'],**audit)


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


def verified_legacy_forms(old, forms, detail, audit):
    """Account for every archived surface and the provenance of inflections."""
    provenance = {'artifact_id': old['artifact_id']}
    if 'previous_entry_key' in audit:
        key = audit['previous_entry_key']
        if not key or key != old.get('extraction_id'):
            return False
        provenance['entry_key'] = key
    expected = {(old[k], k): (None, provenance) for k in ('headword', 'reading')}
    if old.get('forms'):
        paradigm = audit.get('retained_paradigm', {})
        retained_paradigm = (audit.get('method') == 'image_verified_same_printed_entry'
                            and audit.get('definition_only') is True and bool(paradigm)
                            and ('old_box_slice' in audit or 'printed_quote' in paradigm))
        if not retained_paradigm and 'draft_transfer' not in audit:
            return False
        for form in old['forms']:
            if form['type'] != 'inflected':
                return False
            linked = form in detail['forms'] if retained_paradigm else any(
                    f['type'] == 'inflected' and f['text'] == form['text']
                    and f.get('derivation',{}).get('printed_ending') == form['evidence']['printed_ending']
                    for f in detail['forms'])
            if not linked:
                return False
            expected[form['text'],form['type']] = form['conjugation'],form['evidence']
    return len(forms) == len(expected) and expected == {
        (f['surface'], f['form_type']):(f['conjugation'],f['provenance']) for f in forms}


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
        if 'draft_transfer' in audit and (
                item['detail'].get('editorial_draft',{}).get('draft_sha256') != audit['draft_transfer']
                or not all(new_s['definition_modern'].startswith(old_s['definition_modern'])
                           for new_s,old_s in zip(item['detail']['senses'],row['detail']['senses'],strict=True))):
            raise ValueError('Previous reading aid was not preserved')
        forms=conn.execute("""SELECT * FROM published.lookup_forms WHERE lexeme_id=%s
          ORDER BY surface,form_type,conjugation FOR UPDATE""",(old,)).fetchall()
        if not verified_legacy_forms(row['detail'], forms, item['detail'], audit):
            raise ValueError('Unexpected legacy lookup form')
        conn.execute("""INSERT INTO published.entry_redirects
          (previous_id,current_id,previous_detail,previous_document,previous_forms,audit)
          VALUES (%s,%s,%s,%s,%s,%s)""",(old,new,Jsonb(row['detail']),Jsonb(row['document']),Jsonb(forms),Jsonb(audit)))
        if conn.execute('DELETE FROM published.entry_documents WHERE lexeme_id=%s',(old,)).rowcount!=1:
            raise ValueError('Missing archived OCR document')
