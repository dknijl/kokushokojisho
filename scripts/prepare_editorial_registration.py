"""Verify local Genkai and Setsuyo review records before staging dictionary entries."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from functools import cache, lru_cache
import json
from pathlib import Path
import re

from kokusho_etl.genkai_scans import next_spread
from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.genkai_binding import load_catalog
from kokusho_etl.storage import canonical, digest
from scripts import setsuyo_original


GENKAI_IMAGE_REVIEWS = Path('data/editorial/genkai-registration-image.json')
GENKAI_REGISTRATION_MERGES = Path('data/editorial/genkai-registration-merges.json')
GENKAI_CORRECTED_MERGES = Path('data/editorial/genkai-registration-corrected-merges.json')
GENKAI_LEGACY_PARTITIONS = Path('data/editorial/genkai-registration-partitions.json')
GENKAI_INDEXED_TAIL_SPLITS = Path('data/editorial/genkai-registration-indexed-tails.json')
GENKAI_REVIEWED_GLYPHS = Path('data/editorial/genkai-registration-glyphs.json')
GENKAI_DETACHED_DEFINITIONS = Path('data/editorial/genkai-registration-detached.json')
GENKAI_RELOCATED_DEFINITIONS = Path('data/editorial/genkai-registration-relocations.json')
GENKAI_SCAN_TRANSCRIPTIONS = Path('data/editorial/genkai-registration-scan-transcriptions.json')
SETSUYO_REGISTRATION_HOLDS = Path('data/editorial/setsuyo-registration-holds.json')
SETSUYO_FRAME_REVIEWS = Path('data/editorial/setsuyo-registration-frame-reviews.json')
SETSUYO_ADJUDICATIONS = Path('data/editorial/setsuyo-registration-adjudications.json')
SETSUYO_READING_SUPPLEMENTS = Path('data/editorial/setsuyo-registration-readings.json')
SETSUYO_NOTE_SUPPLEMENTS = Path('data/editorial/setsuyo-registration-notes.json')
VARIANT_MIGRATION = Path('db/migrations/002_variants.sql')
SENSE_MARKER_WIDTH = str.maketrans('（）', '()')
GENKAI_CLOSING_QUOTATIONS = re.compile(r'(?:「[^「」]+」|『[^『』]+』)+')
GENKAI_TRAILING_QUALIFIER = re.compile(r'。\([^()。]{1,24}\)$')
SETSUYO_COUNTED_HEADING = re.compile(
    r'^\s*[「『]?(?P<word>[㐀-䶿一-鿿][㐀-䶿一-鿿々]*)[」』]?'
    r'(?:の)?(?P<count>[一二三四五六七八九十])字(?:[。、「『）)]|$|で|と|を|、)'
)
SETSUYO_NON_HEADWORD = re.compile(
    r'独立(?:した)?(?:見出し|項目|項)(?:(?:には?|とは?|としては?)(?:しない|採らない|扱わない)'
    r'|はない|ではない|でない)(?=[。、]|$)'
    r'|独立(?:した)?(?:見出し|項目|項)ではなく(?:[、。]|傍注|本文|注記|説明|前項|引用)'
)
SETSUYO_ANNOTATION_MARK = re.compile(
    r'(?:独立語なし|見出し(?:とは|と)しない|見出しではない|独立見出しとして数えない)(?=[。、]|$)'
    r'|(?:前項[^。]{0,16}|先行[^。]{0,16}|故事)(?:本文|説明|注記)(?:中|内|末尾|の続き|の一部)'
    r'|(?:本文|説明|注記)(?:中|内|末尾)(?:の|にある)(?:小?朱点|小?朱線)'
    r'|(?:朱|赤)線の別検出。重複語を作らず'
)
SETSUYO_UNCERTAIN_ANNOTATION = re.compile(
    r'未確定|確定せず|保留|精査|再確認|要確認|不明|断定|可能性|判読|候補|らし|見える|みられる|相当|似る'
)
GENKAI_NAMED_REFERENCE = re.compile(
    r'(?P<word>[\u3040-\u30ff\u3400-\u9fff々]+?)'
    r'(?:[（(](?P<pos>他動|自動)[）)])?'
    r'(?P<relation>ヲ見ヨ|ノ訛|ノ古言|ノ古名|ノ略|ノ誤|ノ音便|ノ轉)。'
)
GENKAI_LITERAL_REFERENCE = re.compile(
    r'(?:(?:(?:鳥|獸|蟲|魚|樹|草|紙|尺度|酒樽|罰)ノ名|麥ノ類|佛經ノ語)、)?'
    r'(?P<word>[\u3040-\u30ff\u3400-\u9fff々]+?)'
    r'(?:[（(](?P<pos>他動|自動)[）)])?'
    r'(?P<relation>、?ノ條ヲ見ヨ|ノ條ニ(?:收メタリ|註ス)|ヲ見ヨ|トイフニ同ジ|ニ同ジ'
    r'|ノ一、其條ヲ見ヨ|ノ(?:約|略)、其條ヲ見ヨ|ノ訛|ノ音便)。'
)
GENKAI_PRINTED_REFERENCE = re.compile(r'ニ同ジ。|ヲ見ヨ。|ノ(?:訛|古言|古名|略|誤|音便|轉)[。、]')
GENKAI_INFLECTED_REFERENCE = re.compile(r'(?P<word>[ぁ-ゖ]+)（規、(?P<rule>[一二三四])）ニ同ジ。')
GENKAI_INDEX_REFERENCE_SPELLINGS = {'大嘗會': '大甞會', 'あるへいたう': 'アルヘイたう'}
GENKAI_RUBY_VERIFIED_REFERENCE_SPELLINGS = {'三種神器': '三種神噐', '郞等': '郎等'}


def read_rows(raw):
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


@cache
def file_hash(path):
    return digest(path.read_bytes())


def quote_segment(page, start, end, rect):
    x, y, right, bottom = rect
    return dict(source_id=page['source_id'], page=page['page'], raw_text=page['raw_text'][start:end],
                char_start=start, char_end=end, source_url=page['source_url'],
                iiif_canvas_id=page['iiif_canvas_id'], volume=page.get('volume', '本文'),
                image_region=[x, y, right - x, bottom - y])


def review_region(page, region, *, preserve_duplicates=False, positions=None):
    # Dot's review box numbers refer to its reading-order view. Identify the
    # retained OCR interval by the original rectangle AND the original text.
    boxes = (enumerate(page['line_regions']) if positions is None
             else positions.get(tuple(region['xyxy']), ()))
    matches = [(i, box) for i, box in boxes if box[2:] == region['xyxy']
               and page['raw_text'][box[0]:box[1]] == region['ocr_quote']]
    if not matches or (len(matches) != 1 and not preserve_duplicates):
        return None
    first = matches[0][1]
    segment = quote_segment(page, *first[:2], first[2:])
    if len(matches) > 1:
        # All copies describe a single physical position; retain every provider offset.
        segment['ocr_ranges'] = [dict(box=i, char_start=start, char_end=end, raw_text=region['ocr_quote'])
                                 for i, (start, end, *_rect) in matches]
    return segment


def clip_review_parts(parts, start, end):
    """Project a range in the joined review text back to provider offsets."""
    offset = 0
    for part in parts:
        segment_end = offset + len(part['raw_text'])
        a = max(start, offset) - offset
        b = min(end, segment_end) - offset
        if a < b:
            clipped = dict(part, raw_text=part['raw_text'][a:b],
                           char_start=part['char_start'] + a, char_end=part['char_start'] + b)
            if 'ocr_ranges' in part:
                clipped['ocr_ranges'] = [dict(r, char_start=r['char_start'] + a, char_end=r['char_start'] + b,
                                              raw_text=r['raw_text'][a:b]) for r in part['ocr_ranges']]
            yield clipped
        offset = segment_end


def genkai_senses(review, parts, index):
    """Accept only an unambiguous literal body and keep each printed sense separate."""
    if not parts or not review or not (review.endswith(('。', '。』', '。」'))
                                       or GENKAI_TRAILING_QUALIFIER.search(review.translate(SENSE_MARKER_WIDTH))):
        return None
    text = ''.join(part['raw_text'] for part in parts)
    comparable = text.translate(SENSE_MARKER_WIDTH)
    review_key = review.translate(SENSE_MARKER_WIDTH)
    if not comparable.endswith(review_key) or comparable.find(review_key) != comparable.rfind(review_key):
        return None
    start = len(text) - len(review)
    prefix = text[:start]
    # Parenthesis width can differ in the review note. Quote the retained OCR.
    review = text[start:]
    kana = re.sub(r'[\-－・·]', '', index['reading'])
    if not kana or not re.sub(r'[\-－・·]', '', prefix.lstrip('{「『【')).startswith(kana):
        return None
    if index['heading'] != index['reading'] and index['heading'] not in prefix:
        return None
    # A long prefix or a preceding sentence can hide an omitted definition.
    if len(prefix) > 60 or re.search(r'。|[（(][一二三四五六七八九十]+[）)]', prefix):
        return None
    numbers = list(re.finditer(r'[（(]([一二三四五六七八九十])[）)]', review))
    if numbers:
        if (numbers[0].start() != 0 or len(numbers) < 2
                or ''.join(m[1] for m in numbers) != '一二三四五六七八九十'[:len(numbers)]):
            return None
        bounds = [(m.end(), numbers[i + 1].start() if i + 1 < len(numbers) else len(review))
                  for i, m in enumerate(numbers)]
    else:
        bounds = [(0, len(review))]
    senses = []
    for left, right in bounds:
        if left >= right:
            return None
        citations = list(clip_review_parts(parts, start + left, start + right))
        if ''.join(c['raw_text'] for c in citations) != review[left:right]:
            raise ValueError('Genkai sense differs from OCR intervals')
        senses.append(dict(text=review[left:right], source_segments=citations))
    return senses


def genkai_senses_and_quotations(review, parts, index):
    """Keep literal quotations after a complete sense separate from definition text."""
    if not review or not review.endswith('。'):
        return None
    seen = ''.join(p['raw_text'] for p in parts)
    comparable = seen.translate(SENSE_MARKER_WIDTH)
    key = review.translate(SENSE_MARKER_WIDTH)
    start = comparable.find(key)
    if start < 0 or start != comparable.rfind(key):
        return None
    end = start + len(key)
    after = seen[end:]
    if not GENKAI_CLOSING_QUOTATIONS.fullmatch(after):
        return None
    senses = genkai_senses(review, list(clip_review_parts(parts, 0, end)), index)
    if not senses:
        return None
    return dict(senses=senses, printed_context=[dict(text=after,
                                                      source_segments=list(clip_review_parts(parts, end, len(seen))))])


def genkai_reviewed_glyph(pin, row, index, parts, regions, pages, image_hashes):
    """Bind one visually checked character to its original OCR box and literal sense."""
    if (pin['receipt_sha256'] != row['receipt_sha256']
            or image_hashes.get(pin['page']) != pin['image_sha256']):
        raise ValueError(f"Genkai glyph review source changed: {row['index_id']}")
    region, = [r for r in regions if r.get('page', row['page']) == pin['page'] and r['box'] == pin['box']
               and r['xyxy'] == pin['xyxy'] and r['ocr_quote'] == pin['ocr_quote']]
    page = pages[pin['page']]
    previous = review_region(page, region, preserve_duplicates=True)
    j, k = pin['box_offset'], pin['review_offset']
    body, raw = row['review_text'], previous['raw_text']
    marked = pin['printed']
    if not (len(marked) == 1 and 0 <= j < len(raw) and 0 <= k < len(body) and body[k] == pin['reviewed']):
        raise ValueError(f"Invalid Genkai glyph review offset: {row['index_id']}")
    bounds = previous['char_start'], previous['char_end']
    position, = [i for i, p in enumerate(parts) if p['page'] == pin['page']
                 and (p['char_start'], p['char_end']) == bounds]
    position_in_text = sum(len(p['raw_text']) for p in parts[:position]) + j
    position_in_review = sum(len(p['raw_text']) for p in parts) - len(body) + k
    if position_in_text != position_in_review:
        raise ValueError(f"Genkai glyph is outside the reviewed sense: {row['index_id']}")
    provider = previous.get('ocr_ranges')
    if provider is None:
        box, = [i for i, (a, b, *_coords) in enumerate(page['line_regions']) if (a, b) == bounds]
        provider = [dict(box=box, char_start=bounds[0], char_end=bounds[1], raw_text=raw)]
    segments = list(parts)
    segments[position] = dict(previous, raw_text=raw[:j] + marked + raw[j+1:], ocr_ranges=provider,
                              evidence_kind='image_transcription_unreviewed')
    corrected = body[:k] + marked + body[k+1:]
    senses = genkai_senses(corrected, segments, index)
    if not senses or not any(p.get('evidence_kind') == 'image_transcription_unreviewed'
                             for s in senses for p in s['source_segments']):
        return None
    return dict(senses=senses, image_note=pin['note'], verified_glyph=dict(page=pin['page'],
                previous_ocr=raw[j], review=body[k], printed=marked))


def image_genkai_fields(review, row, pages, regions):
    """Reconcile exact per-scan image transcription with the retained OCR boxes."""
    if review['receipt_sha256'] != row['receipt_sha256'] or not review['note'].strip():
        raise ValueError('Genkai image transcription refers to a different review receipt')
    verified = {(r['page'], r['box']): r for r in regions}
    if [p['page'] for p in review['parts']] != [row['page'], next_spread(row['page'])]:
        raise ValueError('Genkai image transcription does not span consecutive leaves')

    def segment(fragment):
        n = fragment['page']
        page = pages[n]
        r = verified[(n, fragment['box'])]
        proof = review_region(page, r)
        x, y, right, bottom = r['xyxy']
        left, top, end_x, end_y = fragment['xyxy']
        if proof is None or proof['raw_text'] != fragment['ocr'] or not (
                x <= left < end_x <= right and y <= top < end_y <= bottom):
            raise ValueError('Genkai image transcription has a different source box')
        prefix, word = fragment['ocr_prefix'], fragment['quote']
        if not word or not r['ocr_quote'].startswith(prefix) or len(prefix) >= len(r['ocr_quote']):
            raise ValueError('Genkai image transcription has an invalid source span')
        a, b = proof['char_start'] + len(prefix), proof['char_end']
        bounds = [left, top, end_x - left, end_y - top]
        part = dict(proof, char_start=0, char_end=len(word), raw_text=word, image_region=bounds,
                    evidence_kind='image_transcription_unreviewed', ocr_ranges=[dict(
                        box=fragment['box'], char_start=a, char_end=b, raw_text=page['raw_text'][a:b])])
        return part

    parts = [segment(p) for p in review['parts']]
    text = ''.join(p['raw_text'] for p in parts)
    if row['review_text'] != text + review['variant']['quote'] + '。':
        raise ValueError('Genkai prior review does not match the split between definition and printed variant')
    variant = segment(review['variant'])
    return dict(senses=[dict(text=text, source_segments=parts)],
                variants=[dict(text=variant['raw_text'], source_segments=[variant])], image_note=review['note'])


def genkai_named_reference(key, senses, targets, *, literal_review=False, quotative_review=False,
                           printed_reading=None):
    """Bind a named printed cross-reference to one stable index ID."""
    if len(senses) != 1:
        return None
    pattern = GENKAI_LITERAL_REFERENCE if literal_review else GENKAI_NAMED_REFERENCE
    match = pattern.fullmatch(senses[0]['text'])
    if match is None or match['word'] in ('次', '次條', '前', '前條', '前前條', '其條', '其条', 'ソノ', '同', '上', '下'):
        return None
    if match['relation'] == 'トイフニ同ジ' and not quotative_review:
        return None
    word = match['word']
    catalog_word = word
    if literal_review and word not in targets:
        catalog_word = GENKAI_INDEX_REFERENCE_SPELLINGS.get(word, word)
        if printed_reading:
            catalog_word = GENKAI_RUBY_VERIFIED_REFERENCE_SPELLINGS.get(word, catalog_word)
    selected = [e for e in targets.get(catalog_word, []) if e['key'] != key and (
        match['pos'] is None or (e['part_of_speech'] or '').partition('・')[0] == match['pos'])
        and (printed_reading is None or e['reading'] == printed_reading)]
    if len(selected) != 1:
        return None
    entry, = selected
    reference = dict(index_id=entry['key'], word=word, part_of_speech=match['pos'], relation=match['relation'])
    if printed_reading or catalog_word != word:
        reference['catalog_word'] = printed_reading or catalog_word
    return reference


def genkai_inflected_reference(row, fields, targets):
    """Distinguish homographic verbs by the printed inflection rule and graph."""
    sense, = fields['senses']
    match = GENKAI_INFLECTED_REFERENCE.fullmatch(sense['text'])
    heading = fields['scan_transcription_heading'][-1]['raw_text']
    part_of_speech = (row['part_of_speech'] or '').partition('・')[0]
    if match is None or part_of_speech not in ('他動', '自動') or heading not in row['headwords']:
        raise ValueError(f'Genkai inflected reference has no attested graph or rule: {row["key"]}')
    grammar = f'{part_of_speech}・規・{match["rule"]}'
    selected = [entry for entry in targets.get(match['word'], []) if entry['key'] != row['key']
                and entry['reading'] == match['word'] and entry['part_of_speech'] == grammar
                and heading in entry['headwords']]
    if len(selected) != 1:
        raise ValueError(f'Genkai inflected reference does not select one index entry: {row["key"]}')
    return dict(index_id=selected[0]['key'], word=match['word'], part_of_speech=part_of_speech, relation='ニ同ジ')


def follow_genkai_receipts(record, pins, known_hashes, load_receipt, key):
    """Recover source boxes through a chain of unchanged review records."""
    chain = []
    seen = set()
    while not record.get('source_regions') and record.get('prior_record'):
        filename = record.get('prior_receipt')
        if not filename or filename in seen:
            raise ValueError('Broken Genkai review receipt chain')
        seen.add(filename)
        previous, sha = load_receipt(filename)
        prior = record['prior_record']
        if (sha != record.get('prior_receipt_sha256') or sha != known_hashes.get(filename, sha)
                or prior not in previous['records']
                or prior.get('index_id', prior.get('index', {}).get('index_id')) != key):
            raise ValueError('Genkai antecedent does not match its retained receipt')
        for label in ('image_sha256', 'continuation_image_sha256'):
            if previous.get(label) and pins.get(label) and previous[label] != pins[label]:
                raise ValueError('Genkai review chain has different scan images')
        pins = {**previous, **{k: v for k, v in pins.items() if v is not None}}
        chain.append(dict(receipt=filename, sha256=sha))
        record = prior
    return record.get('source_regions', []), pins, chain


def genkai_detached_definition(page, scan, crop, record, review, index):
    """Accept a literal definition separately boxed and read with its printed heading."""
    marker = record['heading_and_context_boxes']
    regions = record['source_regions']
    if (len(marker) < 3 or marker != sorted(set(marker)) or len(regions) != 1
            or record['heading'] != index['heading'] or record['reading'] != index['reading']
            or record['printed_body_draft'] != review or regions[0]['quote'] != review
            or not review.endswith('。') or re.search(r'[（(][一二三四五六七八九十]+[）)]', review)):
        return None
    region, = regions
    if region['box'] not in marker[2:] or any(not 0 <= i < len(page['line_regions']) for i in marker):
        return None
    start, end, *rect = page['line_regions'][region['box']]
    a, b, *_rect = page['line_regions'][marker[0]]
    reading = re.sub(r'[-－・·]', '', page['raw_text'][a:b])
    if (reading != index['reading'] or rect != region['xyxy'] or page['raw_text'][start:end] != review
            or not crop.is_file() or file_hash(crop) != record['crop_sha256']
            or not review_crop_matches(scan, crop, record['crop_xyxy'], max_difference=1)):
        return None
    left, top, right, bottom = record['crop_xyxy']
    for box in marker:
        x, y, end_x, end_y = page['line_regions'][box][2:]
        if not (left <= x < end_x <= right and top <= y < end_y <= bottom):
            return None
    evidence = dict(crop=crop.name, crop_sha256=record['crop_sha256'], crop_xyxy=record['crop_xyxy'],
                    header_and_context_boxes=marker, definition_box=region['box'])
    for key in ('printed_etymology', 'printed_addendum'):
        if key in record:
            evidence[key] = record[key]
    return dict(senses=[dict(text=review, source_segments=[quote_segment(page, start, end, rect)])],
                image_note=record['note'], detached_definition=evidence)


def genkai_relocated_definition(pin, page, regions, index, scan_sha, receipt_sha):
    """Keep the catalog's erratum and cite the independently checked printed definition."""
    if (pin['page'] != page['page'] or pin['index_page'] != index['page']
            or scan_sha != pin['image_sha256'] or receipt_sha != pin['receipt_sha256']):
        return None
    mapped = {r['box']: r for r in regions if r['page'] == pin['page']}
    heading = review_region(page, mapped[pin['heading_box']])
    body = review_region(page, mapped[pin['body_box']])
    if (heading is None or body is None or heading['raw_text'] != index['heading']
            or body['raw_text'].count('〓') != 1 or body['raw_text'].replace('〓', 'ヿ') != pin['quote']):
        return None
    x, y, w, h = heading['image_region']
    a, b, c, _d = body['image_region']
    if not (x < a + c and a < x + w and 0 <= b - (y + h) <= 20):
        return None
    part = dict(body, char_start=0, char_end=len(pin['quote']), raw_text=pin['quote'],
                evidence_kind='image_transcription_unreviewed', ocr_ranges=[dict(
                    box=pin['body_box'], char_start=body['char_start'], char_end=body['char_end'],
                    raw_text=body['raw_text'])])
    return dict(senses=[dict(text=pin['quote'], source_segments=[part])], image_note=pin['note'],
                relocated_definition=dict(index_page=pin['index_page'], page=pin['page']))


