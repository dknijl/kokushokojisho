"""Pair the last held index row with the next scan's prefix for review.

No text is borrowed from the next headword. Keep the original OCR ranges
separate from offsets into the two image readings.
"""
from pathlib import Path
import json

from kokusho_etl.langextract.genkai_numbers import SENSE_NUMBERS
from kokusho_etl.langextract.corpus import load_profile,source_pages
from kokusho_etl.langextract.image_page import prepare_section
from kokusho_etl.storage import digest
from ..genkai_scans import next_spread, previous_spread

READINGS=Path('config/extraction/transcriptions/992954-continuations.json')


def part(page,spans,text,start):
    ref=page['lineage']
    chars=[];coords=[]
    for span in spans:
        lo,hi=span['char_start'],span['char_end']
        a,b,*box=ref['ocr_regions'][span['box']]
        if not a<=lo<hi<=b:
            raise ValueError('Continuation outside retained OCR')
        chars.append(ref['ocr'][lo:hi])
        coords.append(box)
    xyxy=[int(f(v)) for f,v in zip((min,min,max,max),zip(*coords),strict=True)]
    return dict(page=page['page'],source_url=page['source_url'],canvas=page['iiif_canvas_id'],
                image_sha256=ref['image_sha256'],ocr_sha256=ref['ocr_sha256'],xyxy=xyxy,
                ocr_ranges=spans,ocr=''.join(chars),text=text,start=start,end=start+len(text))


def printed_fragment(ref, ranges):
    """Compare the printed text once while retaining every provider offset."""
    seen = set()
    text = []
    for span in ranges:
        a, b, *rect = ref['ocr_regions'][span['box']]
        start, end = span['char_start'], span['char_end']
        body = ref['ocr'][a:b]
        # 336 has two NDL offsets for the same 授兵 rectangle.
        key = (tuple(rect), body, start-a, end-a)
        if key not in seen:
            text.append(ref['ocr'][start:end])
            seen.add(key)
    return ''.join(text)


def numbered_parts(before,definitions,review):
    """Validate independently transcribed sense boundaries on both leaves."""
    audit=review['numbered']
    if not definitions or len(definitions)>=len(SENSE_NUMBERS):
        raise ValueError('Invalid opening sense count')
    if 'end_placeholder' in review:
        # 水干 ends with a partial first sense. Validate the original quote
        # before removing the editorial marker and restoring the printed (一).
        before, cleaned = opening_reading(before, {'definition':definitions}, review)
        definitions = cleaned['definition']
    *complete,initial=definitions
    left=audit['first_fragment']
    # 鐵 (422–423): the held sheet reserves (二)〓, but the printed
    # number is on the next scan, after the end of the first sense.
    if 'unprinted_placeholder' in audit:
        marker = '(' + SENSE_NUMBERS[len(complete)] + ')'
        end = audit['completion']
        later = audit['later_senses']
        opening = ''.join(f'({n}){s}' for n,s in zip(SENSE_NUMBERS,complete))
        if (set(audit) != {'first_fragment','completion','later_senses','note','unprinted_placeholder','last_column'}
                or not complete or not audit['note'] or not end.strip()
                or initial != '〓' or audit['unprinted_placeholder'] != marker + initial
                or not left.endswith(opening) or before != left + marker + initial
                or not isinstance(later,list) or len(later) != 1
                or any(not s.strip() or any(c in s for c in '〓【】')
                       or any('('+n+')' in s for n in SENSE_NUMBERS) for s in [*complete,end,*later])
                or review['transcription'] != end + marker + later[0]):
            raise ValueError('Inconsistent next-scan sense placeholder')
        return left, [*complete[:-1], complete[-1]+end, later[0]]
    # 救 ends with a bare (三) attached to the preceding definition.
    # Keep the number on its own scan, outside both definition strings.
    if 'next_marker' in audit:
        marker = '(' + SENSE_NUMBERS[len(definitions)] + ')'
        opening = ''.join('('+n+')'+s for n,s in zip(SENSE_NUMBERS,definitions))
        parts = [*complete, initial.removesuffix(marker), review['transcription']]
        if (set(audit) != {'first_fragment','next_marker','note'} or not audit['note']
                or not complete or audit['next_marker'] != marker or not initial.endswith(marker)
                or left != before or not before.endswith(opening)
                or any(not s.strip() or any(c in s for c in '〓【】')
                       or any('('+n+')' in s for n in SENSE_NUMBERS) for s in parts)):
            raise ValueError('Inconsistent next sense number at page turn')
        return left, parts
    # 寒暑 ends at the number (二). The held sheet's trailing 〓
    # is an editorial placeholder, not a glyph printed on either leaf.
    if audit.get('trailing_marker') is True:
        tail=review['transcription']
        opening=''.join('('+n+')'+s for n,s in zip(SENSE_NUMBERS,definitions))
        # さわがし prints the first character of (二) before the turn.
        # The pin must retain the exact partial sense, including old forms.
        prefix=audit.get('printed_prefix','')
        if (not complete or initial!=prefix+'〓' or not before.endswith(opening)
                or before[:-1]!=left or '〓' in left or not audit['note']
                or set(audit)!={'first_fragment','trailing_marker','note'}|({'printed_prefix'} if prefix else set())
                or (prefix and (not prefix.strip() or any(c in prefix for c in '()【】')))
                or not tail.strip() or any(c in tail for c in '〓【】')
                or any('('+n+')' in tail for n in SENSE_NUMBERS)
                or any(not s.strip() for s in complete)):
            raise ValueError('Inconsistent trailing sense marker')
        return left,[*complete,prefix+tail]
    # Some held openings already include an etymology, (一), and part of
    # sense one. Keep the original held transcription immutable. A comma
    # restored in the annotation must not change a word or sense boundary.
    if 'annotation' in audit:
        # 年 has a full-width printed marker in the held transcription.
        # Normalize only the boundary just after the exact annotation.
        separator = '（一）' if 'end_placeholder' in review else '(一)'
        original,marker,fragment=initial.partition(separator)
        note=audit['annotation']
        if (complete or not marker or not fragment or not before.endswith(initial)
                or not original.startswith('〔') or not original.endswith('〕')
                or original.count('〕')!=1 or not note.startswith('〔') or not note.endswith('〕')
                or note.replace('、','')!=original.replace('、','')
                or note.count('、')-original.count('、') not in (0,1)
                or (note!=original and not any(note[:i]+note[i+1:]==original
                                              for i,c in enumerate(note) if c=='、'))):
            raise ValueError('Changed opening annotation or first sense')
        before=before[:-len(initial)]+note+fragment
        initial=fragment
    end=audit['completion']
    rest=audit['later_senses']
    numbers=SENSE_NUMBERS[len(definitions):]
    # Multiple senses on the first scan already carry printed numbers.
    # Only the last sense may continue on the second scan.
    if complete:
        opening=''.join('('+n+')'+s for n,s in zip(SENSE_NUMBERS,definitions))
        if before!=left or not before.endswith(opening):
            raise ValueError('Changed numbered opening')
    elif initial.startswith('(一)'):
        # 片付 spans 168–169. Its held gloss already contains the printed marker.
        if left!=before or not before.endswith(initial):
            raise ValueError('Changed marked first sense')
        initial=initial[len('(一)'):]
    elif not initial or left!=before[:-len(initial)]+'(一)'+initial:
        raise ValueError('Changed first sense')
    fragments=[initial] if end=='' else [initial,end]
    if (not initial or not before.endswith(initial) or not audit['note']
            or not isinstance(rest,list) or not 1<=len(rest)<=len(numbers)
            or any(not isinstance(d,str) or not d.strip() or '〓' in d
                   or any('('+n+')' in d for n in SENSE_NUMBERS)
                   or any(c in d for c in '【】') for d in [*complete,*fragments,*rest])
            or review['transcription']!=end+''.join('('+n+')'+s for n,s in zip(numbers,rest))):
        raise ValueError('Inconsistent numbered image continuation')
    return left,[*complete,initial+end,*rest]


