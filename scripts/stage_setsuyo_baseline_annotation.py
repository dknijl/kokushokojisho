"""Attach a source-bound note to an existing Setsuyo entry in the isolation database."""

import argparse
import json
from pathlib import Path

from psycopg.types.json import Jsonb

from kokusho_etl.langextract.publication import public_citations
from kokusho_etl.storage import canonical, digest
from scripts.prepare_editorial_registration import (
    load_rgb_scan, read_rows, setsuyo_bound_citation, setsuyo_original, visible_crop_bounds,
)
from scripts.stage_editorial_registration import DATABASE, apply, connect, source, stable_id


def contains_marker(rect, marker):
    left, top, right, bottom = rect
    x, y, width, height = marker
    return left <= x < x + width <= right and top <= y < y + height <= bottom


def check_unmarked_columns(parts, markers):
    for part in parts:
        left, top, right, bottom = part['xyxy']
        if any(left <= x + width // 2 < right and top <= y + height // 2 < bottom
               for x, y, width, height in markers):
            raise ValueError('Setsuyo unmarked annotation contains a registered or held marker')


def note_groups(pin, parts):
    lengths = pin.get('group_lengths', [len(parts)])
    if (not lengths or any(type(n) is not int or n <= 0 for n in lengths)
            or sum(lengths) != len(parts)):
        raise ValueError('Setsuyo note groups do not cover all source segments')
    groups = []
    start = 0
    for length in lengths:
        groups.append(parts[start:start + length])
        start += length
    return groups


def source_segments(review, plan_raw, verify_images):
    pin = review['existing_parent_annotation']
    page_number = review['page']
    source_index = (setsuyo_original.ROOT / 'entries.jsonl').read_bytes()
    original_entries = read_rows(source_index)
    matches = [r for r in original_entries if r['id'] == pin['extraction_id']]
    if (review['source_id'] != '3439535' or digest(source_index) != review['source_inventory_sha256']
            or len(matches) != 1 or matches[0]['page'] != page_number
            or matches[0]['headword'] != pin['headword'] or matches[0]['marker_bbox'] != pin['marker']
            or pin['prior_headword_citation']['page'] != page_number
            or pin['heading'].get('page', page_number) != page_number
            or pin['heading']['text'] != pin['headword']
            or not contains_marker(pin['heading']['xyxy'], pin['marker'])):
        raise ValueError('Setsuyo note no longer matches the original registered heading')
    parts = pin['note_parts']
    part_pages = [p.get('page', page_number) for p in parts]
    page_pins = {page_number: review['image_sha256']}
    following = review.get('following_page')
    if following is not None:
        if following != page_number + 1 or following not in part_pages:
            raise ValueError('Setsuyo note continuation must use the next source page')
        page_pins[following] = review['following_image_sha256']
    if any(n not in page_pins for n in part_pages) or part_pages != sorted(part_pages):
        raise ValueError('Setsuyo note parts are outside the reviewed page order')
    pages = {p['page']: (p, c) for p, c in setsuyo_original.source_pages() if p['page'] in page_pins}
    images = {}
    for n, sha in page_pins.items():
        page, canvas = pages[n]
        path = setsuyo_original.image_path(page, canvas, sha)
        if verify_images:
            images[n] = load_rgb_scan(path)
    for part in [pin['heading'], *parts]:
        image = images.get(part.get('page', page_number))
        rect = part['xyxy']
        if not part['text'].strip():
            raise ValueError('Setsuyo note has an empty source quotation')
        if image and (visible_crop_bounds(rect, *image.size) != rect
                      or digest(image.crop(rect).tobytes()) != part['rgb_sha256']):
            raise ValueError('Setsuyo note image crop changed')
    marks = pin['excluded_child_markers']
    if (len({(n, tuple(p['xyxy'])) for n, p in zip(part_pages, parts)}) != len(parts)
            or '\n'.join(''.join(p['text'] for p in group) for group in note_groups(pin, parts)) != pin['text']):
        raise ValueError('Setsuyo note has incomplete or duplicated source columns')
    if marks:
        if (len({m['key'] for m in marks}) != len(marks)
                or set(range(len(parts))) != {m['column'] for m in marks}):
            raise ValueError('Setsuyo note has incomplete or duplicated source markers')
        by_key = {r['key']: r for r in read_rows(plan_raw)}
        for mark in marks:
            row = by_key[mark['key']]
            if (row['dictionary'] != 'setsuyo' or row['page'] != part_pages[mark['column']]
                    or row['result'] != 'excluded_non_headword'
                    or row['receipt_sha256'] != mark['receipt_sha256']
                    or row['adjudication']['marker_bbox'] != mark['marker']
                    or not contains_marker(parts[mark['column']]['xyxy'], mark['marker'])):
                raise ValueError('Setsuyo note contains a marker classified as an independent entry')
    else:
        held = (setsuyo_original.ROOT / 'held.jsonl').read_bytes()
        if review.get('unmarked_inventory_sha256') != digest(held):
            raise ValueError('Setsuyo unmarked annotation has no matching marker inventory')
        inventory = [*original_entries, *read_rows(held)]
        for n in page_pins:
            markers = [r['marker_bbox'] for r in inventory if r['page'] == n]
            check_unmarked_columns([p for m, p in zip(part_pages, parts) if m == n], markers)
    return [setsuyo_bound_citation(pages[n][0], None, p['text'], 'reviewed_red_mark_image', None, p['xyxy'])
            for n, p in zip(part_pages, parts)]