@cache
def image_size(path):
    from PIL import Image

    with Image.open(path) as image:
        return image.size


def genkai_scan_fields(pin, row, pages, scans, *, source_positions=None):
    """Bind an independent reading to its scan and retain the original OCR evidence."""
    key, n = row['index_id'], row['page']
    hashes = {int(p): sha for p, sha in pin['image_sha256'].items()}
    if (pin['receipt_sha256'] != row['receipt_sha256']
            or pin['index_reading'] != row['reading'] or pin['index_heading'] != row['heading']
            or sorted(hashes) not in ([n], [n, next_spread(n)]) or not pin['note'].strip()):
        raise ValueError(f'Genkai scan review has a different index, receipt or spread: {key}')
    scans_by_page = {p: scans / f'{p}.jpg' for p in hashes}
    if any(file_hash(path) != hashes[p] for p, path in scans_by_page.items()):
        raise ValueError(f'Genkai scan review image digest changed: {key}')

    def segment(fragment):
        p, i, quote = (fragment[k] for k in ('page', 'box', 'quote'))
        page = pages[p]
        if p not in hashes or type(i) is not int or not 0 <= i < len(page['line_regions']) or not quote.strip():
            raise ValueError(f'Invalid Genkai scan review fragment: {key}')
        a, b, *rect = page['line_regions'][i]
        original = page['raw_text'][a:b]
        l, t, r, d = fragment['xyxy']
        w, h = image_size(scans_by_page[p])
        start, end = fragment.get('ocr_slice', (0, len(original)))
        if (original != fragment['ocr'] or not 0 <= start < end <= len(original)
                or not 0 <= l < r <= w or not 0 <= t < d <= h
                or not (max(l, rect[0]) < min(r, rect[2]) and max(t, rect[1]) < min(d, rect[3]))):
            raise ValueError(f'Genkai scan review fragment no longer matches its OCR source: {key}')
        positions = None
        if source_positions is not None:
            positions = source_positions.get(p)
            if positions is None:
                positions = defaultdict(list)
                for ordinal, box in enumerate(page['line_regions']):
                    positions[tuple(box[2:])].append((ordinal, box))
                source_positions[p] = positions
        proof = review_region(page, dict(xyxy=rect, ocr_quote=original), preserve_duplicates=True,
                              positions=positions)
        ranges = proof.get('ocr_ranges', [dict(box=i, char_start=a)])
        ocr_ranges = [dict(box=span['box'], char_start=span['char_start'] + start,
                           char_end=span['char_start'] + end, raw_text=original[start:end]) for span in ranges]
        return dict(proof, raw_text=quote, char_start=0, char_end=len(quote),
                    image_region=[l, t, r - l, d - t], ocr_ranges=ocr_ranges,
                    evidence_kind='image_transcription_unreviewed')

    heading = [segment(part) for part in pin['printed_heading']]
    if not heading or {part['page'] for part in heading} != {n}:
        raise ValueError(f'Genkai scan review lost its printed heading: {key}')
    fields = {}
    used_pages = {n}
    if anchor := pin.get('previous_entry_heading') or pin.get('next_entry_heading'):
        fields['reference_target_heading'] = [segment(anchor)]
    if tail := pin.get('previous_entry_tail'):
        fields['reference_target_tail'] = [segment(tail)]
    for name in ('senses', 'variants', 'printed_context'):
        for group in pin.get(name, []):
            tail = group[-1] if name == 'senses' and group and 'rgb_sha256' in group[-1] else None
            parts = [segment(fragment) for fragment in (group[:-1] if tail else group)]
            if tail:
                parts.append(genkai_image_tail(tail, parts, pages[n], scans_by_page[n], key))
            order = [part['page'] for part in parts]
            if not parts or order != sorted(order):
                raise ValueError(f'Genkai scan review has unordered or empty source fragments: {key}')
            used_pages.update(order)
            fields.setdefault(name, []).append(dict(text=''.join(p['raw_text'] for p in parts),
                                                     source_segments=parts))
    if used_pages != hashes.keys() or not fields.get('senses'):
        raise ValueError(f'Genkai scan review lost a definition or source scan: {key}')
    return dict(image_sha256=hashes, image_note=pin['note'], scan_transcription_heading=heading, **fields)


