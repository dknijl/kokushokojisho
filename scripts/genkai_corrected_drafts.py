"""Publish only missing AI explanations on previously resegmented Genkai entries."""
import argparse
import json
from copy import deepcopy
from pathlib import Path

from psycopg.types.json import Jsonb
from kokusho_etl.database import connect
from kokusho_etl.genkai_drafts import add_drafts, image_drafts
from kokusho_etl.langextract.runtime import read_run
from kokusho_etl.storage import canonical, digest

RELEASE = 'genkai-drafts-112-142'
PINS = Path('config/extraction') / (RELEASE + '.json')


def reviewed_rows():
    pins = json.loads(PINS.read_bytes())
    for n, keys in pins.items():
        ledger = json.loads(Path(f'docs/evidence/genkai-{n}-section.json').read_bytes())
        pub = ledger['publication']
        page, = read_run(ledger['run_id'])['plan']['pages']
        spec = image_drafts(int(n))
        image = Path(f'data/processed/genkai-992954/{n}.jpg')
        if (page['page'] != int(n) or page['source_id'] != '992954'
                or page['input_sha256'] != digest(page['raw_text'].encode())
                or not (digest(image.read_bytes()) == spec['image_sha256'] == page['lineage']['image_sha256'])
                or not pub['database_written'] or pub['run_id'] != ledger['run_id']):
            raise ValueError('Changed spread or publication')
        for key, sha in keys.items():
            row, = [r for r in ledger['rows'] if r['index_id'] == key]
            if (row['status'] != 'provisional' or row['reasons'] or row['entry_id'] not in pub['entry_ids']
                    or row['entry_id'] in pub.get('image_drafts', {})
                    or digest(canonical(spec['entries'][key])) != sha):
                raise ValueError('Changed or held correction ' + key)
            yield page, pub, row


def redirected_margin(number, key):
    """Recheck a held prediction released separately after the original spread."""
    from kokusho_etl.genkai_drafts import apply_margin_receipts
    from kokusho_etl.langextract.genkai_reconciliation import margin_spec
    pin = margin_spec(number, key)['checks'][key]
    section = Path(f'docs/evidence/genkai-{number}-section.json')
    ledger = json.loads(section.read_bytes())
    apply_margin_receipts(section, ledger)
    receipt = json.loads(section.with_name(f'genkai-{number}-margin-{key[7:]}.json').read_bytes())
    pub = receipt['publication']
    row, = receipt['rows']
    page, = read_run(ledger['run_id'])['plan']['pages']
    if (row not in ledger['rows'] or row['index_id'] != key or row['reasons']
            or row['status'] != 'provisional' or not pub['database_written']
            or pub.get('image_drafts') or pub.get('redirects') != {pin['previous_id']: pin['index_only_id']}
            or page['source_id'] != '992954' or page['page'] != number
            or page['input_sha256'] != digest(page['raw_text'].encode())
            or page['lineage']['image_sha256'] != digest(
                Path(f'data/processed/genkai-992954/{number}.jpg').read_bytes())):
        raise ValueError('Changed margin release')
    yield page, pub, row


def corrected(detail, page, pub, row, *, redirected=False):
    """Check the live LX identity, original evidence and each corrected definition."""
    m = detail['machine_extraction']
    ref = m['image_reference']
    if (detail['id'] != row['entry_id'] or detail['headword_index']['entry_id'] != row['index_id']
            or bool(m.get('previous_ocr_senses')) == redirected or m['record_sha256'] != row['record_sha256']
            or m['run_id'] != pub['run_id'] or m['import_id'] != pub['import_id']
            or m['raw_text'] != row['transcription'] or ref['ocr_boxes'] != row['boxes']
            or ref['transcription_sha256'] != page['input_sha256']
            or page['raw_text'][row['start']:row['end']] != m['raw_text']):
        raise ValueError('Changed LX assignment ' + row['index_id'])
    defs, = [f['values'] for f in m['fields'] if f['name'] == 'definition']
    for value, sense in zip(defs, detail['senses'], strict=True):
        c, = sense['citations']
        if (c['source_url'] != page['source_url'] or c['canvas_id'] != page['iiif_canvas_id']
                or c['evidence_kind'] != 'image_transcription_unreviewed'
                or not row['start'] <= c['span_start'] < c['span_end'] <= row['end']
                or c['quote'] != value['text'] or sense['modernization_status'] != 'not_created'):
            raise ValueError('Changed sense ' + row['index_id'])
    item = dict(detail=deepcopy(detail), added_senses=True)
    add_drafts([item], page)
    if item['inflections'] or 'editorial_draft' not in item['detail']:
        raise ValueError('Only missing explanations may be added')
    return item['detail']


def verify(conn, entry, detail):
    for s in detail['senses']:
        found = conn.execute("""SELECT e.detail, d.summary FROM published.entry_documents d
            JOIN published.entry_details e USING(lexeme_id) WHERE d.lexeme_id=%s
            AND d.search_text OPERATOR(public.&@~) public.pgroonga_condition(
              public.pgroonga_query_escape(%s),schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx')""",
            (entry,s['definition_modern'])).fetchone()
        if not found or found['detail'] != detail or found['summary'] != detail['senses'][0]['definition_modern'][:240]:
            raise ValueError('Unsearchable explanation ' + str(entry))


