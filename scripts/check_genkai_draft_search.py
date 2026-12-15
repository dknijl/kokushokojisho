"""Check published image drafts against their receipts, PGroonga and lookup forms."""
import argparse
import json
from pathlib import Path

from kokusho_etl.database import connect
from kokusho_etl.langextract.genkai_extension import verify_extension
from kokusho_etl.genkai_drafts import (
    image_drafts, inflections, genkai_ledgers, correction_receipts, released_drafts,
)
from kokusho_etl.storage import canonical, digest
from genkai_corrected_drafts import verify


def check_page(conn, page):
    paths = [p for p in genkai_ledgers() if p.name.startswith(f'genkai-{page}-')]
    counts = dict(page=page, entries=0, senses=0, forms=0)
    seen = set()
    source = image_drafts(page)
    corrections = correction_receipts()
    for path in paths:
        ledger = json.loads(path.read_bytes())
        drafts = released_drafts(ledger, corrections)
        if not drafts:
            continue
        check_release(conn, page, source, ledger, counts, seen, drafts)
    if not seen:
        raise ValueError(f'No published image drafts on page {page}')
    return counts


def check_release(conn, page, source, ledger, counts, seen, drafts):
    published = ledger['publication']
    if not drafts or not published['database_written'] or published['status'] != 'published':
        raise ValueError(f'No published image drafts on page {page}')
    before = counts['entries']
    for item in ledger['rows']:
        if item['status'] != 'provisional':
            continue
        key = item['index_id']
        entry = item['entry_id']
        if entry not in drafts:
            if key in source['entries']:
                raise ValueError('Unpublished draft ' + key)
            continue
        if key in seen:
            raise ValueError('Duplicate published draft ' + key)
        seen.add(key)
        receipt = drafts[entry]
        draft = source['entries'][key]
        detail = conn.execute('SELECT detail FROM published.entry_details WHERE lexeme_id=%s',
                              (int(entry),)).fetchone()['detail']
        if (detail['editorial_draft'] != receipt or receipt['index_id'] != key
                or receipt['page'] != page or receipt['image_sha256'] != source['image_sha256']
                or receipt['draft_sha256'] != digest(canonical(draft))
                or detail['machine_extraction']['record_sha256'] != item['record_sha256']
                or detail['machine_extraction']['raw_text'] != draft['quote']
                or not detail['senses']):
            raise ValueError('Receipt mismatch ' + key)
        for sense, note in zip(verify_extension(detail)['senses'], draft['senses'], strict=True):
            citation, = sense['citations']
            if (not note['modern'] or sense['definition_modern'] != note['modern']
                    or sense['modernization_status'] != 'ai_draft' or sense['review_status'] != 'provisional'
                    or sense['definition_original'] != note['original'] or citation['quote'] != note['original']
                    or citation['page'] != page or citation['source_id'] != '992954'):
                raise ValueError('Unverified draft ' + key)
        verify(conn, int(entry), detail)
        for form in inflections(draft, detail['reading'], receipt):
            row = conn.execute("""SELECT 1 FROM published.lookup_forms WHERE lexeme_id=%s
                AND surface=%s AND match_key=published.word_key(%s) AND form_type='inflected'
                AND conjugation=%s AND provenance->'derivation'=%s::jsonb""",
                (int(entry), form['text'], form['text'], form['conjugation'],
                 json.dumps(form['derivation']))).fetchone()
            if not row:
                raise ValueError('Missing inflection ' + key + ' ' + form['text'])
            counts['forms'] += 1
        counts['entries'] += 1
        counts['senses'] += len(detail['senses'])
    if counts['entries'] - before != len(drafts):
        raise ValueError('Unmatched publication receipt')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pages', type=int, nargs='+')
    args = parser.parse_args()
    with connect(publisher=True) as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for page in args.pages:
            print(json.dumps(check_page(conn, page)))