def genkai_citation_position(change, key):
    field, value, part = (change[k] for k in ('field', 'value', 'part'))
    if (field not in ('printed_heading', 'senses', 'variants', 'printed_context')
            or any(type(i) is not int or i < 0 for i in (value, part))
            or (field == 'printed_heading' and value != 0)):
        raise ValueError(f'Invalid Genkai citation frame position: {key}')
    return field, value, part


def genkai_corrected_frame_fields(pin, amendment, row, pages, scans):
    """Rebind only the reviewed rectangles. Keep the old scan proof for archived OCR."""
    key = row['index_id']
    changes = amendment['corrections']
    if (not changes or not amendment['note'].strip()
            or amendment['image_sha256'] != pin['image_sha256']):
        raise ValueError(f'Genkai citation frame amendment lost its source proof: {key}')
    corrected = deepcopy(pin)
    seen = set()
    for change in changes:
        position = genkai_citation_position(change, key)
        field, value, part = position
        groups = [corrected['printed_heading']] if field == 'printed_heading' else corrected.get(field, [])
        if position in seen or value >= len(groups) or part >= len(groups[value]):
            raise ValueError(f'Invalid or repeated Genkai citation frame position: {key}')
        fragment = groups[value][part]
        if (any(fragment[k] != change[k] for k in ('page', 'box', 'quote'))
                or fragment['xyxy'] != change['old_xyxy'] or 'rgb_sha256' in fragment
                or fragment['xyxy'] == change['new_xyxy']
                or any(type(n) is not int for n in change['new_xyxy'])):
            raise ValueError(f'Genkai citation frame amendment changed its original fragment: {key}')
        fragment['xyxy'] = change['new_xyxy']
        seen.add(position)
    return genkai_scan_fields(corrected, row, pages, scans)


def genkai_image_tail(tail, parts, page, scan, key):
    """Cite the printed end of a definition when OCR skipped the next column."""
    rect = tail['xyxy']
    left, top, right, bottom = rect
    quote = tail['quote']
    if not parts or tail['page'] != page['page'] or parts[-1]['page'] != page['page'] or not quote.strip():
        raise ValueError(f'Genkai image tail is missing its preceding source: {key}')
    previous_x, previous_y, previous_width, _height = parts[-1]['image_region']
    image = load_rgb_scan(scan)
    if (visible_crop_bounds(rect, *image.size) != rect
            or not 0 < previous_x - left <= 2 * previous_width
            or right > previous_x or bottom > previous_y
            or any(max(left, x) < min(right, end_x) and max(top, y) < min(bottom, end_y)
                   for _a, _b, x, y, end_x, end_y in page['line_regions'])
            or digest(image.crop(rect).tobytes()) != tail['rgb_sha256']):
        raise ValueError(f'Genkai image tail does not match the unrecognized next column: {key}')
    return dict(quote_segment(page, 0, 0, rect), char_end=len(quote), raw_text=quote,
                evidence_kind='image_transcription_unreviewed', ocr_ranges=[])


def genkai_previous_reference(row, fields, previous, intended_key):
    """Resolve a printed preceding-entry reference on the same original column band."""
    key, page = row['index_id'], row['page']
    target, = fields['reference_target_heading']
    source = fields['scan_transcription_heading'][0]
    sense, = fields['senses']
    x, y, width, height = source['image_region']
    right, top, _, depth = target['image_region']
    adjacent = 0 < right - x <= 2 * width
    if tails := fields.get('reference_target_tail'):
        tail, = tails
        tail_x, tail_y, _, tail_height = tail['image_region']
        column_bottom = max(part['image_region'][1] + part['image_region'][3] for part in sense['source_segments'])
        adjacent = (tail['page'] == page and x < tail_x < right and tail_x - x <= 2 * width
                    and max(y, tail_y) < min(column_bottom, tail_y + tail_height))
    if (not previous or previous['key'] != intended_key or previous['page'] != page
            or source['page'] != page or target['page'] != page or target['raw_text'] != previous['reading']
            or not adjacent or not max(top, y) < min(top + depth, y + height)
            or sense['text'] not in ('前條ノ語ノ訛。', '前條ノ語ニ同ジ。', '前條ヲ見ヨ。')):
        raise ValueError(f'Genkai preceding-entry reference no longer matches the printed headings: {key}')
    return dict(index_id=intended_key, word=previous['reading'], part_of_speech=None,
                relation=sense['text'].removesuffix('。'))