def opening_reading(before, fields, review):
    """Apply a reviewed single-glyph correction or printed kana dividers."""
    if 'end_placeholder' in review:
        # A held gloss can end in an editorial marker immediately after
        # the last printed character. Keep it in the original scan record.
        pin = review['end_placeholder']
        *earlier, gloss = fields['definition']
        # The transitive 立 on 379 breaks inside sense ten. Only the
        # final fragment may lose a marker, never an earlier definition.
        if earlier:
            numbered = ''.join(f'({n}){s}' for n, s in zip(SENSE_NUMBERS, fields['definition']))
            if ('numbered' not in review or len(earlier) + 1 >= len(SENSE_NUMBERS)
                    or not before.endswith(numbered)):
                raise ValueError('Invalid numbered opening before placeholder')
        allowed = {'first_fragment', 'completion', 'later_senses', 'note'}
        if 'annotation' in review.get('numbered', {}):
            annotation = review['numbered']['annotation']
            if (earlier or not isinstance(annotation, str) or not annotation.startswith('〔')
                    or not annotation.endswith('〕') or not gloss.startswith(annotation + '（一）')):
                raise ValueError('Invalid annotated opening before placeholder')
            allowed.add('annotation')
        if (not pin['note'] or digest(before.encode()) != pin['quote_sha256']
                or len(gloss) < 2 or not before.endswith(gloss)
                or before.count('〓') != 1 or not gloss.endswith('〓')
                or ('numbered' in review and set(review['numbered']) != allowed)
                or any(k in review for k in ('opening_glyph', 'reading_dividers',
                                             'opening_publication', 'deferred_senses', 'opening_note'))):
            raise ValueError('Invalid trailing placeholder')
        before, gloss = before[:-1], gloss[:-1]
        if 'final_column' in pin:
            # A last column of Chinese equivalents can itself need correction
            # before the next printed sense begins. Retain the held quote.
            fix = pin['final_column']
            prior, printed = fix['prior'], fix['printed']
            if (not prior or not fix['note'].strip() or not gloss.endswith(prior)
                    or 'annotation' not in review.get('numbered', {})
                    or not review['transcription'].startswith('(二)')
                    or review['numbered']['completion'] != ''
                    or len(prior) != len(printed)
                    or sum(a != b for a,b in zip(prior, printed)) != 1
                    or not all('一' <= c <= '鿿' for c in prior + printed)):
                raise ValueError('Invalid final column correction')
            before = before[:-len(prior)] + printed
            gloss = gloss[:-len(prior)] + printed
        return before, dict(fields, definition=[*earlier, gloss])
    if 'opening_glyph' in review:
        fix=review['opening_glyph']
        old,new=fix['prior'],fix['printed']
        *earlier,gloss=fields['definition']
        if (not fix['note'] or digest(before.encode())!=fix['quote_sha256']
                or len(old)!=1 or len(new)!=1 or old==new
                or not all('一'<=c<='鿿' for c in (old,new))
                or (earlier and (fix.get('sense')!=len(earlier)+1 or any(old in s for s in earlier)))
                or not before.endswith(gloss) or gloss.count(old)!=1
                or any(k in review for k in ('numbered','reading_dividers','opening_publication',
                                              'deferred_senses','opening_note'))):
            raise ValueError('Invalid held opening correction')
        corrected=gloss.replace(old,new)
        return before[:-len(gloss)]+corrected,dict(fields,definition=[*earlier,corrected])
    if 'reading_dividers' not in review:
        return before, fields
    old, = fields['reading']
    audit = review['reading_dividers']
    new = audit['printed']
    if (not before.startswith(old+'(') or old != audit['prior'] or not audit['note']
            or 'numbered' in review or not all(new.split('-')) or old == new
            or new.replace('-', '') != old.replace('-', '')):
        raise ValueError('Changed kana in the opening fragment')
    return new+before[len(old):], dict(fields, reading=[new])


def check_published_prefix(previous, page, pin):
    """Allow review of an overlooked tail without replacing a published item."""
    ledger=json.loads(Path(f"docs/evidence/genkai-{previous['page']}-section.json").read_bytes())
    last=ledger['rows'][-1]
    slot=previous['lineage']['slots'][-1]
    ref=page['lineage']
    carry=ref['leading_fragment']
    if (ledger['run_id']!=pin['run_id'] or last['status']!='provisional'
            or last['entry_id']!=pin['entry_id'] or last['record_sha256']!=pin['record_sha256']
            or last['index_id']!=slot['index_id'] or last['boxes']!=slot['ocr_boxes']
            or last['transcription']!=previous['raw_text'][slot['start']:slot['end']]
            or ref['image_sha256']!=pin['next_image_sha256'] or carry['text']!=pin['next_ocr']
            or [s['box'] for s in carry['ocr_ranges']]!=pin['next_boxes']):
        raise ValueError('Published prefix or following OCR changed')


def check_conflicted_prefix(previous, page, pin):
    """A complete-looking opening was held because older OCR spans both scans."""
    ledger = json.loads(Path(f"docs/evidence/genkai-{previous['page']}-section.json").read_bytes())
    last = ledger['rows'][-1]
    slot = previous['lineage']['slots'][-1]
    carry = page['lineage']['leading_fragment']
    conflict = last.get('publication_hold', {})
    if (slot['hold'] or last['status'] != 'held' or ledger['run_id'] != pin['run_id']
            or last['index_id'] != slot['index_id'] or last['boxes'] != slot['ocr_boxes']
            or last['transcription'] != previous['raw_text'][slot['start']:slot['end']]
            or not pin['record_sha256'] or last['record_sha256'] != pin['record_sha256']
            or last['reasons'] != ['existing_publication_conflict']
            or conflict not in ledger['publication']['errors']
            or conflict.get('existing_ids') != [pin['previous_id']]
            or conflict.get('reason') != 'existing_publication_conflict'
            or page['lineage']['image_sha256'] != pin['next_image_sha256']
            or carry['text'] != pin['next_ocr']
            or [r['box'] for r in carry['ocr_ranges']] != pin['next_boxes']):
        raise ValueError('Changed conflicting OCR or following fragment')


def completes_held_prefix(record, prior, pages):
    """Accept only the exact reviewed pair, keeping the rejected overlap rule elsewhere."""
    from ..storage import canonical
    left, right = pages
    n = right['page']
    reading = json.loads(READINGS.read_bytes()).get(str(n), {})
    pin = reading.get('opening_conflict')
    if not pin or not reading.get('join_verified') or left['page'] + 1 != n:
        return False
    spec = json.loads((READINGS.parent.parent / f'genkai-{n}-join.json').read_bytes())
    joined = left['lineage']['joined']
    if (spec.get('previous_id') != pin['previous_id'] or not spec.get('redirect_unindexed')
            or not spec.get('previous_sha256') or spec.get('following_boxes') != []
            or spec['index_id'] != reading['index_id'] or spec['index_id'] != joined['index_id']
            or record['source_entry_key'] == prior['source_entry_key']
            or len(prior['source_segments']) != 1 or len(record['source_segments']) != 2
            or record['image_reference'].get('parts') != joined['parts']):
        return False
    for item, expected in ((prior, pin), (record, spec)):
        payload = {k: v for k, v in item.items() if k != 'record_sha256'}
        if digest(canonical(payload)) != expected['record_sha256'] or item['record_sha256'] != expected['record_sha256']:
            return False
    opening, tail = joined['parts']
    return (prior['raw_text'] == opening['text'] == left['raw_text']
            and tail['text'] == right['raw_text'] == reading['transcription']
            and record['raw_text'] == prior['raw_text'] + tail['text']
            and prior['source_segments'][0]['ocr_ranges'] == opening['ocr_ranges']
            and prior['image_reference']['image_sha256'] == opening['image_sha256']
            and prior['image_reference']['ocr_sha256'] == opening['ocr_sha256']
            and all([v['text'] for v in values] == [v['text'] for v in record['fields'][k]]
                    for k, values in prior['fields'].items() if k != 'definition')
            and [v['text'] for v in record['fields']['definition']]
                == [prior['fields']['definition'][-1]['text'] + tail['text']]
            and len(prior['fields']['definition']) == 1)


