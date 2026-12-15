"""Freeze the public OCR evidence before reconciling a reviewed Genkai spread."""
import argparse
import json
from pathlib import Path

from psycopg.types.json import Jsonb

from kokusho_etl.genkai_scans import previous_spread
from kokusho_etl.database import connect
from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.genkai_continuation import READINGS
from kokusho_etl.langextract.genkai_extension import verify_extension
from kokusho_etl.langextract.genkai_numbers import SENSE_NUMBERS
from kokusho_etl.langextract.image_page import prepare_section
from kokusho_etl.storage import canonical, digest


def matches_numbered_carry(row, page, ledger):
    """Account for a split introductory note and each printed sense marker."""
    opening, tail = ledger['joined']['parts']
    fields = ledger['extraction']['fields']['definition']
    if len(fields) != len(row['senses']) or len(fields) > len(SENSE_NUMBERS):
        return False
    cursor = 0
    for note in ledger['extraction']['fields'].get('annotations', []):
        spans = note['source_segments']
        if not any(s['page'] == page for s in spans):
            continue
        if cursor or len(spans) != 2 or len(fields) < 2:
            return False
        left, right = spans
        if (left['char_end'] != len(opening['text']) or right['char_start'] != 0
                or right['page'] != page or note['text'] != left['raw_text'] + right['raw_text']
                or not note['text'].startswith('〔') or not note['text'].endswith('〕')
                or note['text'].count('〕') != 1):
            return False
        for span, part in zip(spans, (opening, tail)):
            start, end = span['char_start'], span['char_end']
            if (span['page'] != part['page'] or span['source_id'] != '992954'
                    or span['source_url'] != part['source_url'] or span['iiif_canvas_id'] != part['canvas']
                    or not 0 <= start < end <= len(part['text'])
                    or part['text'][start:end] != span['raw_text']):
                return False
        cursor = right['char_end']
    for number, field, sense in zip(SENSE_NUMBERS, fields, row['senses']):
        spans = [s for s in field['source_segments'] if s['page'] == page]
        cites = [c for c in sense['citations'] if c['source_id'] == '992954' and c['page'] == page]
        if len(spans) != len(cites):
            return False
        for span, cite in zip(spans, cites):
            start, end = span['char_start'], span['char_end']
            marker = f'({number})' if start or cursor else ''
            if (not cursor <= start < end <= len(tail['text'])
                    or tail['text'][cursor:start] != marker
                    or tail['text'][start:end] != span['raw_text']
                    or cite['quote'] != span['raw_text']):
                return False
            if (cite.get('span_start'), cite.get('span_end'), cite.get('source_url'),
                    cite.get('canvas_id')) != (start, end, tail['source_url'], tail['canvas']):
                return False
            cursor = end
    return cursor == len(tail['text']) > 0