def genkai_next_reference(row, fields, following, intended_key):
    """Verify that the next indexed heading follows the printed reference in the same band."""
    target, = fields['reference_target_heading']
    sense, = fields['senses']
    last = sense['source_segments'][-1]
    left, y, width, height = last['image_region']
    x, top, _, depth = target['image_region']
    same_column = abs(left - x) < width / 2 and 0 <= top - y - height <= 2 * width
    same_band = max(top, y) < min(top + depth, y + height)
    if headings := fields.get('scan_transcription_heading'):
        source = headings[0]
        start_x, start_y, start_width, start_depth = source['image_region']
        same_band |= (source['page'] == row['page'] and abs(start_x - left) < start_width / 2
                      and max(top, start_y) < min(top + depth, start_y + start_depth))
    next_column = width / 2 <= left - x <= 2 * width and same_band
    relation = sense['text'][sense['text'].rfind('、') + 1:].removesuffix('。')
    if (not following or intended_key != following['key'] or following['page'] != row['page']
            or target['page'] != row['page'] or last['page'] != row['page']
            or target['raw_text'] != following['reading']
            or not (same_column or next_column)
            or relation not in ('次條ヲ見ヨ', '次條ノ語ニ同ジ')
            or not sense['text'].endswith('。')):
        raise ValueError(f'Genkai following-entry reference no longer matches the printed headings: {row["index_id"]}')
    return dict(index_id=intended_key, word=following['reading'], part_of_speech=None, relation=relation)


def genkai_reviewed_legacy_source(pin, scan, fields, pages, *, allow_empty=False):
    reviewed_pages = fields['image_sha256']
    selected = [tuple(pair) for pair in pin['old_boxes']]
    if (pin['scan_review_sha256'] != digest(canonical(scan)) or (not selected and not allow_empty)
            or len(set(selected)) != len(selected) or not pin['note'].strip()):
        raise ValueError('Genkai corrected merge no longer matches its image review')
    clip = pin.get('old_box_slice')
    if clip is not None and (pin.get('definition_only') is not True or len(selected) != 1):
        raise ValueError('Genkai partial legacy citation must be within one definition box')
    prefix_end = pin.get('old_last_box_end')
    prefix_start = pin.get('old_first_box_start')
    if prefix_end is not None and (pin.get('definition_only') is not True
                                   or not selected or clip is not None):
        raise ValueError('Genkai clipped definition prefix requires a final OCR box')
    if prefix_start is not None and (pin.get('definition_only') is not True
                                     or len(selected) < 2 or clip is not None):
        raise ValueError('Genkai clipped opening OCR box requires a multi-box definition')
    spans = []
    for position, (page, box) in enumerate(selected, 1):
        source = pages[page]
        if page not in reviewed_pages or not 0 <= box < len(source['line_regions']):
            raise ValueError('Genkai corrected merge has an unreviewed OCR box')
        a, b, *rect = source['line_regions'][box]
        if clip is not None:
            start, end = clip
            if not 0 <= start < end <= b - a:
                raise ValueError('Genkai partial legacy citation is outside its OCR box')
            a, b = a + start, a + end
        if prefix_start is not None and position == 1:
            if type(prefix_start) is not int or not 0 < prefix_start < b - a:
                raise ValueError('Genkai definition prefix is outside its opening OCR box')
            a += prefix_start
        if prefix_end is not None and position == len(selected):
            if type(prefix_end) is not int or not 0 < prefix_end < b - a:
                raise ValueError('Genkai definition prefix is outside its final OCR box')
            b = a + prefix_end
        spans.append(quote_segment(source, a, b, rect))
    if digest(canonical(spans)) != pin['old_source_sha256']:
        raise ValueError('Genkai corrected merge source boxes changed')
    return spans


def genkai_corrected_legacy_source(pin, scan, fields, pages):
    if 'sense_transfers' not in pin:
        return dict(audit=pin, source_segments=genkai_reviewed_legacy_source(pin, scan, fields, pages))
    transfers = pin['sense_transfers']
    if (pin.get('definition_only') is not True or not transfers
            or {'old_boxes', 'old_source_sha256', 'old_box_slice', 'old_last_box_end',
                'old_first_box_start', 'corrected_definition_prefix', 'indexed_peer'} & pin.keys()
            or any(p.keys() - {'position', 'context_position', 'variant_position', 'restored_period_at',
                               'prefix_parts', 'suffix_parts', 'corrected_glyph_at', 'restored_glyph_at',
                               'old_boxes', 'old_source_sha256', 'old_box_slice',
                               'old_first_box_start', 'old_last_box_end'} for p in transfers)):
        raise ValueError('Genkai sense transfers require separate OCR citations for each old definition')
    reviewed = [genkai_reviewed_legacy_source(dict(pin, **proof), scan, fields, pages) for proof in transfers]
    return dict(audit=pin, source_segments=[span for group in reviewed for span in group], sense_sources=reviewed)


def genkai_original_scan(scan):
    return {k: v for k, v in scan.items() if k not in ('image_note_amendment', 'citation_frame_amendment')}


def genkai_partition_peer_pins(group):
    peer = group.get('archived_peer')
    peers = group.get('archived_peers', [])
    if not peers:
        return [peer] if peer else []
    if (peer or len(peers) < 2
            or len({p['indexed_peer']['index_id'] for p in peers}) != len(peers)
            or any(not p['indexed_peer'].get('partition_legacy_previous_id') for p in peers)):
        raise ValueError('Genkai archived peer group must identify distinct reviewed partitions')
    return peers


def genkai_partition_peer_citations(group, key, scan, fields, reviews, transcriptions, pages, scans,
                                    source_positions=None):
    citations = []
    for peer in genkai_partition_peer_pins(group):
        peer_scan, peer_fields = scan, fields
        if peer_key := peer.get('reviewed_by'):
            if peer_key != peer['indexed_peer']['index_id']:
                raise ValueError(f'Genkai archived peer uses an unrelated image review: {key}')
            peer_scan = genkai_original_scan(transcriptions[peer_key])
            peer_fields = genkai_scan_fields(peer_scan, reviews[peer_key], pages, scans,
                                             source_positions=source_positions)
        citations.append(genkai_reviewed_legacy_source(peer, peer_scan, peer_fields, pages))
    return citations


def genkai_partition_page_marks(mark, key, group, fields, reviews, transcriptions, pages, scans):
    spans = []
    for proof in mark.get('image_reviews', [mark]):
        witness = proof.get('reviewed_by', key)
        if witness not in group['members']:
            raise ValueError(f'Genkai archived page mark uses an unrelated image review: {key}')
        scan = genkai_original_scan(transcriptions[witness])
        witness_fields = fields if witness == key else genkai_scan_fields(scan, reviews[witness], pages, scans)
        spans.extend(genkai_reviewed_legacy_source(proof, scan, witness_fields, pages))
    if not spans or digest(canonical(spans)) != mark['old_source_sha256']:
        raise ValueError(f'Genkai archived page mark order or source changed: {key}')
    return spans


def genkai_indexed_tail_evidence(pin, child, scan, fields, catalog, pages, scans):
    parent_key = pin['previous_index_id']
    entry = catalog[parent_key]
    previous_scan = pin['retained']
    reviewed = genkai_scan_fields(previous_scan, dict(
        index_id=parent_key, page=entry['page'], reading=entry['reading'], heading=pin['index_heading'],
        receipt_sha256=pin['previous_sha256']), pages, scans)
    sha = digest(canonical(pin))
    previous = dict(key=parent_key, dictionary='genkai', page=entry['page'], reading=entry['reading'],
                    headword=pin['index_heading'], part_of_speech=entry['part_of_speech'], receipt=GENKAI_INDEXED_TAIL_SPLITS.name,
                    receipt_sha256=sha, receipt_ordinal=0, **reviewed)
    correction = dict(previous_id=pin['previous_id'], audit_sha256=sha, previous=previous,
                      previous_ocr=genkai_reviewed_legacy_source(pin['retained_ocr'], previous_scan, reviewed, pages,
                                                                 allow_empty=pin.get('reassign_all_ocr') is True),
                      source_segments=genkai_reviewed_legacy_source(pin['following'][child], scan, fields, pages))
    if incoming := pin.get('incoming_ocr'):
        correction['incoming_ocr'] = genkai_reviewed_legacy_source(incoming, previous_scan, reviewed, pages)
    if child == pin['following_order'][0] and (marks := pin.get('archived_page_marks')):
        correction['archived_page_marks'] = genkai_reviewed_legacy_source(marks, scan, fields, pages)
    return correction


def with_scan_additions(path, additions):
    existing = json.loads(path.read_bytes())
    if additions:
        if existing.keys() & additions.keys():
            raise ValueError(f'Already reviewed entries in {path.name}')
        existing.update(additions)
    return existing


