"""Source-bound reading aids for Genkai entries spanning two consecutive scans."""
import json
from pathlib import Path

from .genkai_scans import next_spread
from .storage import canonical, digest

RELEASE = 'genkai-joined-101-164'
DRAFT = Path('data/editorial') / (RELEASE + '.json')
RECEIPT = Path('docs/evidence') / (RELEASE + '.json')


def joined_releases():
    return {p.stem: p for p in sorted(DRAFT.parent.glob('genkai-joined-*.json'))}


def reviewed_joins(release=RELEASE):
    data = json.loads(joined_releases()[release].read_bytes())
    if data['status'] != 'ai_draft' or data['source_id'] != '992954':
        raise ValueError('Wrong source or review status')
    for key, row in data['entries'].items():
        n = row['page']
        ledger = json.loads(Path(f'docs/evidence/genkai-{n}-{next_spread(n)}-joined.json').read_bytes())
        pub, record, join = ledger['publication'], ledger['extraction'], ledger['joined']
        if (pub['status'] != 'published' or not pub['database_written'] or pub['errors']
                or pub['entry_ids'] != [row['entry_id']] or key != join['index_id']
                or join['status'] != 'provisional' or pub['run_id'] != row['run_id']
                or ledger['run_id'] != pub['run_id'] or record['record_sha256'] != row['record_sha256']
                or record['raw_text'] != row['quote'] or record['image_reference']['parts'] != join['parts']
                or [p['page'] for p in join['parts']] != [n, next_spread(n)]
                or row['quote'] != ''.join(p['text'] for p in join['parts'])
                or not row['senses']):
            raise ValueError('Different joined entry ' + key)
        for p in join['parts']:
            image = Path('data/processed/genkai-992954') / f"{p['page']}.jpg"
            if (digest(image.read_bytes()) != p['image_sha256']
                    or row['quote'][p['start']:p['end']] != p['text']):
                raise ValueError('Changed image or transcription ' + key)
        yield record, pub, dict(row, index_id=key)


def evidence(row, record):
    parts = record['image_reference']['parts']
    return dict(index_id=row['index_id'], page=row['page'], source_id='992954', status='ai_draft',
                draft_sha256=digest(canonical(row)), joined_images=[p['image_sha256'] for p in parts])


def check_sense(note, field, parts):
    spans = field['source_segments']
    if (not note['modern'].strip() or not note['original'] or note['original'] != field['text']
            or note['original'] != ''.join(s['raw_text'] for s in spans)
            or [s['page'] for s in spans] != sorted({s['page'] for s in spans})):
        raise ValueError('Changed joined sense')
    for span in spans:
        part, = [p for p in parts if p['page'] == span['page']]
        start, end = span['char_start'], span['char_end']
        if (span['source_id'] != '992954' or span['source_url'] != part['source_url']
                or span['iiif_canvas_id'] != part['canvas']
                or span['evidence_kind'] != 'image_transcription_unreviewed'
                or not 0 <= start < end <= len(part['text']) or part['text'][start:end] != span['raw_text']):
            raise ValueError('Unverified joined citation')
    return spans


def annotate_join(detail, record, pub, row):
    machine = detail['machine_extraction']
    parts = machine['image_reference']['parts']
    if ('editorial_draft' in detail or detail['publication_status'] != 'provisional'
            or detail['id'] != row['entry_id'] or detail['reading'] != row['reading']
            or detail['headword_index']['entry_id'] != row['index_id']
            or machine['review_status'] != 'provisional' or machine['import_id'] != pub['import_id']
            or machine['run_id'] != row['run_id'] or machine['record_sha256'] != row['record_sha256']
            or machine['raw_text'] != row['quote'] or parts != record['image_reference']['parts']):
        raise ValueError('Unverified joined assignment ' + row['index_id'])
    for sense, note, field in zip(detail['senses'], row['senses'], record['fields']['definition'], strict=True):
        if (sense['review_status'] != 'provisional' or sense['definition_modern']
                or sense['modernization_status'] != 'not_created' or sense['definition_original'] != note['original']):
            raise ValueError('Not an unexplained provisional sense')
        for c, span in zip(sense['citations'], check_sense(note, field, parts), strict=True):
            if (any(c[k] != span[k] for k in ('page','source_id','source_url','evidence_kind'))
                    or c['canvas_id'] != span['iiif_canvas_id'] or c['quote'] != span['raw_text']
                    or (c['span_start'],c['span_end']) != (span['char_start'],span['char_end'])):
                raise ValueError('Changed citation in database')
    detail['editorial_draft'] = evidence(row, record)
    for sense, note in zip(detail['senses'], row['senses'], strict=True):
        sense.update(definition_modern=note['modern'], modernization_status='ai_draft')
    return detail


def published_joins():
    seen = set()
    for receipt in sorted(RECEIPT.parent.glob('genkai-joined-*.json')):
        for row in published_batch(receipt):
            if row['id'] in seen:
                raise ValueError('Repeated joined entry')
            seen.add(row['id'])
            yield row


def published_batch(receipt):
    report = json.loads(receipt.read_bytes())
    if report['status'] != 'verified' or report['review_status'] != 'provisional':
        raise ValueError('Unverified joined release')
    count = 0
    for record, pub, row in reviewed_joins(receipt.stem):
        item = report['entries'].pop(row['entry_id'])
        aid = evidence(row, record)
        if (item['run_id'] != pub['run_id'] or item['record_sha256'] != row['record_sha256']
                or item['evidence'] != aid):
            raise ValueError('Unmatched joined release')
        senses = []
        for note, field in zip(row['senses'], record['fields']['definition'], strict=True):
            spans = check_sense(note, field, record['image_reference']['parts'])
            first = spans[0]
            sense = dict(note, page=first['page'], url=first['source_url'], source_id=first['source_id'])
            if len(spans) == 2:
                tail = spans[1]
                sense['continuation'] = dict(page=tail['page'], url=tail['source_url'], quote=tail['raw_text'])
            senses.append(sense)
        count += len(senses)
        yield dict(id=row['entry_id'], key=row['index_id'], reading=row['reading'],
                   image_reference=aid, forms=[], senses=senses)
    if report['entries'] or count != report['senses']:
        raise ValueError('Incomplete joined release')