def is_published_carry(row, page):
    """An already joined gloss belongs to the preceding scan, outside our slots."""
    ref = page['lineage']
    carry = ref.get('leading_fragment')
    if not carry or row.get('headword_index', {}).get('entry_id') != carry['index_id']:
        return False
    if 'image_continuation' in row:
        # An extension keeps the original lexeme and appends a second citation.
        verify_extension(row)
        n = page['page']
        receipt = json.loads(Path(f'docs/evidence/genkai-{n}-extension.json').read_bytes())
        # The original OCR and the scan transcription can differ (オ / 才).
        # verify_extension binds both to the same two-scan extraction.
        review = json.loads(READINGS.read_bytes())[str(n)]
        pin = review['opening_publication']
        tail = row['senses'][-1]['citations'][-1]
        boxes = {r['box'] for r in tail['ocr_ranges']}
        return (receipt['status'] == 'verified' and receipt['entry_id'] == row['id']
                and receipt['index_id'] == carry['index_id']
                and receipt['detail_sha256'] == digest(canonical(row))
                and tail['page'] == n and tail['quote'] == review['transcription']
                and pin['next_ocr'] == carry['text'] and pin['next_image_sha256'] == ref['image_sha256']
                and [r['box'] for r in carry['ocr_ranges']] == pin['next_boxes']
                and tail['ocr_ranges'] == carry['ocr_ranges'] and bool(boxes)
                and not any(boxes.intersection(s['ocr_boxes']) for s in ref['slots']))
    path = Path(f"config/extraction/genkai-{page['page']}-join.json")
    if not path.is_file():
        return False
    audit = json.loads(path.read_bytes())
    target = audit.get('index_only_id')
    # Existing indexed entries keep their IDs both for a single continuous
    # gloss (氷樣, 510–511) and for numbered senses (檜扇, 500–501).
    retained = not target and not audit.get('redirect_unindexed') and bool(audit.get('previous_id'))
    if retained:
        target = audit.get('previous_id')
    expected_quote = carry['text']
    numbered = False
    if target or audit.get('redirect_unindexed'):
        n = page['page']
        receipt = Path(f'docs/evidence/genkai-{previous_spread(n)}-{n}-joined.json')
        if not receipt.is_file():
            return False
        ledger = json.loads(receipt.read_bytes())
        pub = ledger['publication']
        if audit.get('redirect_unindexed'):
            target = pub.get('redirects', {}).get(audit['previous_id'])
        if (not target or ledger['audit'] != audit or pub['status'] != 'published'
                or not pub['database_written'] or pub['entry_ids'] != [target]
                or pub['run_id'] != row['machine_extraction'].get('run_id')
                or pub['import_id'] != row['machine_extraction'].get('import_id')):
            return False
        # The section prefix preserves raw OCR. The citation uses the joined
        # transcription, which may correct characters in that same prefix.
        tail = ledger['joined']['parts'][1]
        if (tail['page'] != n or tail['ocr_ranges'] != carry['ocr_ranges']
                or tail['ocr'] != carry['text']
                or tail['image_sha256'] != ref['image_sha256']
                or tail['ocr_sha256'] != ref['ocr_sha256']):
            return False
        expected_quote = tail['text']
        segments = [seg for field in ledger['extraction']['fields']['definition']
                    for seg in field['source_segments'] if seg['page'] == n]
        numbered = len(segments) != 1 or segments[0]['raw_text'] != expected_quote
        if retained:
            count = audit.get('previous_sense_count', 1)
            if (len(row['senses']) != count or numbered != (count > 1)
                    or not audit.get('previous_sha256') or pub.get('redirects')):
                return False
    boxes = [r['box'] for r in carry['ocr_ranges']]
    citations = [c for s in row['senses'] for c in s['citations']
                 if c['source_id'] == '992954' and c['page'] == page['page']]
    return (target == row['id'] and audit['index_id'] == carry['index_id']
            and audit['record_sha256'] == row['machine_extraction']['record_sha256']
            and audit['following_id'] == ref['slots'][0]['index_id']
            and boxes and boxes == audit['boxes'][1]
            and not any(set(boxes).intersection(s['ocr_boxes']) for s in ref['slots'])
            and (matches_numbered_carry(row, page['page'], ledger) if numbered or retained else
                 [c['quote'] for c in citations] == [expected_quote]))


def snapshot(conn, number, dry_run):
    profile = load_profile('genkai')
    _, (page,) = prepare_section(profile, source_pages(profile, [number]))
    slots = page['lineage']['slots']
    rows = conn.execute("""
        SELECT detail FROM published.entry_details
        WHERE jsonb_path_exists(detail,
          '$.senses[*].citations[*] ? (@.source_id == $pid && @.page == $page)', %s)
        ORDER BY lexeme_id
    """, (Jsonb(dict(pid='992954', page=number)),)).fetchall()
    previous = []
    for result in rows:
        row = result['detail']
        if not row.get('machine_extraction'):
            previous.append(row)
        elif not is_published_carry(row, page):
            raise ValueError(f'{number} already has published machine extractions')
    path = Path(f'data/processed/genkai-992954/{number}-before.json')
    if path.exists():
        if json.loads(path.read_bytes()) != previous:
            raise ValueError(f'Public data diverged from {path}')
    elif not dry_run:
        with path.open('x', encoding='utf-8') as out:
            json.dump(previous, out, ensure_ascii=False)
            out.write('\n')
    print(number, 'slots', len(slots), 'held', sum(bool(s['hold']) for s in slots),
          'previous', len(previous), 'dry_run', dry_run)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', required=True, type=int, nargs='+')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    with connect(publisher=True) as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        for number in args.page:
            snapshot(conn, number, args.dry_run)