def verify_genkai(dot, receipts, *, additions=None, only_additions=False):
    raw = (dot / 'genkai-9012-review-consolidated-20261224-0419.jsonl').read_bytes()
    manifest = json.loads((dot / 'genkai-9012-review-consolidated-20261224-0419-receipt.json').read_bytes())
    queue = (dot / '9012-unlinked-queue-20261221.json').read_bytes()
    if digest(raw) != manifest['output_sha256'] or digest(queue) != manifest['source_queue_sha256']:
        raise ValueError('Genkai source inventory digest mismatch')
    indexes = {row['index_id']: row for row in json.loads(queue)['entries']}
    rows = read_rows(raw)
    reviews = {r['index_id']: r for r in rows}
    if len(rows) != len(indexes) or reviews.keys() != indexes.keys():
        raise ValueError('Genkai review inventory has missing or duplicate IDs')
    if Counter(row['status'] for row in rows) != manifest['counts']:
        raise ValueError('Genkai review status totals do not match the receipt')
    profile = load_profile('genkai')
    catalog = {e['key']: e for e in load_catalog(profile)['entries']}
    predecessors = dict(zip(list(catalog)[1:], catalog.values()))
    successors = dict(zip(catalog, list(catalog.values())[1:]))
    targets = defaultdict(list)
    for entry in catalog.values():
        for word in {entry['reading'], *entry['headwords']}:
            targets[word].append(entry)
    if only_additions:
        rows = [row for row in rows if row['index_id'] in additions]
        if len(rows) != len(additions):
            raise ValueError('Genkai addition outside the review inventory')
    pages = {p['page']: p for p in source_pages(profile)}
    source_positions = {}
    scans = Path('data/processed/genkai-992954')
    image_reviews = json.loads(GENKAI_IMAGE_REVIEWS.read_bytes())
    legacy_reviews = json.loads(GENKAI_REGISTRATION_MERGES.read_bytes())
    glyph_reviews = json.loads(GENKAI_REVIEWED_GLYPHS.read_bytes())
    detached_reviews = json.loads(GENKAI_DETACHED_DEFINITIONS.read_bytes())
    relocated_reviews = json.loads(GENKAI_RELOCATED_DEFINITIONS.read_bytes())
    scan_transcriptions = with_scan_additions(GENKAI_SCAN_TRANSCRIPTIONS, additions)
    corrected_merges = json.loads(GENKAI_CORRECTED_MERGES.read_bytes())
    partitions = json.loads(GENKAI_LEGACY_PARTITIONS.read_bytes())
    indexed_tails = json.loads(GENKAI_INDEXED_TAIL_SPLITS.read_bytes())
    indexed_tail_by_key = {key: pin for pin in indexed_tails.values() for key in pin['following']}
    partition_by_key = {key: (old_id, child) for old_id, group in partitions.items()
                        for key, child in group['members'].items()}
    if (image_reviews.keys() | legacy_reviews.keys() | glyph_reviews.keys() | detached_reviews.keys()
            | relocated_reviews.keys() | scan_transcriptions.keys()) - indexes.keys():
        raise ValueError('Genkai image reviews contain IDs outside the inventory')
    if ((corrected_merges.keys() | partition_by_key.keys()) - scan_transcriptions.keys()
            or corrected_merges.keys() & partition_by_key.keys()
            or len(partition_by_key) != sum(len(group['members']) for group in partitions.values())):
        raise ValueError('Genkai corrected merges and partitions require separate scan transcriptions')
    if (indexed_tail_by_key.keys() - scan_transcriptions.keys()
            or indexed_tail_by_key.keys() & (corrected_merges.keys() | partition_by_key.keys())
            or len(indexed_tail_by_key) != sum(len(pin['following']) for pin in indexed_tails.values())
            or any(pin['previous_index_id'] in indexes or old_id != pin['previous_id'] for old_id, pin in indexed_tails.items())):
        raise ValueError('Genkai indexed splits require independently read adjacent entries')

    @cache
    def load_receipt(name):
        if Path(name).name != name:
            raise ValueError('Invalid Genkai review filename')
        contents = (receipts / name).read_bytes()
        return json.loads(contents), digest(contents)

    for row in rows:
        key = row['index_id']
        index = indexes[key]
        n = index['page']
        receipt, sha = load_receipt(row['receipt_file'])
        ordinal = row['receipt_record_ordinal']
        if not 0 <= ordinal < len(receipt['records']):
            raise ValueError(f'Genkai review ordinal outside receipt: {key}')
        record = receipt['records'][ordinal]
        if (row['receipt_sha256'] != sha or manifest['source_receipts'][row['receipt_file']] != sha
                or record.get('index_id', record.get('index', {}).get('index_id')) != key
                or any(row[f] != index[f] for f in ('page', 'heading', 'reading'))):
            raise ValueError(f'Genkai review identity mismatch: {key}')
        decision = dict(key=key, page=n, headword=index['heading'], reading=index['reading'],
                        review_status=row['status'], receipt=row['receipt_file'], receipt_sha256=sha,
                        receipt_ordinal=ordinal)
        scan_transcription = scan_transcriptions.get(key)
        if row['status'] == 'hold_refined' and not scan_transcription:
            yield dict(decision, result='editorial_hold')
            continue
        entry = catalog[key]
        relocated = relocated_reviews.get(key)
        if (relocated and entry['reading'] == index['reading'] and entry.get('index_page') == n
                and relocated['index_page'] == n and relocated['page'] == entry['page']):
            n = entry['page']
            decision['page'] = n
        elif entry['page'] != n or entry['reading'] != index['reading']:
            yield dict(decision, result='index_location_or_reading')
            continue
        if scan_transcription:
            note_amendment = scan_transcription.get('image_note_amendment')
            frame_amendment = scan_transcription.get('citation_frame_amendment')
            scan_transcription = genkai_original_scan(scan_transcription)
            fields = genkai_scan_fields(scan_transcription, row, pages, scans, source_positions=source_positions)
            if key in corrected_merges:
                pin = corrected_merges[key]
                fields['corrected_legacy_ocr'] = genkai_corrected_legacy_source(pin, scan_transcription, fields, pages)
            if key in partition_by_key:
                old_id, pin = partition_by_key[key]
                fields['legacy_ocr_partition'] = dict(
                    previous_id=old_id, source_segments=genkai_reviewed_legacy_source(
                        pin, scan_transcription, fields, pages))
                group = partitions[old_id]
                if key == group['parts'][0] and (mark := group.get('archived_page_marks')):
                    fields['legacy_ocr_partition']['archived_page_marks'] = genkai_partition_page_marks(
                        mark, key, group, fields, reviews, scan_transcriptions, pages, scans)
                if key == group['parts'][0]:
                    citations = genkai_partition_peer_citations(
                        group, key, scan_transcription, fields, reviews, scan_transcriptions, pages, scans,
                        source_positions=source_positions)
                    if len(citations) == 1:
                        fields['legacy_ocr_partition']['archived_peer_citations'], = citations
                    elif citations:
                        fields['legacy_ocr_partition']['archived_peer_citation_groups'] = citations
            if key in indexed_tail_by_key:
                fields['indexed_tail_split'] = genkai_indexed_tail_evidence(
                    indexed_tail_by_key[key], key, scan_transcription, fields, catalog, pages, scans)
            if intended_key := scan_transcription.get('next_index_id'):
                reference = genkai_next_reference(row, fields, successors.get(key), intended_key)
            elif 'reference_target_heading' in fields:
                reference = genkai_previous_reference(row, fields, predecessors.get(key),
                                                      scan_transcription['previous_index_id'])
            elif scan_transcription.get('reviewed_inflection_reference'):
                reference = genkai_inflected_reference(entry, fields, targets)
            else:
                reading = scan_transcription.get('reference_reading')
                if reading and not any(c['text'] == reading for c in fields.get('printed_context', [])):
                    raise ValueError(f'Genkai reference reading has no original image citation: {key}')
                hiragana = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in reading or '')
                reference = genkai_named_reference(key, fields['senses'], targets,
                                                  literal_review=scan_transcription.get('reviewed_reference', False),
                                                  quotative_review=scan_transcription.get('reviewed_quotative_reference', False),
                                                  printed_reading=hiragana or None)
            if reference is not None:
                fields['indexed_reference'] = reference
            elif row['status'].startswith('reference') and not scan_transcription.get('literal_definition', False):
                if not all(GENKAI_PRINTED_REFERENCE.search(s['text']) for s in fields['senses']):
                    yield dict(decision, result='reference_target_unresolved')
                    continue
                fields['printed_reference_unresolved'] = True
            if amendment := scan_transcription.get('quote_amendment'):
                fields['quote_amendment'] = amendment
            if note_amendment:
                fields.update(image_note=note_amendment['corrected_note'],
                              image_note_amendment=note_amendment)
            if frame_amendment:
                if note_amendment or 'quote_amendment' in fields or 'indexed_tail_split' in fields:
                    raise ValueError(f'Genkai citation frame amendment needs an independent scan proof: {key}')
                corrected = genkai_corrected_frame_fields(scan_transcription, frame_amendment, row, pages, scans)
                for name in ('scan_transcription_heading', 'senses', 'variants', 'printed_context'):
                    if name in corrected:
                        fields[name] = corrected[name]
                fields['citation_frame_amendment'] = frame_amendment
            yield dict(decision, result='ready', **fields)
            continue
        prior = record.get('prior_record') or {}
        regions = record.get('source_regions') or prior.get('source_regions') or []
        pins = dict(receipt)
        if regions and not record.get('source_regions'):
            base = record.get('prior_receipt')
            if base and (base in manifest['source_receipts'] or not pins.get('image_sha256')):
                previous, previous_sha = load_receipt(base)
                if (previous_sha != record.get('prior_receipt_sha256')
                        or previous_sha != manifest['source_receipts'].get(base, previous_sha)
                        or prior not in previous['records']):
                    yield dict(decision, result='prior_receipt_mismatch')
                    continue
                pins = {**previous, **pins}
        if not regions and prior.get('prior_record'):
            try:
                regions, pins, chain = follow_genkai_receipts(record, pins, manifest['source_receipts'], load_receipt, key)
            except (OSError, ValueError):
                yield dict(decision, result='prior_receipt_mismatch')
                continue
            if regions:
                decision['source_receipt_chain'] = chain
        spread = sorted({r.get('page', n) for r in regions})
        if not spread or spread not in ([n], [n, next_spread(n)]):
            yield dict(decision, result='source_regions_or_page_break')
            continue
        hashes = {n: pins.get('image_sha256')}
        if len(spread) == 2:
            if pins.get('continuation_page') != spread[1] or not pins.get('continuation_image_sha256'):
                yield dict(decision, result='unbound_continuation')
                continue
            hashes[spread[1]] = pins['continuation_image_sha256']
        if any(not (scans / f'{p}.jpg').is_file() or file_hash(scans / f'{p}.jpg') != hashes[p] for p in spread):
            yield dict(decision, result='image_digest_mismatch')
            continue
        if relocated:
            fields = genkai_relocated_definition(relocated, pages[n], regions, index, hashes[n], sha)
        elif key in detached_reviews:
            fields = genkai_detached_definition(pages[n], scans / f'{n}.jpg', dot / detached_reviews[key],
                                               prior, row['review_text'], index)
        else:
            parts = [review_region(pages[r.get('page', n)], r, preserve_duplicates=True)
                     for r in regions if 'ocr_quote' in r and 'xyxy' in r]
            if len(parts) != len(regions) or not all(parts):
                yield dict(decision, result='ocr_regions_mismatch')
                continue
            if [p['page'] for p in parts] != sorted(p['page'] for p in parts):
                yield dict(decision, result='source_regions_or_page_break')
                continue
            # Repeated references to the same provider span are a single printed region.
            parts = list({(p['page'], p['char_start'], p['char_end']): p for p in parts}.values())
            if key in image_reviews:
                fields = image_genkai_fields(image_reviews[key], row, pages, regions)
            elif key in glyph_reviews:
                fields = genkai_reviewed_glyph(glyph_reviews[key], row, index, parts, regions, pages, hashes)
            else:
                fields = dict(senses=genkai_senses(row['review_text'], parts, index))
                if not fields['senses']:
                    fields = genkai_senses_and_quotations(row['review_text'], parts, index) or fields
        if not fields or not fields['senses']:
            yield dict(decision, result='literal_body_or_sense_boundary')
            continue
        if row['status'].startswith('reference') and not all(
                re.fullmatch(r'.+(?:ニ同ジ|ノ條ヲ見ヨ)[。]', sense['text']) for sense in fields['senses']):
            reference = genkai_named_reference(key, fields['senses'], targets)
            if reference is None:
                if not all(GENKAI_PRINTED_REFERENCE.search(s['text']) for s in fields['senses']):
                    yield dict(decision, result='reference_target_unresolved')
                    continue
                fields['printed_reference_unresolved'] = True
            else:
                fields['indexed_reference'] = reference
        if key in legacy_reviews:
            pinned = legacy_reviews[key]
            cited_pages = {part['page'] for field in fields['senses'] + fields.get('printed_context', [])
                           + fields.get('variants', []) for part in field['source_segments']}
            if pinned['receipt_sha256'] != sha or pinned['page'] != n or cited_pages != {n}:
                raise ValueError(f'Genkai legacy merge source changed: {key}')
            decision['legacy_ocr_merge'] = pinned
        yield dict(decision, result='ready', image_sha256=hashes, **fields)