def add_annotation(detail, pin, segments, identity):
    evidence = detail['machine_extraction']
    x, y, width, height = pin['marker']
    page = pin['prior_headword_citation']['page']
    coordinate_id = f"3439535_{page}_{x + width // 2}_{y + height // 2}"
    same_marker = evidence.get('red_mark') == pin['marker'] or (
        'red_mark' not in evidence and pin['extraction_id'] == coordinate_id)
    if (detail['id'] != pin['id'] or detail['extraction_id'] != pin['extraction_id']
            or detail['headword'] != pin['headword'] or evidence['engine'] != 'NDL-coordinate'
            or not same_marker or evidence['citations'][0] != pin['prior_headword_citation']
            or digest(canonical(detail)) != pin['prior_detail_sha256']):
        raise ValueError('Existing Setsuyo detail differs from the note proof')
    citations = public_citations(segments, source('setsuyo'))
    field = dict(name='annotations', values=[dict(text=text, citations=group) for text, group in
                 zip(pin['text'].split('\n'), note_groups(pin, citations), strict=True)])
    numbered = [dict(c, id=str(i)) for i, c in enumerate(citations, start=len(evidence['citations']) + 1)]
    evidence = dict(evidence, fields=[*evidence['fields'], field],
                    citations=[*evidence['citations'], *numbered],
                    baseline_annotation_receipt=dict(proof_sha256=identity, heading_region=pin['heading']['xyxy'],
                        receipt_markers=[m['key'] for m in pin['excluded_child_markers']]))
    return dict(detail, machine_extraction=evidence)


def read_entry(conn, identifier):
    return conn.execute('''SELECT d.detail,to_jsonb(e) AS document,
        (SELECT jsonb_agg(to_jsonb(f) ORDER BY f.surface,f.form_type,f.conjugation)
         FROM published.lookup_forms f WHERE f.lexeme_id=d.lexeme_id) AS forms
        FROM published.entry_details d JOIN published.entry_documents e USING(lexeme_id)
        WHERE d.lexeme_id=%s''', (identifier,)).fetchone()


def run(raw, plan_raw, expected, apply_note, verify_images):
    identity = digest(raw)
    if identity != expected:
        raise ValueError('Setsuyo note proof digest mismatch')
    review = json.loads(raw)
    verification = review.pop('image_verification', None)
    segments = source_segments(review, plan_raw, verify_images)
    checked = dict(review_sha256=digest(canonical(review)), plan_sha256=digest(plan_raw), source_segments=segments)
    if verify_images:
        if apply_note:
            raise ValueError('Verify the source images before staging the note')
        return dict(review, image_verification=checked)
    if checked != verification:
        raise ValueError('Setsuyo note is missing an exact image verification for this plan')
    pin = review['existing_parent_annotation']
    identifier = int(pin['id'])
    record = dict(fields={'annotations': [dict(text=text, source_segments=group) for text, group in
                  zip(pin['text'].split('\n'), note_groups(pin, segments), strict=True)]})
    release_key = 'setsuyo-baseline-qa:' + identity
    with connect() as conn:
        if conn.info.dbname != DATABASE or conn.info.host != '127.0.0.1':
            raise ValueError('This command requires the dedicated isolation database')
        if apply_note:
            conn.execute('SELECT pg_advisory_xact_lock(724019)')
        previous = conn.execute('SELECT detail FROM published.provisional_releases WHERE source_id=%s',
                                (release_key,)).fetchone()
        current = read_entry(conn, identifier)
        if not current:
            raise ValueError('Existing Setsuyo entry is missing')
        before = previous['detail']['before'] if previous else current
        if (digest(canonical(before['document'])) != pin['prior_document_sha256']
                or digest(canonical(before['forms'])) != pin['prior_lookup_sha256']):
            raise ValueError('Existing Setsuyo search record differs from the note proof')
        detail = add_annotation(before['detail'], pin, segments, identity)
        if conn.execute('SELECT 1 FROM published.entry_details WHERE lexeme_id=ANY(%s) LIMIT 1',
                        ([int(stable_id(m['key'])) for m in pin['excluded_child_markers']],)).fetchone():
            raise ValueError('Setsuyo note would duplicate an independent entry')
        if previous:
            if current != previous['detail']['after'] or current['detail'] != detail:
                raise ValueError('Existing Setsuyo note changed after registration')
            return dict(previous['detail'], status='verified')
        result = dict(status='preview', proof_sha256=identity, entry_id=pin['id'], before=before, expected=detail,
                      candidate_count_delta=0)
        if apply_note:
            apply(conn, [dict(detail=detail, record=record, added_senses=False, added_note=True)], identity, [])
            after = read_entry(conn, identifier)
            original_search = before['document']['search_text']
            updated_search = after['document']['search_text']
            if (after['detail'] != detail or after['forms'] != before['forms']
                    or dict(after['document'], search_text=original_search) != before['document']
                    or not updated_search.startswith(original_search + '\n') or pin['text'] not in updated_search):
                raise ValueError('Setsuyo note update lost existing lookup fields or missed its original annotation')
            result.update(status='applied', after=after)
            conn.execute('INSERT INTO published.provisional_releases VALUES(%s,%s,%s)',
                         (release_key, identity, Jsonb(result)))
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('proof', type=Path)
    parser.add_argument('plan', type=Path)
    parser.add_argument('--sha256', required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--apply', action='store_true')
    modes.add_argument('--verify-images', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(args.proof.read_bytes(), args.plan.read_bytes(), args.sha256, args.apply, args.verify_images),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