def run(publish, *, release=RELEASE, rows=reviewed_rows, annotate=corrected):
    policy = json.loads(Path('data/editorial/publication-policy.json').read_bytes())
    if policy['mode'] != 'provisional' or policy['authorized_by'] != 'user':
        raise ValueError('Provisional publication not enabled')
    report = dict(review_status='provisional', entries={}, senses=0)
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        prior = conn.execute('SELECT detail FROM published.provisional_releases WHERE source_id=%s',
                             (release,)).fetchone()
        for page, pub, row in rows():
            entry = row['entry_id']
            if entry in report['entries']:
                raise ValueError('Duplicate correction')
            current = conn.execute("""SELECT e.detail,d.search_text,d.summary FROM published.entry_details e
                JOIN published.entry_documents d USING(lexeme_id) WHERE e.lexeme_id=%s FOR UPDATE""",
                (int(entry),)).fetchone()
            detail = current['detail']
            machine = detail['machine_extraction']
            candidate = conn.execute("""SELECT c.review_status, c.run_id, l.status
                FROM ingest.candidates c LEFT JOIN dict.source_entries e ON e.candidate_id=c.id
                LEFT JOIN dict.lexemes l ON l.id=e.lexeme_id
                WHERE c.source_entry_key=%s AND c.payload->>'record_sha256'=%s""",
                (machine['source_entry_key'],row['record_sha256'])).fetchall()
            if (any(r['review_status']=='rejected' or r['status']=='withdrawn' for r in candidate)
                    or not any(r['run_id']==pub['import_id'] for r in candidate)
                    or not any(r['status'] for r in candidate)):
                raise ValueError('Missing or rejected candidate ' + entry)
            base = deepcopy(detail)
            if prior:
                base.pop('editorial_draft')
                for sense in base['senses']:
                    sense.update(definition_modern='', modernization_status='not_created')
            updated = annotate(base,page,pub,row)
            report['entries'][entry] = dict(run_id=pub['run_id'], record_sha256=row['record_sha256'],
                evidence=updated['editorial_draft'], detail_sha256=digest(canonical(updated)))
            report['senses'] += len(updated['senses'])
            if prior:
                if detail != updated:
                    raise ValueError('Previously published correction changed')
            else:
                if (current['summary'] != detail['senses'][0]['definition_original'][:240] or
                        any(s['definition_original'] not in current['search_text'] for s in detail['senses'])):
                    raise ValueError('Changed search text ' + entry)
                if not publish:
                    continue
                modern = [s['definition_modern'] for s in updated['senses']]
                conn.execute('UPDATE published.entry_details SET detail=%s WHERE lexeme_id=%s',
                             (Jsonb(updated), int(entry)))
                conn.execute('UPDATE published.entry_documents SET summary=%s,search_text=%s WHERE lexeme_id=%s',
                             (modern[0][:240], '\n'.join([current['search_text'],*modern]), int(entry)))
            verify(conn,int(entry),updated)
        if not report['entries']:
            raise ValueError('No corrected entries')
        report['status'] = 'verified' if prior or publish else 'preview'
        if prior:
            if prior['detail'] != report:
                raise ValueError('Changed correction receipt')
        elif publish:
            conn.execute('INSERT INTO published.provisional_releases VALUES (%s,%s,%s)',
                         (release, digest(canonical(report)), Jsonb(report)))
            changed = conn.execute("""UPDATE published.sources SET detail=jsonb_set(detail,'{modern_entry_count}',
                to_jsonb((detail->>'modern_entry_count')::integer+%s::integer))
                WHERE id=992954 AND detail ? 'modern_entry_count'""", (len(report['entries']),))
            if changed.rowcount != 1:
                raise ValueError('Missing source card')
            versions = conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
            conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object(
                'version',%s::text,'published_at',now()) WHERE singleton""", (digest(canonical(versions)),))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish', action='store_true')
    from kokusho_etl.genkai_joined_drafts import RELEASE as joined_release, joined_releases
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--margin', nargs=2, metavar=('PAGE', 'INDEX_ID'),
                        help='Add a missing explanation after a verified margin redirect')
    source.add_argument('--joined', nargs='?', const=joined_release, choices=joined_releases(),
                        help='Explain a batch of two-scan entries (default 101–164)')
    args = parser.parse_args()
    if args.margin:
        from functools import partial
        number, key = args.margin
        report = run(args.publish, release=f'genkai-drafts-margin-{int(number)}-{key[7:]}',
                     rows=partial(redirected_margin, int(number), key),
                     annotate=partial(corrected, redirected=True))
    elif args.joined:
        from kokusho_etl.genkai_joined_drafts import reviewed_joins, annotate_join
        report = run(args.publish, release=args.joined, rows=lambda: reviewed_joins(args.joined), annotate=annotate_join)
    else:
        report = run(args.publish)
    print(json.dumps(report, ensure_ascii=False, indent=2))