def marker_key(row):
    return row['page_id'] + '_marker_' + '_'.join(map(str, row['marker_bbox']))


def newest_setsuyo(receipts, held, *, selected=None):
    rows = defaultdict(list)
    for path in receipts.glob('setsuyo-ikutoku-*.json'):
        raw = path.read_bytes()
        receipt = json.loads(raw)
        sha = None
        for i, record in enumerate(receipt.get('records', []), 1):
            if not isinstance(record.get('source'), dict) or 'marker_bbox' not in record['source']:
                continue
            key = marker_key(record['source'])
            if key in held:
                if record['source'] != held[key] or record['source']['page'] != receipt['page']:
                    raise ValueError(f'Setsuyo marker or edition changed: {key}')
                if sha is None and (selected is None or key in selected):
                    sha = digest(raw)
                rows[key].append((receipt['reviewed_at'], path.name, i, sha, receipt, record))
    if rows.keys() != held.keys():
        raise ValueError(f'Setsuyo review missing {len(held.keys() - rows.keys())} markers')
    for key, versions in sorted(rows.items()):
        versions.sort(key=lambda x: x[:3])
        if len({v[0] for v in versions}) != len(versions):
            newest = versions[-1]
            if any(v[-1] != newest[-1] for v in versions[:-1] if v[0] == newest[0]):
                raise ValueError(f'Ambiguous newest Setsuyo review: {key}')
        if selected is None or key in selected:
            yield key, versions[-1], len(versions)


def setsuyo_reviewed_ocr_span(word, options, note):
    """Return the one OCR span explicitly reconciled by the image reviewer."""
    if not word or not setsuyo_original.KANJI.fullmatch(word) or len(options) != 1:
        return None
    head_note = re.split(r'[、。]', note, maxsplit=1)[0]
    if (word not in note or re.search(r'様|らし|見え|かも|暫定|候補|不明|未確定|留保|精査|保留', head_note)
            or re.search(r'(?:見出し|字形|原字|異体|境界).{0,12}(?:未確定|保留|不明|未判読)', note)):
        return None
    field, = options
    ocr = field['quote']
    if ocr != word and ocr.startswith(word) and re.search(r'注|小字|次の|次項|別項|別朱点|別記|分離|分割', note):
        return field, 'reviewed_headword_prefix'
    if (len(ocr) == len(word) and sum(a != b for a, b in zip(ocr, word)) == 1
            and re.search(r'(?:OCR|ＯＣＲ)(?:の)?\s*[「『]?' + re.escape(ocr)
                          + r'[」』]?[^。]{0,12}(?:を訂正|を修正|を原字に戻|の誤読)', note)):
        return field, 'reviewed_image_correction'
    return None


def setsuyo_marked_image_heading(word, note):
    if not word or not re.fullmatch(r'[㐀-䶿一-鿿][㐀-䶿一-鿿々]*', word):
        return False
    description = re.split(r'[、。]', note, maxsplit=1)[0]
    if re.search(r'様|らし|見え|かも|暫定|候補|不明|未確定|留保|精査|保留', description):
        return False
    if re.search(r'(?:原字|字形|異体|独立項|末字|見出し(?:の)?境界).{0,12}(?:未確定|保留|不明|未判読|再確認)', note):
        return False
    return bool(re.match(r'^(?:朱点|朱線)(?:の)?(?:直下|下)(?:の|に)?[「『]?'
                         + re.escape(word) + r'(?:[」』一二三四五六七八九十、。]|を確認|と確認|と読[むめ]|$)', note))


@cache
def setsuyo_search_variants():
    """Read the same pinned Han mappings used by PostgreSQL, without executing SQL."""
    pairs = re.findall(r"^INSERT INTO public\.synonyms VALUES \('([^'])','([^'])'\);$",
                       VARIANT_MIGRATION.read_text(), re.MULTILINE)
    mapping = dict(pairs)
    if not pairs or len(mapping) != len(pairs):
        raise ValueError('Invalid pinned search variants')
    return str.maketrans({source: mapping.get(target, target) for source, target in mapping.items()})


def setsuyo_stated_variant(draft, note):
    """Use a written original form when the reviewer labels it directly in the image."""
    forms = setsuyo_search_variants()
    marked = re.match(r'^(?:朱点|朱線)(?:の)?(?:直下|下)(?:の|に)?[「『]?'
                      r'(?P<word>[㐀-䶿一-鿿々]{' + str(len(draft)) + r'})'
                      r'(?:[」』一二三四五六七八九十、。]|を確認|と確認|と読[むめ]|$)', note)
    if marked and marked['word'] != draft and marked['word'].translate(forms) == draft.translate(forms):
        if setsuyo_marked_image_heading(marked['word'], note):
            return marked['word'], 'headword_below_marker'
    first, separator, following = note.partition('、')
    word = first.strip('「」『』')
    if (separator and word != draft and word.translate(forms) == draft.translate(forms)
            and re.fullmatch(r'[㐀-䶿一-鿿][㐀-䶿一-鿿々]*', word)
            and re.search(r'傍訓|傍注|(?:注|訓)(?:。|は|と)|(?:次|後|下)[^。]{0,12}(?:別朱点|別項|小字|注記)', following)):
        return word, 'headword_separated_from_annotation'
    return None


def setsuyo_image_statement(draft, note):
    """Find a literal image heading stated with its character count or marker position."""
    if (not draft or re.search(r'(?:原字|字形|異体|独立項|末字|見出し(?:の)?(?:境界|内外))'
                               r'[^。]{0,14}(?:未確定|保留|不明|未判読|再確認|要確認|確定は別)', note)
            or re.search(r'(?:OCR|ＯＣＲ)[^。]{0,20}(?:修正|訂正)候補', note)):
        return None
    counted = SETSUYO_COUNTED_HEADING.match(note)
    if counted:
        original = counted['word']
        first_clause = re.split(r'[、。]', note, maxsplit=1)[0]
        if (len(original) == '一二三四五六七八九十'.index(counted['count']) + 1
                and not re.search(r'様|らし|見え|かも|暫定|候補|不明|未確定|留保|精査|保留', first_clause)
                and (original == draft or original.translate(setsuyo_search_variants())
                     == draft.translate(setsuyo_search_variants()))):
            return original, 'counted_headword'
    if setsuyo_marked_image_heading(draft, note):
        return draft, 'headword_below_marker'
    if re.search(r'(?:区切り|切れ目|続きか)[^。]{0,10}(?:未確定|保留|不明|要確認|再確認)', note):
        return None
    if original := setsuyo_stated_variant(draft, note):
        return original
    # Some reviewers separate the glyphs of a single heading when describing it.
    if len(draft) > 1 and '・' in note:
        spread_word = r'・?'.join(map(re.escape, draft))
        separated = re.search(spread_word, note)
        if separated and '・' in separated[0]:
            compact = note[:separated.start()] + draft + note[separated.end():]
            if '・' not in compact[:separated.end()] and (statement := setsuyo_image_statement(draft, compact)):
                return statement[0], 'separately_noted_glyphs'
    first, separator, following = note.partition('、')
    if (separator and first.strip('「」『』') == draft
            and re.search(r'傍訓|傍注|(?:注|訓)(?:。|は|と)|(?:次|後|下)[^。]{0,12}(?:別朱点|別項|小字|注記)', following)):
        return draft, 'headword_separated_from_annotation'
    first_clause = re.split(r'[、。]', note, maxsplit=1)[0]
    if (len(draft) == 1 and re.match(r'^.{0,14}(?:偏|冠|構え|旁|脚)(?:に|と|を含む|の)?[^、。]{0,12}'
                                     + re.escape(draft) + r'(?:一字|、|。)', note)
            and not re.search(r'様|らし|見え|似る|似た|かも|候補|不明|未確定|保留', first_clause)):
        return draft, 'explicit_glyph_with_component_description'
    return None


def setsuyo_rejected_ocr_options(options, note):
    return all(re.search(r'(?:OCR|ＯＣＲ)(?:の)?\s*[「『]?' + re.escape(option['quote'])
                         + r'[」』]?[^。]{0,12}(?:訂正|修正|異なる|不一致|採らない|誤読)', note)
               for option in options)


def setsuyo_heading_bounds(marker, crop, page_markers, length):
    """The cited image starts at this red mark and stops before the next mark in its column."""
    x, y, w, h = marker
    left, _, right, bottom = crop
    center = x + w / 2
    following = [b for a, b, c, _ in page_markers if b >= y + h and abs(a + c / 2 - center) <= max(w, c)]
    if following:
        bottom = min(bottom, min(following))
    return [left, y, right, bottom] if bottom - y - h >= 55 * length else None


@lru_cache(maxsize=2)
def load_rgb_scan(path):
    from PIL import Image

    with Image.open(path) as opened:
        return opened.convert('RGB')


def visible_crop_bounds(xyxy, width, height):
    left, top, right, bottom = xyxy
    clipped = [max(0, left), max(0, top), min(width, right), min(height, bottom)]
    return clipped if clipped[0] < clipped[2] and clipped[1] < clipped[3] else None


def review_crop_matches(scan, crop_path, xyxy, *, max_difference=0):
    from PIL import Image, ImageChops

    image = load_rgb_scan(scan)
    left, top, right, bottom = xyxy
    if visible_crop_bounds(xyxy, image.width, image.height) is None:
        return False
    with Image.open(crop_path) as opened:
        if opened.size != (right - left, bottom - top):
            return False
        difference = ImageChops.difference(image.crop(xyxy), opened.convert('RGB'))
        return all(high <= max_difference for _low, high in difference.getextrema())