def check_calendar(page, review):
    """Match the printed seasonal table to the complete two-scan definition."""
    raw = READINGS.with_name('992954-459-calendar.json').read_bytes()
    if digest(raw) != review.get('calendar_sha256'):
        raise ValueError('Unverified calendar transcription')
    data = json.loads(raw)
    ref = page['lineage']
    rows = data['rows']
    if (data['index_id'] != review['index_id'] or data['status'] != 'ai_unreviewed'
            or data['source_id'] != page['source_id'] or data['page'] != page['page']
            or data['canvas'] != page['iiif_canvas_id'] or data['source_url'] != page['source_url']
            or data['image_sha256'] != ref['image_sha256'] or data['ocr_sha256'] != ref['ocr_sha256']
            or len(rows) != 24 or len({r['term'] for r in rows}) != 24):
        raise ValueError('Wrong Genkai calendar or source')
    cells, ordered = [], []
    for i, row in enumerate(rows):
        season = '春夏秋冬'[i // 6]
        if (row['season'] != season or not row['boxes'] or not row['term']
                or not row['lunar'].startswith('陰曆、') or not row['solar'].startswith('陽曆、')
                or not row['lunar'].endswith('節中'[i % 2])):
            raise ValueError('Incomplete calendar row')
        if i % 6 == 0:
            cells.append(season)
            # 夏 and 冬 share an OCR box with 芒種 and 大雪 respectively.
            label = data['season_labels'][season]
            if label not in rows[i+2]['boxes']:
                ordered.append(label)
        cells.extend([row['term'], row['lunar'], row['solar']])
        ordered.extend(row['boxes'])
    spans = ref['leading_fragment']['ocr_ranges']
    if '　'.join(cells) != review['transcription'] or len(spans) != len(ordered):
        raise ValueError('Calendar text or coverage changed')
    for span, pin in zip(spans, ordered, strict=True):
        a, b, *rect = ref['ocr_regions'][span['box']]
        if (a != span['char_start'] or b != span['char_end']
                or pin != dict(**span, xyxy=rect, quote=ref['ocr'][a:b])):
            raise ValueError('Calendar cell outside original OCR')


def pair(previous,page,review):
    first=previous['lineage']['slots'][-1]
    ref=page['lineage']
    carry=ref['leading_fragment']
    head=ref['slots'][0]
    if 'opening_conflict' in review:
        if set(review) != {'index_id','transcription','join_verified','note','opening_conflict'}:
            raise ValueError('Ambiguous opening evidence')
        check_conflicted_prefix(previous, page, review['opening_conflict'])
    elif not first['hold'] and 'opening_publication' in review:
        check_published_prefix(previous,page,review['opening_publication'])
    if (previous['source_id']!=page['source_id'] or next_spread(previous['page'])!=page['page']
            or first['end']!=len(previous['raw_text'])
            or (not first['hold'] and 'opening_publication' not in review and 'opening_conflict' not in review)
            or first['index_id']!=review['index_id'] or carry['index_id']!=first['index_id']
            or head['index_id']==first['index_id'] or not review['transcription']
            or not review['note'] or not carry['ocr_ranges']):
        raise ValueError('Continuation must follow the held final entry')
    if previous['page'] == 352 and (
            previous['source_id'] != '992954' or first['index_id'] != 'GENKAI:020551'
            or head['index_id'] != 'GENKAI:020552'
            or previous['lineage']['image_sha256'] != '3d80c52c60cc12bd14b12140576d882de0ecd17ca1b74e7d61397ef9a544cb01'
            or ref['image_sha256'] != 'b9040bcd9aa6b2cf31236af2e4d05b53545765f3c699616abe67ee7fa87b9269'):
        raise ValueError('Unverified duplicate scan boundary')
    before=previous['raw_text'][first['start']:first['end']]
    if first['index_id'] == 'GENKAI:027767' or 'calendar_sha256' in review:
        check_calendar(page, review)
    if 'unprinted_placeholder' in review.get('numbered', {}):
        # Keep the end of the last main column and both sides of the
        # printed number anchored in the original OCR, including ruby.
        audit = review['numbered']
        opening = previous['lineage']
        boxes = first['ocr_boxes']
        if (set(review) != {'index_id','transcription','join_verified','note','numbered'}
                or not boxes or len(audit['first_fragment']) < 3
                or audit['unprinted_placeholder'][:-1] not in carry['text']):
            raise ValueError('Missing printed sense marker on next scan')
        # The OCR order can end in several small ruby boxes attached
        # to the same column. Keep them in the source citation.
        column = audit.get('last_column')
        if column not in boxes:
            raise ValueError('Missing last printed column')
        lo, hi, x, y, u, v = opening['ocr_regions'][column]
        if not opening['ocr'][lo:hi].endswith(audit['first_fragment'][-3:]):
            raise ValueError('Unverified end of printed column')
        for i in boxes[boxes.index(column)+1:]:
            a,b,l,t,r,d = opening['ocr_regions'][i]
            if not (0 < b-a <= 4 and y <= t < d <= v and l-u < u-x
                    and x+u < l+r and 0 < 3*(r-l) <= 2*(u-x)):
                raise ValueError('Unexpected text after last printed column')
    if 'end_placeholder' in review:
        pin = review['end_placeholder']
        opening = previous['lineage']
        boxes = first['ocr_boxes']
        regions = opening['ocr_regions']
        if 'trailing_ruby' in pin:
            # A final short OCR region may be ruby beside the last column.
            # Keep both in the citation. Only the main column ends the gloss.
            ruby = pin['trailing_ruby']
            if (len(boxes) < 2 or boxes[-2:] != [pin['box'], ruby['box']]
                    or ruby['main_box'] != pin['box']
                    or not aligned_ruby(regions, [pin['box']], ruby)):
                raise ValueError('Unaligned trailing ruby')
            start, end, *coords = regions[ruby['box']]
            text = opening['ocr'][start:end]
            # The OCR read タマ beside 塊 as 々. Require the exact image,
            # both source rectangles and the original character offsets.
            onion_ruby = (
                previous['page'] == 385 and first['index_id'] == 'GENKAI:022878'
                and opening['image_sha256'] == '196505573e990ce7a14cbaaad5a476ee7ca797eedc39449081e883a484c23709'
                and boxes[-2:] == [373, 370] and text == '々'
                and ruby.get('reading') == 'タマ' and before.endswith('塊ヲナス、〓')
                and regions[370] == [3263, 3264, 810, 2800, 839, 2850]
                and regions[373] == [3270, 3289, 762, 2367, 820, 2960])
            if (coords != ruby['xyxy'] or text != ruby['quote']
                    or not 1 <= len(text) <= 4
                    or (not onion_ruby and not all('ァ' <= ch <= 'ヶ' for ch in text))):
                raise ValueError('Unverified trailing ruby')
            boxes = boxes[:-1]
        if (not first['hold'] or pin['image_sha256'] != opening['image_sha256']
                or not boxes or pin['box'] != boxes[-1]):
            raise ValueError('Placeholder outside held opening')
        lo, hi = opening['ocr_regions'][pin['box']][:2]
        if len(before) < 2 or not opening['ocr'][lo:hi].endswith(before[-2]):
            raise ValueError('Placeholder does not follow the last printed character')
        if 'final_column' in pin:
            from .genkai_binding import load_catalog
            fix = pin['final_column']
            catalog = load_catalog(load_profile('genkai'))
            entry, = (e for e in catalog['entries'] if e['key'] == first['index_id'])
            equivalents = ''.join(s[:-3] for s in entry['row']['漢ノ通用字'].split(';')
                                  if s.endswith('(1)'))
            if (entry['page'] != previous['page'] or entry['key'] != review['index_id']
                    or fix['region'] != regions[pin['box']] or fix['ocr'] != opening['ocr'][lo:hi]
                    or len(fix['ocr'].replace(' ', '')) != len(fix['prior'])
                    or not equivalents.endswith(fix['printed'])
                    or not review['numbered']['first_fragment'].endswith(equivalents)):
                raise ValueError('Final column disagrees with the OCR region or index')
    if 'opening_glyph' in review:
        fix=review['opening_glyph']
        if (not first['hold'] or fix['image_sha256']!=previous['lineage']['image_sha256']
                or fix['box'] not in first['ocr_boxes']):
            raise ValueError('Correction outside held opening')
    # numbered_parts validates and removes an end placeholder itself.
    if 'numbered' not in review or 'end_placeholder' not in review:
        before,_=opening_reading(before,first['expected_fields'],review)
    if 'numbered' in review:
        before,_=numbered_parts(before,first['expected_fields']['definition'],review)
    parts=[part(previous,first['ocr_ranges'],before,0),
           part(page,carry['ocr_ranges'],review['transcription'],len(before))]
    if (printed_fragment(page['lineage'],carry['ocr_ranges'])!=carry['text'].replace('\n','')
            or carry['end']!=len(carry['text'])
            or {r['box'] for r in carry['ocr_ranges']} & set(head['ocr_boxes'])):
        raise ValueError('Continuation overlaps a new entry or differs from OCR')
    return dict(index_id=first['index_id'],following_id=head['index_id'],status='held',
                headword=first['headword'],parts=parts,note=review['note'],
                reading_sha256=digest((before+review['transcription']).encode()))


def continuation(page):
    if not page['lineage'].get('leading_fragment'):
        return None
    review=json.loads(READINGS.read_bytes()).get(str(page['page']))
    if not review:
        return None
    profile=load_profile('genkai')
    _,(previous,)=prepare_section(profile,source_pages(profile,[previous_spread(page['page'])]))
    return pair(previous,page,review)


def annotated_kana_example(profile, pages):
    """Use a different image containing a kana adjective and two numbered senses."""
    n=114
    if any(page['page']==n for page in pages):
        raise ValueError('Example overlaps the extraction pages')
    _,(sample,)=prepare_section(profile,source_pages(profile,[n]))
    ref=sample['lineage']
    text='いや-ら-し(形・二)〔否ラシ、ノ義〕(一)嫌ハシ。(二)イロメカシ。'
    slot,=[s for s in ref['slots'] if sample['raw_text'][s['start']:s['end']]==text]
    if slot['hold'] or ref['image_sha256']!='a7178c1e1a14ad80f348518524f9e9ecbc2f70804b76944f1196fc0cccca3d59':
        raise ValueError('Changed kana adjective example')
    fields=slot['expected_fields']
    return dict(text=text,page=n,source_url=sample['source_url'],xywh=[3204,2051,135,790],
                image_sha256=ref['image_sha256'],extractions=[dict(extraction_class='entry',
                extraction_text=text,attributes=dict(fields,headword=slot['headword']))])


def annotated_verb_example(profile, pages):
    """An unnumbered sense with a kana lemma, etymology and quotation."""
    n=112
    if any(page['page']==n for page in pages):
        raise ValueError('Example overlaps the extraction pages')
    _,(sample,)=prepare_section(profile,source_pages(profile,[n]))
    ref=sample['lineage']
    text='い-ま-す(自動・規・一)〔往座スノ略カ〕往ク、ノ敬語。「立別レ、君ガイマサバ」'
    slot,=[s for s in ref['slots'] if sample['raw_text'][s['start']:s['end']]==text]
    if slot['hold'] or ref['image_sha256']!='186727eebff8e9fdf00b5ca4002cfc11f80824413236cd78b8321d5e10ae09ca':
        raise ValueError('Changed kana verb example')
    fields=dict(headword='い-ま-す',reading=['い-ま-す'],part_of_speech=['自動・規・一'],
                annotations=['〔往座スノ略カ〕'],definition=['往ク、ノ敬語。「立別レ、君ガイマサバ」'])
    return dict(text=text,page=n,source_url=sample['source_url'],xywh=[3122,1223,129,845],
                image_sha256=ref['image_sha256'],extractions=[dict(extraction_class='entry',
                extraction_text=text,attributes=fields)])


def numbered_verb_example(profile, pages):
    """Use the two senses of いどむ on a separate image, without a framed heading."""
    n=107
    if any(page['page']==n for page in pages):
        raise ValueError('Example overlaps the extraction pages')
    _,(sample,)=prepare_section(profile,source_pages(profile,[n]))
    ref=sample['lineage']
    text='いど-む(他動・規・一)(一)競ヒ爭フ。張合フ。爭(二)戀慕ヲシカクル。挑'
    slot,=[s for s in ref['slots'] if sample['raw_text'][s['start']:s['end']]==text]
    if slot['hold'] or ref['image_sha256']!='8e8a0316f1b22ad64ceaa943d19b39a708e7872c8e67549ec692e43b4d2ea7e3':
        raise ValueError('Changed numbered verb example')
    return dict(text=text,page=n,source_url=sample['source_url'],xywh=[3052,419,128,797],
                image_sha256=ref['image_sha256'],extractions=[dict(extraction_class='entry',
                extraction_text=text,attributes=dict(slot['expected_fields'],headword=slot['headword']))])


def deferred_definitions(opening, fields, review):
    """The turn may fall within the note (522) or on either side of (一)."""
    audit = review['deferred_senses']
    note = audit['annotation']
    definitions = audit['definitions']
    markers = tuple('(' + n + ')' for n in SENSE_NUMBERS)
    if ('numbered' in review or not note.startswith('〔') or not note.endswith('〕')
            or note.count('〕') != 1 or not isinstance(definitions, list)
            or not 2 <= len(definitions) <= len(markers)
            or any(not isinstance(s, str) or not s.strip() or any(c in s for c in '〓□【】')
                   or any(m in s for m in markers) for s in definitions)):
        raise ValueError('Invalid second-leaf senses')
    prefix = note + markers[0] if opening.endswith(markers[0]) else note
    if 'annotation_prefix' in audit:
        prefix = audit['annotation_prefix']
        if (not isinstance(prefix, str) or not prefix.startswith('〔')
                or not note.startswith(prefix) or prefix == note
                or any(m in note for m in markers) or note.count('〔') != 1):
            raise ValueError('Invalid split annotation')
    numbered = ''.join(m + s for m, s in zip(markers, definitions))
    if (fields['definition'] != [prefix] or not opening.endswith(prefix)
            or prefix + review['transcription'] != note + numbered):
        raise ValueError('Changed second-leaf numbering or annotation')
    return definitions


def prepare_joined(profile, raw, *, version=None):
    """Present only the two inspected fragments to LX, retaining independent offsets."""
    # The CLI selects an inclusive range. Replay receives only the cited
    # pages. Accept this one duplicated exposure only for the pinned volume.
    if profile['source_id']=='992954' and [p['page'] for p in raw]==[352,353,354]:
        raw=[raw[0],raw[2]]
    if (profile['source_id']!='992954' or len(raw)!=2 or raw[0]['page']==353
            or next_spread(raw[0]['page'])!=raw[1]['page']):
        raise ValueError('Select two adjacent Genkai pages')
    final=raw[-1]['page']
    review=json.loads(READINGS.read_bytes()).get(str(final))
    if not review or not review.get('join_verified') or '〓' in review['transcription']:
        raise ValueError('No verified continuation for these pages')
    first_profile,(before,)=prepare_section(profile,raw[:1])
    _,(after,)=prepare_section(profile,raw[1:])
    joined=pair(before,after,review)
    latest=review.get('profile_version',1)
    single_note='opening_note' in review
    numbered='numbered' in review
    if (latest not in range(1,6) or (latest>1 and 'deferred_senses' not in review and not single_note and not numbered)
            or (numbered and (latest>2 or 'deferred_senses' in review))
            or (single_note and (latest not in (2,3) or 'deferred_senses' in review or 'numbered' in review))):
        raise ValueError('Invalid continuation profile')
    versions={f'genkai-joined-{before["page"]}-{final}-{n}':n for n in range(1,latest+1)}
    name=version if version is not None else next(reversed(versions))
    if name not in versions:
        raise ValueError('Unknown continuation profile')
    revision=versions[name]
    slot=before['lineage']['slots'][-1]
    _,fields=opening_reading(before['raw_text'][slot['start']:slot['end']],
                             slot['expected_fields'].copy(),review)
    tail=review['transcription']
    if not fields.get('definition') or '〓' in joined['parts'][0]['text']:
        raise ValueError('Incomplete opening fragment')
    if 'deferred_senses' in review:
        definitions = deferred_definitions(joined['parts'][0]['text'], fields, review)
        fields.update(annotations=[review['deferred_senses']['annotation']], definition=definitions)
        first_profile=dict(first_profile,introductory_notes=True)
        if revision>=2:
            examples=[e for e in first_profile['examples'] if '【' not in e['text']]
            if not examples or fields['headword']!=fields['reading'] or '【' in joined['parts'][0]['text']:
                raise ValueError('Expected a kana-only heading and examples')
            first_profile.update(examples=examples,
                prompt='仮名見出しの一項目全体をentryに転記する。最初の丸括弧より前の文字列を'
                       'ハイフンも含めheadwordとreadingの両方に同じ形で引用する。'
                       '丸括弧内をpart_of_speechとし、〔〕の中身は語源であり見出しにはしない。')
            if revision>=3:
                first_profile['examples']=[annotated_kana_example(profile,raw)]
                first_profile['example_image_sha256']=first_profile['examples'][0]['image_sha256']
                if revision>=4:
                    # The ordinary numbered example has a framed kanji
                    # heading and would override the kana-only demonstration.
                    first_profile.pop('numbered_senses',None)
                    if revision>=5:
                        first_profile['required_fields']=['reading','part_of_speech','definition']
    elif 'numbered' in review:
        _,fields['definition']=numbered_parts(before['raw_text'][slot['start']:slot['end']],
                                               slot['expected_fields']['definition'],review)
        if 'annotation' in review['numbered']:
            fields['annotations']=[review['numbered']['annotation']]
            first_profile=dict(first_profile,introductory_notes=True)
        if revision == 2 and fields.get('variants'):
            from .recovery import variant_sense_count
            count = variant_sense_count(''.join(p['text'] for p in joined['parts']))
            if not count or count != len(fields['definition']):
                raise ValueError('Expected consecutive printed variant senses')
            first_profile = dict(first_profile, prompt=first_profile['prompt'] +
                f' 両コマにまたがる一項目。definitionは印刷順に{count}要素。'
                '番号は(一)から(二十)、(廿一)以降も閉じ括弧まで全体を除く。'
                '途中でコマが変わっても同じ語義を分割しない。最後の丸印の成句も省略しない。')
            first_profile.pop('numbered_senses', None)
        elif revision==2:
            if fields['headword']!=fields['reading'] or '【' in joined['parts'][0]['text']:
                raise ValueError('Expected a kana-only heading')
            example=numbered_verb_example(profile,raw)
            first_profile=dict(first_profile,examples=[example],example_image_sha256=example['image_sha256'],
                schema_fields=['headword','reading','part_of_speech','definition'],
                required_fields=['reading','part_of_speech','definition'],
                prompt='仮名見出しの一項目。entryに全文を引用する。最初の丸括弧より前の仮名をハイフンも含めて'
                       'headwordとreadingの両方に同じ形で引用。丸括弧内はpart_of_speech。'
                       '漢数字の番号ごとにdefinitionを分け、番号を除き用例と末尾の漢字もすべて原文通りに転記する。')
            first_profile.pop('numbered_senses',None)
    elif any(marker in tail for marker in ('(一)','(二)','(三)','【')):
        raise ValueError('Expected an uninterrupted final definition')
    else:
        fields['definition']=[*fields['definition'][:-1],fields['definition'][-1]+tail]
        if single_note and revision>=2:
            note=review['opening_note']
            gloss,=fields['definition']
            if (fields['headword']!=fields['reading'] or '【' in joined['parts'][0]['text']
                    or not note.startswith('〔') or not note.endswith('〕') or note.count('〕')!=1
                    or not gloss.startswith(note) or not joined['parts'][0]['text'].endswith(gloss[:-len(tail)])
                    or len(gloss)<=len(note)+len(tail)):
                raise ValueError('Expected a separate opening note before a single gloss')
            fields.update(annotations=[note],definition=[gloss[len(note):]])
            example=(annotated_verb_example if revision==3 else annotated_kana_example)(profile,raw)
            first_profile=dict(first_profile,examples=[example],example_image_sha256=example['image_sha256'],
                schema_fields=['headword','reading','part_of_speech','annotations','definition'],
                required_fields=['reading','part_of_speech','annotations','definition'],
                prompt='仮名見出しの一項目。entryに全文を引用する。最初の丸括弧の前までをハイフンも含めて'
                       'headwordとreadingの両方に引用。丸括弧内をpart_of_speech、〔〕の語源注を括弧ごと'
                       'annotationsに転記。今回は番号がないのでdefinitionは〕の直後から最後の字までの一要素。'
                       'かぎ括弧の用例と末尾の漢字も残す。追加や言い換えは禁止。')
            first_profile.pop('numbered_senses',None)
    pages=[]
    for src,part in zip((before,after),joined['parts'],strict=True):
        text=part['text']
        sha=digest(text.encode())
        ref=src['lineage']
        lineage={k:ref[k] for k in ('ocr_id','ocr','ocr_sha256','ocr_regions','image_sha256')}
        lineage.update(joined=joined,expected_fields=fields)
        pages.append(dict(src,id=ref['ocr_id']+'_fragment_'+sha,raw_text=text,input_sha256=sha,
                          line_regions=[[0,len(text),*part['xyxy']]],lineage=lineage,
                          has_previous=False,has_next=False))
    return dict(first_profile,version=name,continuation=True),pages


def check_joined(entry, pages):
    """Require the model to supply the entire item and every printed field."""
    left,right=pages
    joined=left['lineage']['joined']
    text=left['raw_text']+right['raw_text']
    attrs={k:[v['text'] for v in values] for k,values in entry['fields'].items() if values}
    if (joined!=right['lineage']['joined'] or digest(text.encode())!=joined['reading_sha256']
            or entry['raw_text']!=text or (entry['start'],entry['end'])!=(0,len(text))
            or attrs!=left['lineage']['expected_fields'] or len(entry['source_segments'])!=2):
        raise ValueError('continuation_mismatch')
    for page,span,part in zip(pages,entry['source_segments'],joined['parts'],strict=True):
        if (span['page_id']!=page['id'] or span['raw_text']!=part['text']
                or part['page']!=span['page'] or page['raw_text']!=part['text']):
            raise ValueError('continuation_source_mismatch')
        span['ocr_ranges']=part['ocr_ranges']
    for value in [entry,*[v for vs in entry['fields'].values() for v in vs]]:
        if ''.join(s['raw_text'] for s in value['source_segments'])!=value.get('text',entry['raw_text']):
            raise ValueError('continuation_quote_mismatch')
        for span in value['source_segments']:
            span['evidence_kind']='image_transcription_unreviewed'
    entry['ocr_status']='image_transcription_unreviewed'
    entry['image_reference']=dict(parts=joined['parts'],index_id=joined['index_id'],
        transcription_sha256=joined['reading_sha256'],review_status='ai_unreviewed')


def aligned_ruby(regions, kept, ruby):
    """NDL sometimes boxes the small print a few pixels above the main column."""
    x,y,u,v=regions[ruby['box']][2:]
    if 'xyxy' in ruby and ruby['xyxy'] != [x,y,u,v]:
        return False
    anchor=ruby.get('main_box')
    for i in kept:
        if i==ruby['box'] or (anchor is not None and anchor!=i):
            continue
        l,t,r,d=regions[i][2:]
        if not (0<u-x and x+u>l+r and y<v<=d):
            continue
        if 2*(u-x)>r-l:
            # 前 (554–555): the two side readings アテ・ブン were
            # captured together as アテアン, crossing the edge of 宛・分.
            if (anchor == i == 2 and ruby['box'] == 1 and ruby.get('quote') == 'アテアン'
                    and regions[1] == [3,7,4262,555,4305,670]
                    and regions[2] == [7,25,4225,429,4284,998]):
                return True
            # 補 (523): NDL boxed ニン beside 任 as ン, 32 px on a 61 px line.
            if (anchor == i == 356 and ruby['box'] == 354 and ruby.get('quote') == 'ン'
                    and regions[354] == [3312,3313,863,2816,895,2866]
                    and regions[356] == [3328,3349,820,2441,881,2949]):
                return True
            # 亡父 (477): ボ beside the reading and ナ beside 亡キ.
            if anchor == i and (i, ruby['box'], ruby.get('quote'),
                                tuple(regions[ruby['box']]), tuple(regions[i])) in (
                    (399,397,'ボ',(2654,2655,911,2127,945,2161),(2656,2659,865,2125,921,2246)),
                    (401,398,'ナ',(2655,2656,908,2621,945,2657),(2660,2677,868,2321,927,2936))):
                return True
            # 日蝕: the OCR crops for モチ and カイ exceed half a column.
            if anchor == i and (i, ruby['box'], ruby.get('quote'),
                                tuple(regions[ruby['box']]), tuple(regions[i])) in (
                    (438,437,'モニ',(2917,2919,1465,2813,1500,2864),(2919,2943,1411,2183,1480,2971)),
                    (443,442,'カ',(3009,3010,1205,2725,1237,2782),(3010,3033,1159,2184,1215,2920))):
                return True
            # 梛 (447): the ナ of 水葱 in the opening note occupies a
            # 35-pixel OCR box at the edge of the 61-pixel main column.
            if (anchor == i == 366 and ruby['box'] == 365 and ruby.get('quote') == 'ナ'
                    and regions[365] == [3271,3272,884,2455,919,2495]
                    and regions[366] == [3272,3298,842,2160,903,2984]):
                return True
            # 鐵 (422): small print beside 金屬, 銑, 鋼 and 生鐵.
            # Only these inspected OCR pairs exceed half the column width.
            if anchor == i and (i, ruby['box'], ruby.get('quote'),
                                tuple(regions[ruby['box']]), tuple(regions[i])) in (
                (377,373,'カ',(2711,2712,1553,2820,1588,2854),(2727,2740,1511,2634,1564,2976)),
                (384,383,'シ',(2809,2810,1306,2626,1338,2679),(2810,2834,1258,2188,1317,2979)),
                (400,396,'一九、',(3011,3014,794,2406,828,2479),(3020,3036,751,2401,806,2979)),
                (400,397,'ツ',(3014,3015,794,2484,823,2519),(3020,3036,751,2401,806,2979)),
                (400,398,'〃',(3015,3016,796,2535,825,2564),(3020,3036,751,2401,806,2979))):
                return True
            # 立 (379): オコ beside 起, グワン beside 願 and the reading
            # beside 遣 overlap the column edge. Check both OCR rectangles.
            if anchor == i and (i, ruby['box'], ruby.get('quote'),
                                tuple(regions[ruby['box']]), tuple(regions[i])) in (
                (423,422,'六',(3212,3213,1272,2388,1301,2437),(3213,3225,1229,2163,1279,2471)),
                (437,434,'ウロン',(3357,3360,895,2574,929,2649),(3369,3391,840,2162,911,2937)),
                (442,441,')',(3416,3417,767,2279,795,2331),(3417,3428,721,2165,777,2479))):
                return True
            # 舵 (374): OCR split the small カウ and ヤ beside 右 and 行
            # into two boxes wider than half the line. Pin both OCR offsets.
            if (anchor==i==348 and regions[i]==[3402,3420,740,2372,790,2947]
                    and (ruby['box'],ruby.get('quote'),tuple(regions[ruby['box']])) in (
                        (344,'カ',(3390,3391,783,2601,815,2655)),
                        (345,'ャ',(3391,3392,783,2717,818,2753)))):
                return True
            # 唐櫛 (370): the wide スキグシ beside 梳櫛 ends at the next column.
            if (anchor==i==354 and ruby['box']==350 and ruby.get('quote')=='スキグン'
                    and regions[350]==[3159,3163,734,2445,775,2545]
                    and regions[354]==[3171,3190,687,2260,756,2921]):
                return True
            # 願人: the second 願 has グワン at its right edge. Only the
            # two inspected rectangles can use this wider OCR crop.
            if (anchor==i==414 and ruby['box']==412 and ruby.get('quote')=='pec'
                    and (x,y,u,v)==(751,2624,791,2704) and (l,t,r,d)==(705,2101,775,2918)):
                return True
            # A separately boxed single kana at the head of a long column
            # (146, 嵩). Require the same top edge and a pinned main box.
            if (anchor==i and y==t and l<x<=r<u and 10*(v-y)<d-t
                    and 2*(u-x)<=r-l+4 and len(ruby.get('quote',''))==1
                    and 'ァ'<=ruby['quote']<='ヶ' and regions[ruby['box']][1]-regions[ruby['box']][0]==1):
                return True
            # At 131/賣先 the 59 px column has a 30 px annotation.
            # Allow rounding up only on a pinned right edge, fully inside
            # the column height. Never combine two rounding allowances.
            if (anchor==i and 2*(u-x)==r-l+1 and l<x<=r<u
                    and t<=y and 2*(v-y)<d-t):
                return True
            # 菊綴: the box around ワガ is labelled 品 and extends a
            # little beyond half the main column. Match both rectangles.
            if (anchor==i==367 and ruby['box']==366 and ruby.get('quote')=='品'
                    and (x,y,u,v)==(807,2686,839,2737) and (l,t,r,d)==(761,2117,820,2883)):
                return True
            # 藏人所 (218): NDL read the small kana beside 職事 as "x".
            # This box is 32 px wide beside a 55 px column. Keep the
            # half-column limit elsewhere, including the adjacent 頭.
            if (anchor==i==2 and ruby['box']==1 and ruby.get('quote')=='x'
                    and (x,y,u,v)==(4027,1039,4059,1091)
                    and (l,t,r,d)==(3985,406,4040,1187)):
                return True
            # 刀傷 (234): the four kana occupy 32 px beside a 50 px column.
            if (anchor==i==478 and ruby['box']==476 and ruby.get('quote')=='キリキズ'
                    and (x,y,u,v)==(719,2412,751,2506)
                    and (l,t,r,d)==(680,2306,730,2870)):
                return True
            # 米屋 (256): the small クロ beside the last 玄 was read as 白.
            if (anchor==i==325 and ruby['box']==322 and ruby.get('quote')=='白'
                    and (x,y,u,v)==(650,2864,685,2920)
                    and (l,t,r,d)==(608,2299,664,2920)):
                return True
            # 櫻 (268): NDL boxed fragments of the kana beside 木花開耶
            # and 開耶 separately. Both exceed half their column width.
            if anchor==i and (i,ruby['box'],ruby.get('quote'),(x,y,u,v),(l,t,r,d)) in (
                    (281,277,'+',(812,2486,842,2522),(770,2332,823,2902)),
                    (283,282,'苫',(751,2163,780,2217),(706,2123,762,2724))):
                return True
            # 囀 (277): only the ruby beside 話 exceeds half a column.
            if (anchor==i==350 and ruby['box']==349 and ruby.get('quote')=='セ'
                    and (x,y,u,v)==(961,2776,993,2827) and (l,t,r,d)==(917,2131,973,2920)):
                return True
            # 下延 (297–298): the small ウ and シタバヘ each extend
            # beyond half the width of their respective printed column.
            if anchor==i and (i,ruby['box'],ruby.get('quote'),(x,y,u,v),(l,t,r,d)) in (
                    (356,355,'v',(786,2224,815,2254),(746,2094,796,2485)),
                    (3,1,'シタバヘ',(4022,870,4056,971),(3975,471,4036,1240))):
                return True
            # 涉 (160) has a short, two-kana reading. The OCR includes a
            # space between the kana and straddles the column's right edge.
            kana=ruby.get('quote','').split(' ')
            if (anchor==i and len(kana)==2 and all(len(k)==1 and 'ァ'<=k<='ヶ' for k in kana)
                    and 2*(u-x)<=r-l+4 and l<x<r<u and 3*(r-x)>=u-x
                    and t<=y and 4*(v-y)<d-t):
                return True
            continue
        if t<=y:
            return True
        # Require an explicit, touching column and at least 95% overlap in height.
        if anchor==i and l<x<=r<u and t-y<=2 and 20*(t-y)<=v-y:
            return True
    return False


def opening_fragments(ref, part, evidence):
    """Match tiny interior boxes absent only from the earlier citation."""
    from .genkai_reconciliation import checked_additions
    ranges = part['ocr_ranges']
    boxes = [r['box'] for r in ranges]
    current = {(r['char_start'], r['char_end']) for r in ranges}
    extra = checked_additions({'additional_boxes': evidence}, ref, current)
    absent = {p['box'] for p in evidence}
    if (not extra or len(extra) != len(evidence) or not absent <= set(boxes[1:-1])):
        raise ValueError('Unverified opening fragments')
    for fragment in evidence:
        x,y,u,v = fragment['xyxy']
        if (not 0 < v-y <= 55 or not 0 < u-x <= 40 or not 1 <= len(fragment['quote']) <= 2):
            raise ValueError('Oversized opening fragment')
        # A short body glyph between two lines (一 in 蒂、一重)
        # must also survive in its pinned transcription context.
        if u-x > 30:
            context = fragment.get('context')
            if not context or fragment['quote'] not in context[1:-1] or context not in part['text']:
                raise ValueError('Unverified opening text')
    return absent


def verify_merged_last_sense(old, pages, review, left, right):
    """A final number without parentheses was read as part of the preceding sense."""
    count = len(old['senses'])
    slot = left['lineage']['slots'][-1]
    reading = json.loads(READINGS.read_bytes())[str(right['page'])]
    opening = slot['expected_fields']['definition']
    definitions = pages[0]['lineage']['expected_fields']['definition']
    if (not 0 < count < len(SENSE_NUMBERS) or not review.get('redirect_unindexed')
            or 'missing_tail' in review or review['margin'] or review['following_boxes']
            or not slot['hold'] or not reading.get('join_verified')
            or not reading.get('numbered', {}).get('trailing_marker')
            or slot['index_id'] != review['index_id'] or reading['index_id'] != review['index_id']
            or len(opening) != count + 1 or opening[-1] != '〓'
            or review['boxes'][0] != slot['ocr_boxes']
            or pages[1]['raw_text'] != reading['transcription']
            or numbered_parts(left['raw_text'][slot['start']:slot['end']], opening, reading)
                != (pages[0]['raw_text'], definitions)):
        raise ValueError('Unexpected merged continuation')
    ref = left['lineage']
    box = slot['ocr_boxes'][-1]
    a, b, *rect = ref['ocr_regions'][box]
    number = SENSE_NUMBERS[count]
    tail = right['lineage']['leading_fragment']['ocr_ranges']
    tail_text = ''.join(right['lineage']['ocr'][r['char_start']:r['char_end']] for r in tail)
    final = old['senses'][-1]['definition_original'].replace('\n', '')
    if (ref['ocr'][a:b] != number
            or review['unparsed_marker'] != dict(box=box, quote=number, xyxy=rect)
            or not pages[0]['raw_text'].endswith('(' + number + ')')
            or pages[0]['lineage']['joined']['parts'][1]['ocr_ranges'] != tail
            or not tail_text or not final.endswith(number + tail_text)
            or len(final) <= len(number + tail_text)):
        raise ValueError('Unverified final number')


def _shougyo_spill(old, left, right, review):
    """Reconstruct the archived OCR order, never the joined definition."""
    head, spring = right['lineage']['slots'][:2]
    ref = right['lineage']
    pin = review['following_spill']
    if (old['id'] != '719549388211735951' or old['reading'] != 'はじかみいを'
            or review['index_id'] != 'GENKAI:029486' or not review.get('redirect_unindexed')
            or [left['page'], right['page']] != [482,483]
            or review['boxes'] != [[250,251],[1]] or review['margin'] != [252]
            or review['following_boxes'] != [2,3,4] or 'missing_tail' in review
            or ref['image_sha256'] != '40cc4a80fd7dc7c46fee792a9ab668b3999bb2c427fa92a579cfee26e2e6d23c'
            or ref['ocr_sha256'] != 'a71d95f7a57cae2fa76ff0d8bed35ca10ed45242abe4329576d6396c6f9be0c1'
            or head['index_id'] != 'GENKAI:029487' or head['ocr_boxes'] != [2,3,4]
            or spring['index_id'] != 'GENKAI:029488' or spring['ocr_boxes'] != [5,7,6,8,9,10,11]
            or head['hold'] or spring['hold'] or 170 not in ref['excluded']
            or ref['ocr_regions'][170] != [1815,1816,4155,328,4200,382]
            or ref['ocr_regions'][6] != [39,41,4080,437,4112,494]
            or ref['ocr'][1815:1816] != '二' or ref['ocr'][39:41] != 'カケ'
            or pin != dict(page_number=170, second=spring['index_id'], omitted_ruby=6)):
        raise ValueError('Unverified page number or following entries on 483')
    return [170, *head['ocr_boxes'], *(i for i in spring['ocr_boxes'] if i != 6)]


def verify_legacy(old, pages, review):
    """Account for the old quote, including excluded margins and any spillover."""
    from ..storage import canonical
    if review.get('redirect_unindexed'):
        identity_ok = 'headword_index' not in old and old['extraction_id'].startswith('992954_')
    else:
        index = old.get('headword_index', {})
        identity_ok = index.get('entry_id') == review['index_id'] and 'header_binding' not in index
    # The old parser sometimes attached the same whole-entry citations to
    # each numbered sense. Require a pin and validate every copy below.
    count=review.get('previous_sense_count',1)
    if (old['id']!=review['previous_id'] or digest(canonical(old))!=review['previous_sha256']
            or old.get('publication_status')!='provisional' or old.get('examples')
            or old.get('machine_extraction') or not old['senses'] or len(old['senses'])!=count
            or not identity_ok):
        raise ValueError('Changed previous publication')
    for sense in old['senses']:
        if (sense['review_status']!='provisional' or sense['definition_modern']
                or sense['ocr_status']!='uncorrected' or sense['modernization_status']!='not_created'):
            raise ValueError('Protected previous gloss')
    profile=load_profile('genkai')
    _,(left,)=prepare_section(profile,source_pages(profile,[pages[0]['page']]))
    _,(right,)=prepare_section(profile,source_pages(profile,[pages[1]['page']]))
    follow=right['lineage']['slots'][0]
    boxes=review['following_boxes']
    if (not set(review['margin'])<=set(left['lineage']['excluded'])
            or follow['index_id']!=review['following_id'] or follow['ocr_boxes'][:len(boxes)]!=boxes
            or not review['note']):
        raise ValueError('Unaccounted margin or following entry')
    if 'following_spill' in review:
        boxes = _shougyo_spill(old, left, right, review)
    expected=[]
    extension=review.get('missing_tail')
    if 'tail_fragments' in review:
        # 366: two tiny OCR artifacts touch the lower left of 自ー」.
        # Retain all three boxes in the joined citation. Only the old
        # citation lacks those two regions, neither of which is ruby.
        tail = pages[0]['lineage']['joined']['parts'][1]
        ref = right['lineage']
        pins = review['tail_fragments']
        if (review['index_id'] != 'GENKAI:021505' or right['page'] != 366
                or extension is not None or 'additional_ruby' in review
                or review['boxes'] != [[343],[0,2,1]] or count != 2
                or tail['text'] != '他人。「ーノ身ニ代ル」自ー」'
                or ref['ocr_regions'][0] != [0,14,4027,434,4081,871]
                or ref['ocr'][:16] != '他人。「ーノ身ニ代ル」自-」:〓'
                or [p['box'] for p in pins] != [2,1]):
            raise ValueError('Unexpected continuation fragments')
        for pin, region in zip(pins, ([15,16,4019,798,4032,820],[14,15,4009,822,4039,873]), strict=True):
            a,b,*rect = region
            if (ref['ocr_regions'][pin['box']] != region or pin['xyxy'] != rect
                    or pin['quote'] != ref['ocr'][a:b] or not pin['note'].strip()):
                raise ValueError('Changed continuation fragment')
    definitions=pages[0]['lineage']['expected_fields']['definition']
    opening=left['lineage']['slots'][-1]['expected_fields']['definition']
    marked_opening=len(opening)==1 and opening[0].startswith('(一)')
    # The held opening of 水干 carries the end marker instead of a
    # sense number. Still reconstruct and compare both numbered senses.
    additional_senses=(count>1 and count!=len(definitions)) or marked_opening or (
        count == 1 and len(definitions) > 1 and len(opening) == 1 and opening[0].endswith('〓'))
    # An indexed OCR gloss can also end at the page break. Keep that ID
    # only when the complete held opening and the pinned tail reproduce
    # the definition. For a numbered continuation, reconstruct both
    # fragments and every sense with numbered_parts below.
    indexed_extension = extension is not None and not review.get('redirect_unindexed')
    if indexed_extension:
        slot=left['lineage']['slots'][-1]
        start=left['raw_text'][slot['start']:slot['end']]
        reading=json.loads(READINGS.read_bytes()).get(str(right['page']),{})
        if (not slot['hold'] or slot['index_id']!=review['index_id']
                or old['headword_index'].get('definition_status')!='linked_ocr'
                or slot['end']!=len(left['raw_text']) or count!=1 or len(opening)!=1
                or not opening[0]
                or review['boxes'][0]!=slot['ocr_boxes']
                or not reading.get('join_verified') or reading['index_id']!=slot['index_id']
                or not pages[1]['raw_text'] or reading['transcription']!=pages[1]['raw_text']
                or (not additional_senses and (pages[0]['raw_text']!=start
                    or definitions!=[opening[0]+pages[1]['raw_text']]))):
            raise ValueError('Changed indexed continuation')
    if 'unparsed_marker' in review:
        verify_merged_last_sense(old, pages, review, left, right)
    elif additional_senses:
        # A truncated OCR entry may already have several numbered senses.
        # Rebuild both scans independently before accepting a longer list.
        slot=left['lineage']['slots'][-1]
        reading=json.loads(READINGS.read_bytes()).get(str(right['page']),{})
        # 檜扇 already had two OCR senses, each citing the entire spread
        # pair. Reconstruct their boundary even though the count is unchanged.
        if extension is None:
            valid_count = (marked_opening and count == len(definitions) == 2
                           and not review.get('redirect_unindexed') and slot['hold'] == '次コマへ続く'
                           and old['headword_index'].get('definition_status') == 'linked_ocr'
                           and review['boxes'][0] == slot['ocr_boxes']
                           and slot['end'] == len(left['raw_text'])
                           and reading.get('numbered', {}).get('completion')
                           and '(二)' in pages[1]['raw_text'])
        else:
            valid_count = bool(extension) and len(opening) == count and len(definitions) > count
        if (not valid_count or 'numbered' not in reading or not reading.get('join_verified')
                or slot['index_id']!=review['index_id'] or reading['index_id']!=review['index_id']
                or pages[1]['raw_text']!=reading['transcription']
                or numbered_parts(left['raw_text'][slot['start']:slot['end']],opening,reading)
                   !=(pages[0]['raw_text'],definitions)):
            raise ValueError('Changed numbered continuation')
    if extension is not None or 'leading_margin' in review:
        # A running title may have been appended to the incomplete entry.
        # Check its exact position and text in the excluded margin as well as
        # in the old citations below. Never discard a body box to make a join.
        margin=review['margin']
        evidence=review.get('trailing_margin', [])
        if len(set(margin))!=len(margin) or len(evidence)!=len(margin):
            raise ValueError('Missing trailing margin evidence')
        ref=left['lineage']
        for box,proof in zip(margin,evidence,strict=True):
            a,b,*xyxy=ref['ocr_regions'][box]
            if proof!=dict(box=box,xyxy=xyxy,quote=ref['ocr'][a:b]):
                raise ValueError('Changed trailing margin evidence')
    for page,part,kept,extras in zip(pages,pages[0]['lineage']['joined']['parts'],
            review['boxes'],[review['margin'],boxes],strict=True):
        ref=page['lineage']
        if kept!=[v['box'] for v in part['ocr_ranges']] or set(kept)&set(extras):
            raise ValueError('Unexpected OCR ranges')
        if page is pages[1] and 'leading_margin' in review:
            # Some whole-entry citations include both running heads at
            # the page break. Preserve them in the old citation only.
            a,b,*rect=ref['ocr_regions'][0]
            if (extension is not None or extras or not review['margin']
                    or 0 not in right['lineage']['excluded'] or 0 in kept
                    or not kept or kept[0]!=1 or a!=0 or b<=a
                    or b>ref['ocr_regions'][1][0] or rect[0]<ref['ocr_regions'][1][4]
                    or review['leading_margin']!=dict(box=0,xyxy=rect,quote=ref['ocr'][a:b])):
                raise ValueError('Unverified leading margin')
            expected.append(('992954',page['page'],a,b,ref['ocr'][a:b]))
        if extension is not None and page is pages[1]:
            # The original publication stopped at the page break. Require
            # the complete first fragment and pin the entire new prefix.
            # Several senses may repeat the same whole-entry citations.
            # Their count is pinned above and every copy is checked below.
            if (not expected
                    or (count>1 and not additional_senses and not definitions[-1].endswith(part['text']))
                    or extras or review.get('additional_ruby')
                    or not matches_legacy_lines(old['original_text'],[c[-1] for c in expected])
                    or part['page']!=next_spread(pages[0]['page'])
                    or part['ocr_ranges']!=right['lineage']['leading_fragment']['ocr_ranges']
                    or extension!=dict(page=page['page'],sha256=digest(canonical(part)))):
                raise ValueError('Unverified extension of incomplete OCR')
            continue
        # A marginal reading may have its own OCR box omitted by the old
        # parser. Retain it in the new image evidence, never drop body text.
        omitted={p['box'] for p in review.get('tail_fragments', [])} if page is pages[1] else set()
        ruby_key='additional_ruby' if page is pages[1] else 'opening_ruby'
        if ruby_key in review:
            for ruby in review[ruby_key]:
                box=ruby['box']
                if box not in kept or box in omitted or len(kept)<2 or not ruby['note']:
                    raise ValueError('Invalid continuation ruby')
                a,b,x,y,u,v=ref['ocr_regions'][box]
                if (ruby['xyxy']!=[x,y,u,v] or ruby['quote']!=ref['ocr'][a:b]
                        or not aligned_ruby(ref['ocr_regions'],kept,ruby)):
                    raise ValueError('Unverified continuation ruby')
                omitted.add(box)
        if page is pages[0] and 'opening_fragments' in review:
            if omitted:
                raise ValueError('Conflicting opening evidence')
            fragments = review['opening_fragments']
            if extension is not None:
                # A missing head mark and a missing second scan can coexist.
                # Only accept one small mark at the top of the first column.
                # The old text and the new tail are independently pinned.
                if len(fragments) != 1 or len(kept) < 3 or fragments[0]['box'] != kept[1]:
                    raise ValueError('Unexpected opening marks')
                _, _, left_x, top, right_x, _ = ref['ocr_regions'][kept[0]]
                mark = fragments[0]
                x, y, u, v = mark['xyxy']
                if (mark['quote'] != '+' or not left_x <= x < u <= right_x+1
                        or not 0 <= top-y <= 2 or not 0 < v-y <= 32):
                    raise ValueError('Unverified opening mark')
            omitted = opening_fragments(ref, part, fragments)
        # Compare in legacy order only. On 459 the 月蝕 reading used to
        # precede its column. Keep the image reading and all spans intact.
        if page is pages[0] and review.get('legacy_order') == [436,438]:
            if (review['index_id'] != 'GENKAI:027835' or page['page'] != 459
                    or part['image_sha256'] != '96f9452638aeecc7910f23076286eec251f40337d5cdd20091e0c46aee0d956a'
                    or kept[6:9] != [438,436,437] or omitted != {437,442}
                    or ref['ocr_regions'][436] != [2912,2917,1459,2617,1500,2737]
                    or ref['ocr_regions'][438] != [2919,2943,1411,2183,1480,2971]
                    or ref['ocr_regions'][443] != [3010,3033,1159,2184,1215,2920]
                    or ref['ocr'][2912:2917] != 'グワツソク'
                    or ref['ocr'][2919:2943] != '會シテ、月ノ光リヲ蝕スルヲ月蝕トイフ、望ニアリ。'):
                raise ValueError('Unverified lunar eclipse reading')
            kept = [*kept[:6],436,438,*kept[8:]]
        elif page is pages[0] and 'legacy_order' in review:
            top, bottom = review['legacy_order']
            if (review['index_id'] != 'GENKAI:022502' or page['page'] != 379
                    or part['image_sha256'] != '3b7b21088462d469ed3754fccf6d44bbe5e0d170ae53d9fcfe42ccf691f59700'
                    or (top,bottom) != (423,424) or kept[5:7] != [bottom,top]
                    or ref['ocr_regions'][top] != [3213,3225,1229,2163,1279,2471]
                    or ref['ocr_regions'][bottom] != [3225,3227,1226,2481,1293,2607]
                    or ref['ocr'][3213:3227] != '(二)倒レタルヨリ起ス。起竪'
                    or omitted != {418,422,426,434,441}):
                raise ValueError('Unverified legacy column order')
            kept = [*kept[:5], top, bottom, *kept[7:]]
        for box in kept+extras:
            if box in omitted:
                continue
            a,b,*_=ref['ocr_regions'][box]
            expected.append(('992954',page['page'],a,b,ref['ocr'][a:b]))
    if ('unparsed_marker' in review or (marked_opening and extension is None)) and not matches_legacy_lines(
            old['original_text'], [c[-1] for c in expected]):
        raise ValueError('Merged continuation text mismatch')
    for sense in old['senses']:
        if expected!=[(c['source_id'],c['page'],c['span_start'],c['span_end'],c['quote']) for c in sense['citations']]:
            raise ValueError('Previous citation mismatch')


def matches_legacy_lines(text, lines):
    """Permit optional line breaks only between verified complete OCR boxes."""
    offsets={0}
    for line in lines:
        offsets={i+len(part) for i in offsets for part in ([line,'\n'+line] if i else [line])
                 if text.startswith(part,i)}
    return len(text) in offsets


def check_empty_index(target, ref, review):
    """A new joined gloss must not silently displace an existing OCR gloss."""
    if (target['id']!=review['index_only_id'] or target['senses'] or target.get('examples')
            or target['headword_index'].get('definition_status')!='unlinked'
            or set(review)!={'index_only_id','index_id','following_id','record_sha256','boxes','note'}
            or not review['note']
            or review['boxes']!=[[r['box'] for r in part['ocr_ranges']] for part in ref['parts']]):
        raise ValueError('Expected an unoccupied, image-pinned continuation destination')


def plan_joined(records, existing, snapshot, catalog):
    """Bind a cross-page gloss while retaining the identity and history of any earlier OCR."""
    from .genkai_binding import _publication_plan
    from ..storage import canonical
    if not records:
        return [],[]
    record,=records
    pages=snapshot['pages']
    ref=pages[0]['lineage']['joined']
    review=json.loads(READINGS.parent.parent.joinpath(f"genkai-{pages[1]['page']}-join.json").read_bytes())
    key=review['index_id']
    reading = json.loads(READINGS.read_bytes())[str(pages[1]['page'])]
    if 'opening_conflict' in reading and (
            review.get('previous_id') != reading['opening_conflict']['previous_id']
            or 'index_only_id' in review or 'missing_tail' in review or review.get('following_boxes')):
        raise ValueError('Continuation does not resolve the pinned OCR conflict')
    if (key!=ref['index_id'] or review['following_id']!=ref['following_id']
            or record['record_sha256']!=review['record_sha256'] or record['image_reference']['parts']!=ref['parts']):
        raise ValueError('Joined record is not the inspected extraction')
    target,=[o for o in existing if o.get('headword_index',{}).get('entry_id')==key]
    if 'machine_extraction' in target:
        if target['machine_extraction'].get('image_correction',{}).get('joined')!=review:
            raise ValueError('Another extraction already occupies this entry')
        return _publication_plan(records,existing,snapshot,catalog)
    redirect=review.get('redirect_unindexed',False)
    if 'index_only_id' in review:
        check_empty_index(target,ref,review)
        old=None
    elif redirect:
        old,=[o for o in existing if o['id']==review['previous_id']]
        if target['senses'] or target['id']==old['id']:
            raise ValueError('Continuation destination already occupied')
    else:
        old=target
    rows=existing
    if old is not None:
        verify_legacy(old,pages,review)
        rows=[o for o in existing if o['id']!=old['id']]
        if not redirect:
            rows.append(dict(old,senses=[]))
    items,errors=_publication_plan(records,rows,snapshot,catalog)
    if errors:
        return [],errors
    item,=items
    detail=item['detail']
    if detail['id']!=target['id'] or not item['added_senses'] or item.get('redirect'):
        raise ValueError('Continuation changed the target identity')
    machine=detail['machine_extraction']
    audit=dict(joined=review,audit_sha256=digest(canonical(review)),quote_sha256=digest(record['raw_text'].encode()))
    if old is not None:
        machine.update(previous_ocr_text=old['original_text'],previous_ocr_senses=old['senses'])
        audit.update(previous_id=old['id'],headword=old['headword'])
    machine['image_correction']=audit
    if redirect:
        item['redirect']=machine['image_correction']
        item['redirect']['previous_sha256']=review['previous_sha256']
    machine['image_reference']={**machine['image_reference'],'category':'左頁下段から次のコマの右頁上段',
                                'ocr_boxes':review['boxes'][0]}
    detail['original_text']=record['raw_text']
    return items,errors