def setsuyo_bound_citation(page, field, word, basis, crop, heading_bounds=None):
    if basis == 'reviewed_red_mark_image':
        return dict(quote_segment(page, 0, 0, heading_bounds), char_end=len(word), raw_text=word,
                    evidence_kind='image_transcription_unreviewed', ocr_ranges=[])
    start, end = field['start'], field['end']
    if setsuyo_original.citation(page, 'candidate', start, field['quote']) != field:
        raise ValueError('Setsuyo OCR interval does not match its retained citation')
    x, y, w, h = field['bbox']
    if basis == 'reviewed_headword_prefix':
        end = start + len(word)
    citation = quote_segment(page, start, end, [x, y, x + w, y + h])
    if basis == 'reviewed_image_correction':
        left, top, right, bottom = heading_bounds or crop['xyxy']
        box, = [i for i, (a, b, *_rect) in enumerate(page['line_regions']) if a <= start < end <= b]
        citation.update(raw_text=word, char_start=0, char_end=len(word),
                        image_region=[left, top, right - left, bottom - top],
                        evidence_kind='image_transcription_unreviewed',
                        ocr_ranges=[dict(box=box, char_start=start, char_end=end, raw_text=field['quote'])])
    return citation


def setsuyo_verified_crop(dot, scansrc, record, marker, *, basis=None, word=None, page_markers=None):
    if scansrc is None:
        return None
    x, y, w, h = marker
    image_size = load_rgb_scan(scansrc).size if basis is not None else None
    for crop in record.get('crops') or []:
        path = dot / Path(crop['file']).name
        bounds = visible_crop_bounds(crop['xyxy'], *image_size) if image_size else crop['xyxy']
        if bounds is None:
            continue
        left, top, right, bottom = bounds
        if basis == 'reviewed_red_mark_image':
            bounds = setsuyo_heading_bounds(marker, bounds, page_markers, len(word))
        if (left <= x and top <= y and right >= x + w and bottom >= y + h
                and bounds and path.is_file() and file_hash(path) == crop['sha256']
                and (basis is None or review_crop_matches(scansrc, path, crop['xyxy']))):
            return crop, bounds
    return None


def setsuyo_non_headword_note(note, draft):
    if SETSUYO_NON_HEADWORD.search(note):
        return True
    text = note.replace('候補ID', '識別子')
    return not draft and not SETSUYO_UNCERTAIN_ANNOTATION.search(text) and bool(SETSUYO_ANNOTATION_MARK.search(text))


def setsuyo_independent_frame(review, scan, key, decision, image_sha, marker):
    """Reproduce an independently read crop directly from the full source scan."""
    if (scan is None or review['receipt_sha256'] != decision['receipt_sha256']
            or review['image_sha256'] != image_sha or review['headword'] != decision['headword']
            or review['page'] != decision['page']):
        raise ValueError(f'Setsuyo independent frame source changed: {key}')
    image = load_rgb_scan(scan)
    rect = review['xyxy']
    x, y, w, h = marker
    left, top, right, bottom = rect
    if (visible_crop_bounds(rect, *image.size) != rect or not (left <= x < x + w <= right and top <= y < y + h <= bottom)
            or digest(image.crop(rect).tobytes()) != review['rgb_sha256']):
        raise ValueError(f'Setsuyo independent frame lost its source or marker: {key}')
    return dict(xyxy=rect, rgb_sha256=review['rgb_sha256']), rect


def setsuyo_image_reading(page, reading, bounds, key):
    left, top, right, bottom = bounds
    a, b, c, d = reading['xyxy']
    text = reading['quote']
    if (not re.fullmatch(r'[ぁ-ゖゝゞァ-ヺヽヾー]+', text)
            or not (left <= a < c <= right and top <= b < d <= bottom)):
        raise ValueError(f'Setsuyo reading is outside its verified source frame: {key}')
    return setsuyo_bound_citation(page, None, text, 'reviewed_red_mark_image', None, reading['xyxy'])


def setsuyo_add_reading(row, pin, scan, page):
    key, n = row['key'], row['page']
    if ('reading' in row or row['result'] != 'ready'
            or pin['registration_sha256'] != digest(canonical(dict(row, dictionary='setsuyo')))
            or pin['marker_bbox'] != row['marker_bbox'] or not pin['note'].strip()):
        raise ValueError(f'Setsuyo reading supplement has a different heading registration: {key}')
    _, bounds = setsuyo_independent_frame(pin, scan, key, row, row['image_sha256'][n], row['marker_bbox'])
    reading = setsuyo_image_reading(page, pin['reading'], bounds, key)
    return dict(row, reading_supplement=dict(audit=pin, citation=reading))


def setsuyo_note_parts(pin):
    if 'note_parts' in pin:
        return pin['note_parts']
    return [dict(text=pin['text'], xyxy=pin['note_xyxy'])]


def setsuyo_note_segments(proof):
    if 'citations' in proof:
        return proof['citations']
    return [proof['citation']]


def setsuyo_add_note(row, pin, scan, page):
    """Bind the literal note to the independently read headword and scan."""
    key, n = row['key'], row['page']
    if (row['result'] != 'ready' or pin['kind'] not in ('annotations', 'definition')
            or pin['registration_sha256'] != digest(canonical(dict(row, dictionary='setsuyo')))
            or pin['marker_bbox'] != row['marker_bbox'] or not pin['note'].strip()):
        raise ValueError(f'Setsuyo note supplement has a different heading registration: {key}')
    _, bounds = setsuyo_independent_frame(pin, scan, key, row, row['image_sha256'][n], row['marker_bbox'])
    parts = setsuyo_note_parts(pin)
    l, t, r, d = bounds
    if not parts or ''.join(part['text'] for part in parts) != pin['text']:
        raise ValueError(f'Setsuyo note does not match its source parts: {key}')
    segments = []
    for part in parts:
        text = part['text']
        a, b, c, e = rect = part['xyxy']
        if not text.strip() or re.search(r'[□�〓?？…]', text) or not (l <= a < c <= r and t <= b < e <= d):
            raise ValueError(f'Setsuyo note is outside its verified source frame: {key}')
        segments.append(setsuyo_bound_citation(page, None, text, 'reviewed_red_mark_image', None, rect))
    if len({tuple(part['xyxy']) for part in parts}) != len(parts):
        raise ValueError(f'Setsuyo note is outside its verified source frame: {key}')
    proof = dict(audit=pin, citations=segments) if 'note_parts' in pin else dict(audit=pin, citation=segments[0])
    return dict(row, note_supplement=proof)


def setsuyo_abbreviation(page, pin, bounds, heading, key):
    """Keep the ditto marks and cite the printed text supplying the omitted characters."""
    proof = pin['abbreviation']
    printed = proof['printed']
    exemplar = proof['exemplar']
    quote, rect = exemplar['quote'], exemplar['xyxy']
    suffix, prefix = proof.get('suffix'), proof.get('prefix')
    if suffix is not None and prefix is None:
        expanded = (re.fullmatch(r'[㐀-䶿一-鿿々]+―', printed)
                    and re.fullmatch(r'[㐀-䶿一-鿿]', suffix)
                    and quote.endswith(suffix)
                    and printed[:-1] + suffix == pin['headword'])
    elif prefix is not None and suffix is None:
        marks = re.fullmatch(r'(―+)([㐀-䶿一-鿿々]+)', printed)
        expanded = (marks and quote == prefix
                    and prefix + marks[2] == pin['headword'])
    else:
        expanded = False
    left, top, right, bottom = bounds
    a, b, c, d = rect
    hl, ht, hr, hb = heading
    if (not expanded or quote == pin['headword'] or not re.fullmatch(r'[㐀-䶿一-鿿]+', quote)
            or not (left <= a < c <= right and top <= b < d <= bottom)
            or (max(a, hl) < min(c, hr) and max(b, ht) < min(d, hb))):
        raise ValueError(f'Setsuyo abbreviation lost the original mark or its exemplar: {key}')
    evidence = setsuyo_bound_citation(page, None, quote, 'reviewed_red_mark_image', None, rect)
    return printed, evidence


def setsuyo_adjudicated_marker(pin, scan, decision, page, image_sha, marker):
    """Reproduce a decision and its exact evidence frame from the original scan."""
    key, n = decision['key'], decision['page']
    if (pin['prior_headword_draft'] != decision['headword'] or pin['prior_status'] != decision['review_status']
            or pin['marker_bbox'] != marker or not pin['note'].strip()
            or pin['outcome'] not in ('headword', 'non_headword')):
        raise ValueError(f'Setsuyo adjudication no longer matches its previous decision: {key}')
    word = pin['headword']
    adjudicated = dict(decision, headword=word)
    crop, bounds = setsuyo_independent_frame(pin, scan, key, adjudicated, image_sha, marker)
    data = dict(adjudicated, marker_bbox=marker, crop=crop, image_note=pin['note'], adjudication=pin,
                image_sha256={n: image_sha})
    if pin['outcome'] == 'non_headword':
        if word or any(field in pin for field in ('reading', 'abbreviation', 'printed_iteration')):
            raise ValueError(f'Setsuyo excluded marker was given a searchable form: {key}')
        return dict(data, result='excluded_non_headword')
    if not word or not re.fullmatch(r'[㐀-䶿一-鿿々]+', word):
        raise ValueError(f'Setsuyo adjudication needs a literal headword: {key}')
    heading = pin.get('headword_xyxy', bounds)
    a, b, c, d = heading
    left, top, right, bottom = bounds
    x, y, w, h = marker
    if not (left <= a <= x < x + w <= c <= right and top <= b <= y < y + h < d <= bottom):
        raise ValueError(f'Setsuyo headword is outside its verified source frame: {key}')
    basis = 'reviewed_red_mark_image'
    printed = word
    if 'abbreviation' in pin:
        printed, exemplar = setsuyo_abbreviation(page, pin, bounds, heading, key)
        data['abbreviation_exemplar'] = exemplar
    if 'printed_iteration' in pin:
        printed = pin['printed_iteration']
        if ('abbreviation' in pin or not re.fullmatch(r'[㐀-䶿一-鿿]+〻', printed)
                or printed[:-1] + '々' != word):
            raise ValueError(f'Setsuyo iteration mark does not match the headword: {key}')
        data['expanded_iteration'] = printed[:-1] + printed[-2]
    citation = setsuyo_bound_citation(page, None, printed, basis, crop, heading)
    if 'reading' in pin:
        reading = pin['reading']
        data['reading'] = reading['quote']
        data['reading_citation'] = setsuyo_image_reading(page, reading, bounds, key)
    draft = pin['prior_headword_draft']
    forms = setsuyo_search_variants()
    if draft and draft != word and draft.translate(forms) == word.translate(forms):
        data['draft_headword'] = draft
    return dict(data, result='ready', registration_basis=basis, headword_citation=citation)


def setsuyo_remaining_registration_holds(resolved_holds=None):
    registered = json.loads(SETSUYO_REGISTRATION_HOLDS.read_bytes())
    for key, expected in (resolved_holds or {}).items():
        if registered.get(key) != expected:
            raise ValueError(f'Setsuyo registration hold changed before re-review: {key}')
        del registered[key]
    return registered


def verify_setsuyo(dot, receipts, *, additions=None, only_additions=False, resolved_holds=None):
    raw = (setsuyo_original.ROOT / 'held.jsonl').read_bytes()
    held_sha = digest(raw)
    report = json.loads((setsuyo_original.ROOT / 'report.json').read_bytes())
    held = {marker_key(r): r for r in read_rows(raw)}
    if resolved_holds and resolved_holds.keys() - (additions or {}).keys():
        raise ValueError('Resolving a Setsuyo registration hold requires a new adjudication')
    registration_holds = setsuyo_remaining_registration_holds(resolved_holds)
    frame_reviews = json.loads(SETSUYO_FRAME_REVIEWS.read_bytes())
    adjudications = with_scan_additions(SETSUYO_ADJUDICATIONS, additions)
    readings = json.loads(SETSUYO_READING_SUPPLEMENTS.read_bytes())
    notes = json.loads(SETSUYO_NOTE_SUPPLEMENTS.read_bytes())
    unread = set(readings)
    unused_notes = set(notes)
    if only_additions:
        unread.intersection_update(additions)
        unused_notes.intersection_update(additions)
    if held_sha != report['sha256']['held'] or len(held) != report['counts']['held_markers']:
        raise ValueError('Setsuyo held-marker inventory changed')
    if (registration_holds.keys() | frame_reviews.keys() | adjudications.keys() | readings.keys() | notes.keys()) - held.keys():
        raise ValueError('Setsuyo registration hold lies outside the marker inventory')
    incorporated = (setsuyo_original.ROOT / 'entries.jsonl').read_bytes()
    if digest(incorporated) != report['sha256']['entries']:
        raise ValueError('Setsuyo incorporated-marker inventory changed')
    page_markers = defaultdict(list)
    for row in [*held.values(), *read_rows(incorporated)]:
        page_markers[row['page']].append(row['marker_bbox'])
    if any(len({tuple(b) for b in markers}) != len(markers) for markers in page_markers.values()):
        raise ValueError('Setsuyo mark shared by two records')
    pages = {p['page']: (p, canvas) for p, canvas in setsuyo_original.source_pages()}
    pinned_pages = (setsuyo_original.ROOT / 'pages.jsonl').read_bytes()
    pinned_pages_sha = digest(pinned_pages)
    page_rows = read_rows(pinned_pages)
    if (pinned_pages_sha != report['sha256']['pages'] or len(page_rows) != len(pages)
            or {r['page'] for r in page_rows} != pages.keys()
            or any(any(r.get(key) != value for key, value in pages[r['page']][0].items()) for r in page_rows)):
        raise ValueError('Setsuyo retained OCR pages changed')

    @cache
    def scan_path(n, sha):
        page, canvas = pages[n]
        try:
            return setsuyo_original.image_path(page, canvas, sha)
        except (OSError, ValueError):
            return None

    def supplemented(row, scan, page):
        key = row['key']
        if key in readings:
            row = setsuyo_add_reading(row, readings[key], scan, page)
            unread.remove(key)
        if key in notes:
            row = setsuyo_add_note(row, notes[key], scan, page)
            unused_notes.remove(key)
        return row

    selected = additions if only_additions else None
    for key, (_, name, ordinal, sha, receipt, record), versions in newest_setsuyo(receipts, held, selected=selected):
        n = receipt['page']
        page, _ = pages[n]
        status = record['status']
        decision = dict(key=key, page=n, headword=record.get('headword_draft'), review_status=status,
                        receipt=name, receipt_sha256=sha, receipt_ordinal=ordinal, versions=versions)
        if key in adjudications:
            if (key in registration_holds or str(receipt['source_id']) != '3439535'
                    or receipt['source_url'] not in (page['source_url'], page['iiif_canvas_id'])
                    or receipt.get('held_sha256') != held_sha
                    or receipt.get('ocr_sha256') not in (page['input_sha256'], pinned_pages_sha)):
                raise ValueError(f'Setsuyo adjudication has a different source inventory: {key}')
            image_sha = receipt['image_sha256']
            scan = scan_path(n, image_sha)
            row = setsuyo_adjudicated_marker(adjudications[key], scan, decision, page, image_sha, held[key]['marker_bbox'])
            yield supplemented(row, scan, page)
            continue
        if key in registration_holds:
            hold = registration_holds[key]
            if hold['receipt_sha256'] != sha or hold['headword'] != decision['headword']:
                raise ValueError(f'Setsuyo registration hold has a newer source review: {key}')
            yield dict(decision, result='registration_hold', withdrawal=hold)
            continue
        note = record.get('visual_note') or ''
        held_by_reviewer = status in ('hold', 'hold_refined', '保留')
        non_headword = held_by_reviewer and setsuyo_non_headword_note(note, record.get('headword_draft'))
        if held_by_reviewer and not non_headword:
            yield dict(decision, result='editorial_hold')
            continue
        if not held_by_reviewer and status not in ('draft', '校訂案'):
            raise ValueError(f'Unknown Setsuyo review status: {status}')
        if (str(receipt['source_id']) != '3439535'
                or receipt['source_url'] not in (page['source_url'], page['iiif_canvas_id'])
                or receipt.get('held_sha256') != held_sha
                or receipt.get('ocr_sha256') not in (page['input_sha256'], pinned_pages_sha)):
            yield dict(decision, result='editorial_hold' if non_headword else 'page_or_inventory_mismatch')
            continue
        marker = held[key]['marker_bbox']
        if non_headword:
            scan_sha = receipt.get('image_sha256')
            proof = setsuyo_verified_crop(dot, scan_path(n, scan_sha), record, marker, basis='reviewed_non_headword')
            if proof:
                crop, _bounds = proof
                yield dict(decision, result='excluded_non_headword', marker_bbox=marker, crop=crop,
                           image_note=note, image_sha256={n: scan_sha})
            else:
                yield dict(decision, result='editorial_hold')
            continue
        word = record.get('headword_draft')
        options = held[key]['candidates']
        matching = [c for c in options if c['quote'] == word]
        basis = None
        statement = None
        if (len(matching) == 1 and word and not re.search(r'[□〓?？]', word)
                and not re.search(r'(?:見出し|字形|原字|異体|境界).{0,12}(?:未確定|保留|不明|未判読)', note)):
            field, = matching
        else:
            selection = setsuyo_reviewed_ocr_span(word, options, note)
            if selection is not None:
                field, basis = selection
            elif setsuyo_marked_image_heading(word, note) and setsuyo_rejected_ocr_options(options, note):
                field, basis = None, 'reviewed_red_mark_image'
            else:
                statement = setsuyo_image_statement(word, note)
                if statement is None:
                    yield dict(decision, result='literal_headword_or_boundary')
                    continue
                field, basis = None, 'reviewed_red_mark_image'
                word, basis_statement = statement
                if decision['headword'] != word:
                    decision.update(draft_headword=decision['headword'], headword=word)
                decision['reviewed_heading_statement'] = basis_statement
        scan_sha = receipt.get('image_sha256')
        scan = scan_path(n, scan_sha) if scan_sha else None
        proof = setsuyo_verified_crop(dot, scan, record, marker, basis=basis, word=word, page_markers=page_markers[n])
        if proof is None and key in frame_reviews:
            frame = frame_reviews[key]
            proof = setsuyo_independent_frame(frame, scan, key, decision, scan_sha, marker)
            decision['frame_review'] = frame
        if proof is None:
            yield dict(decision, result='image_or_crop_unbound')
            continue
        crop, bounds = proof
        citation = setsuyo_bound_citation(page, field, word, basis, crop, bounds)
        if basis:
            decision.update(registration_basis=basis, image_note=note)
        if basis == 'reviewed_red_mark_image' and options:
            decision['retained_ocr_candidates' if statement else 'rejected_ocr_alternatives'] = options
        row = dict(decision, result='ready', image_sha256={n: scan_sha}, headword_citation=citation,
                   marker_bbox=marker, crop=crop)
        yield supplemented(row, scan, page)
    if unread:
        raise ValueError(f'Setsuyo reading supplements lost {len(unread)} heading registrations')
    if unused_notes:
        raise ValueError(f'Setsuyo note supplements lost {len(unused_notes)} heading registrations')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dot', type=Path, required=True, help='Directory of Dot image crops and Genkai inventory')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--scan-review', type=Path, help='Include validated visual decisions without changing the ledgers')
    args = parser.parse_args()
    extra = {}
    if args.scan_review:
        from scripts.scan_review import compile_review
        extra = compile_review(json.loads(args.scan_review.read_bytes()))
        if not extra.keys() & {GENKAI_SCAN_TRANSCRIPTIONS.name, SETSUYO_ADJUDICATIONS.name}:
            raise ValueError('This review contains only holds or notes')
    prepared = {
        'genkai': list(verify_genkai(args.dot, Path('.runtime/genkai-resume-20261219'),
                                     additions=extra.get(GENKAI_SCAN_TRANSCRIPTIONS.name))),
        'setsuyo': list(verify_setsuyo(args.dot, Path('.runtime/dictionary-editorial-20261220'),
                                       additions=extra.get(SETSUYO_ADJUDICATIONS.name))),
    }
    with args.output.open('x', encoding='utf-8') as out:
        for dictionary, rows in prepared.items():
            for row in rows:
                out.write(json.dumps(dict(row, dictionary=dictionary), ensure_ascii=False, sort_keys=True) + '\n')
    for dictionary, rows in prepared.items():
        print(dictionary, len(rows), dict(Counter(row['result'] for row in rows)), flush=True)


if __name__ == '__main__':
    main()
