"""Load a batch of image-verified Jirin senses into the editorial QA database."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from hashlib import file_digest
from pathlib import Path
from statistics import median
from time import perf_counter
import json

from psycopg.types.json import Jsonb

from kokusho_etl.database import connect
from kokusho_etl.langextract.publication import extracted_senses, public_citations, record_forms, write_publication
from kokusho_etl.providers import source_config
from kokusho_etl.storage import canonical, digest
from scripts.editorial_citation_index import AVAILABLE
from scripts.import_coordinates import verify_search
from scripts.link_reviewed_candidates import link_candidates
from scripts.verify_published_search import sense_search_term

SOURCE_ID = '863016'
DATABASE = 'kojimaru_editorial_qa'


def definition_groups(row):
    if 'numbered_definitions' in row:
        return row['numbered_definitions']
    return [dict(segments=row['definition'])]


def segment_text(segments):
    return ''.join(segment['raw_text'] for segment in segments)


def claimed_segments(row):
    segments = [row['heading']]
    for group in definition_groups(row):
        if 'marker' in group:
            segments.append(group['marker'])
        segments.extend(group['segments'])
    segments.extend(row.get('printed_context', []))
    return segments


def receipt(path):
    raw = path.read_bytes()
    return checked_receipt(path, raw, json.loads(raw))


def checked_receipt(path, raw, batch):
    if batch['source'] != SOURCE_ID or not batch['entries']:
        raise ValueError('Expected a nonempty, image-reviewed Jirin batch')
    rows = batch['entries']
    if len({row['key'] for row in rows}) != len(rows):
        raise ValueError('Duplicate Jirin review keys')

    filenames = dict.fromkeys(row[kind] for row in rows for kind in ('image', 'crop'))
    if any(not name or Path(name).name != name for name in filenames):
        raise ValueError('Expected a local image or crop filename')

    def file_hash(name):
        with (path.parent / name).open('rb') as stream:
            return file_digest(stream, 'sha256').hexdigest()

    if len(filenames) < 6:
        hashes = {name: file_hash(name) for name in filenames}
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:
            hashes = dict(zip(filenames, pool.map(file_hash, filenames), strict=True))

    @cache
    def decisions(file):
        raw = file.read_bytes()
        indexed = defaultdict(list)
        for decision in json.loads(raw).values():
            if decision.get('action') == 'register':
                key = decision['headword'], decision['reading'], decision.get('part_of_speech', '名')
                indexed[key].append(decision)
        return digest(raw), indexed

    for row in rows:
        for kind in ('image', 'crop'):
            name = row[kind]
            if hashes[name] != row[f'{kind}_sha256']:
                raise ValueError(f'Source image or crop changed for {row["key"]}')
        if row['arm'] not in ('priority', 'page_order'):
            raise ValueError(f'Missing original-image decision for {row["key"]}')
        checksum, indexed = decisions(path.parent / (row['arm'].replace('_', '-') + '-decisions.json'))
        groups = definition_groups(row)
        numbered = 'numbered_definitions' in row
        if (checksum != row['receipt']
                or row['part_of_speech'] not in ('名', '名、副')
                or not groups or not all(group['segments'] for group in groups) or not row['note'].strip()):
            raise ValueError(f'Missing original-image decision for {row["key"]}')
        if numbered and ('definition' in row or len(groups) < 2
                         or len({group['marker']['raw_text'] for group in groups}) != len(groups)
                         or any(not group['marker']['raw_text'].strip() for group in groups)):
            raise ValueError(f'Invalid original sense labels for {row["key"]}')
        key = row['headword'], row['reading'], row['part_of_speech']
        values = indexed.get(key, ())
        if numbered:
            expected = [dict(label=group['marker']['raw_text'], text=segment_text(group['segments'])) for group in groups]
            values = [r for r in values if r.get('definitions') == expected and r.get('candidate_id') == row['key']]
        else:
            values = [r for r in values if r.get('definition') == segment_text(groups[0]['segments'])]
        if len(values) != 1 or values[0]['next'] != row['next_heading']['raw_text']:
            raise ValueError(f'Image decision differs from the registration for {row["key"]}')
        l,t,r,b = row['crop_bounds']
        for segment in claimed_segments(row):
            x,y,w,h = segment['image_region']
            if not (l <= x < x+w <= r and t <= y < y+h <= b):
                raise ValueError(f'Printed citation falls outside the inspected crop: {row["key"]}')
    return digest(raw), rows


def build_items(rows, origin, identity, filename):
    items = []
    for ordinal, row in enumerate(rows):
        heading = [row['heading']]
        groups = definition_groups(row)
        fields = {
            'headword': [dict(text=row['headword'], source_segments=heading)],
            'reading': [dict(text=row['reading'], source_segments=heading)],
            'definition': [dict(text=segment_text(group['segments']), source_segments=group['segments']) for group in groups],
        }
        context = row.get('printed_context', [])
        if context:
            fields['printed_context'] = [dict(text=segment_text(context), source_segments=context)]
        record = dict(fields=fields)
        key = row['key']
        identifier = str(int(digest(key.encode())[:15], 16))
        senses = extracted_senses(record, origin)
        printed_definitions = []
        for sense, group in zip(senses, groups, strict=True):
            if 'marker' in group:
                sense['source_label'] = group['marker']['raw_text']
                sense['citations'] = public_citations([group['marker'], *group['segments']], origin)
            if any(c['evidence_kind'] == 'image_transcription_unreviewed' for c in sense['citations']):
                sense['ocr_status'] = 'image_transcription_unreviewed'
            printed_definitions.append((sense['source_label'] or '') + sense['definition_original'])
        printed_text = f'{row["headword"]}\n' + '\n'.join(printed_definitions) + segment_text(context)
        extraction = dict(
            engine='editorial-registration', source_entry_key=key, record_sha256=digest(canonical(row)),
            run_id=identity, import_id=identity, raw_text=printed_text, definition_status='extracted',
            review_status='provisional', citations=public_citations(claimed_segments(row), origin),
            fields=[dict(name=name, values=[dict(text=value['text'], citations=public_citations(value['source_segments'], origin))
                    for value in values]) for name, values in fields.items()],
            editorial_receipt=dict(receipt=filename, receipt_ordinal=ordinal, receipt_sha256=identity,
                image_sha256=row['image_sha256'], crop_sha256=row['crop_sha256'], crop=row['crop_bounds'],
                image_note=row['note'], next_heading_boundary=public_citations([row['next_heading']], origin)[0]),
        )
        detail = dict(id=identifier, extraction_id=key, artifact_id=identity, headword=row['headword'],
                      reading=row['reading'], part_of_speech=row['part_of_speech'], original_text=printed_text,
                      publication_status='provisional', forms=record_forms(record, 'jirin'), examples=[],
                      senses=senses, machine_extraction=extraction)
        items.append(dict(detail=detail, record=record, added_senses=True))
    return items


def validate_batch(conn, rows, items, *, indexed=None):
    conn.execute('''CREATE TEMP TABLE jirin_review_spans
        (key text,page int,a int,b int,quote text,page_hash text,claimed boolean) ON COMMIT DROP''')
    with conn.cursor().copy('COPY jirin_review_spans FROM STDIN') as copy:
        for row in rows:
            for s in [*claimed_segments(row), row['next_heading']]:
                if s['source_id'] != SOURCE_ID or s['page'] != row['page'] or not s['image_region']:
                    raise ValueError(f'Jirin source geometry changed for {row["key"]}')
                for o in s.get('ocr_ranges', [s]):
                    copy.write_row((row['key'],s['page'],o['char_start'],o['char_end'],o['raw_text'],
                                    row['raw_ocr_sha256'],s is not row['next_heading']))
    bad = conn.execute('''WITH pages AS MATERIALIZED (
       SELECT p.page,p.raw_text,encode(sha256(convert_to(p.raw_text,'UTF8')),'hex') AS hash
       FROM published.ocr_pages p JOIN (SELECT DISTINCT page FROM jirin_review_spans) t USING(page)
       WHERE p.source_id='863016'
      ) SELECT t.key FROM jirin_review_spans t LEFT JOIN pages p USING(page)
      WHERE substr(p.raw_text,t.a+1,t.b-t.a) IS DISTINCT FROM t.quote
      OR p.hash IS DISTINCT FROM t.page_hash LIMIT 1''').fetchone()
    if bad:
        raise ValueError(f'Original OCR page or range changed: {bad["key"]}')
    source = conn.execute("SELECT 1 FROM published.ocr_sources WHERE id='863016' AND detail#>>'{rights,label}'='PDM'").fetchone()
    if not source:
        raise ValueError('Missing PDM Jirin source')
    ids = [int(i['detail']['id']) for i in items]
    if conn.execute('''SELECT 1 FROM published.entry_details WHERE lexeme_id=ANY(%s)
        UNION ALL SELECT 1 FROM published.entry_redirects WHERE previous_id=ANY(%s) OR current_id=ANY(%s) LIMIT 1''',
        (ids,ids,ids)).fetchone():
        raise ValueError('Existing Jirin entry ID or redirect')
    names = [(row['key'],row['headword'],row['reading']) for row in rows]
    duplicates = conn.execute('''WITH wanted AS (SELECT * FROM unnest(%s::text[],%s::text[],%s::text[]) w(key,head,reading))
     SELECT w.key FROM wanted w JOIN published.lookup_forms f ON f.match_key=published.word_key(w.head)
     JOIN published.entry_rank r ON r.lexeme_id=f.lexeme_id AND r.sources ? '863016'
     JOIN published.entry_details d ON d.lexeme_id=f.lexeme_id
     WHERE f.form_type='headword' AND (d.detail->>'reading'=w.reading OR d.detail->>'extraction_id'=w.key)
     UNION SELECT w.key FROM wanted w JOIN published.entry_details d ON d.detail->>'extraction_id'=w.key
     UNION SELECT a.key FROM wanted a JOIN wanted b ON a.key<>b.key AND a.reading=b.reading
      AND published.word_key(a.head)=published.word_key(b.head)
     ORDER BY key''',tuple(map(list,zip(*names,strict=True)))).fetchall()
    if indexed is None:
        indexed = conn.execute(f'SELECT {AVAILABLE} AS available').fetchone()['available']
    # The index spans all dictionaries. Filter by source and page before
    # inspecting the exact OCR citation ranges on each candidate.
    candidate = (
        "published.editorial_citation_keys(s.detail) && ARRAY['863016:'||p.page::text,'863016:*'] AND"
        if indexed else ""
    )
    overlaps = conn.execute(f'''WITH pages AS MATERIALIZED (
     SELECT DISTINCT page FROM jirin_review_spans WHERE claimed
    ), old AS MATERIALIZED (
     SELECT p.page, d.lexeme_id, d.detail FROM pages p
     CROSS JOIN LATERAL (
       SELECT s.lexeme_id,s.detail FROM published.entry_details s
       CROSS JOIN LATERAL (SELECT
         jsonb_path_query_array(s.detail,'$.senses[*].citations[*].page')
         || jsonb_path_query_array(s.detail,'$.machine_extraction.citations[*].page')
         || jsonb_path_query_array(s.detail,'$.headword_index.citations[*].page')
         || jsonb_path_query_array(s.detail,'$.source_transcription.citations[*].page') AS cited_pages) x
       WHERE {candidate} (x.cited_pages @> jsonb_build_array(p.page)
          OR x.cited_pages @> jsonb_build_array(p.page::text))
       OFFSET 0
     ) d JOIN published.entry_rank r ON r.lexeme_id=d.lexeme_id AND r.sources ? '863016'
    ), citations AS (
     SELECT old.lexeme_id, old.page, c FROM old CROSS JOIN LATERAL jsonb_array_elements(
       jsonb_path_query_array(detail,'$.senses[*].citations[*]') ||
       coalesce(detail#>'{{machine_extraction,citations}}','[]'::jsonb)) c
     WHERE c->>'source_id'='863016' AND (c->>'page')::int=old.page
    )
     SELECT DISTINCT t.key,citations.lexeme_id FROM citations
     CROSS JOIN LATERAL jsonb_array_elements(CASE
       WHEN jsonb_typeof(c->'ocr_ranges')='array' THEN c->'ocr_ranges'
       ELSE jsonb_build_array(jsonb_build_object('char_start',c->>'span_start','char_end',c->>'span_end')) END) r
     JOIN jirin_review_spans t ON citations.page=t.page AND t.a<(r->>'char_end')::int
       AND (r->>'char_start')::int<t.b AND t.claimed
     ORDER BY t.key,citations.lexeme_id''').fetchall()
    if duplicates or overlaps:
        evidence = dict(duplicate=[r['key'] for r in duplicates],
                        overlap=[dict(key=r['key'], existing_id=str(r['lexeme_id'])) for r in overlaps])
        raise ValueError('Conflicting Jirin entries: ' + json.dumps(evidence, ensure_ascii=False))


def anonymous_checks(conn, items):
    verify_search(conn, items)
    details = {item['detail']['id']:item['detail'] for item in items}
    queries = [(d['id'], d['headword'], Jsonb([
        dict(id=sense['id'], body=sense_search_term(sense['definition_original'])) for sense in d['senses']
    ])) for d in details.values()]
    conn.execute('SET LOCAL ROLE kokusho_anon')
    try:
        results = conn.execute('''SELECT q.id,api.get_entry(q.id,'','literal') AS detail,
         EXISTS (SELECT 1 FROM api.search_entries(q.head,'literal',100,0,ARRAY['863016']) s WHERE s.id=q.id) AS head,
         NOT EXISTS (
           SELECT 1 FROM jsonb_to_recordset(q.senses) AS expected(id text,body text)
           WHERE NOT EXISTS (
             SELECT 1 FROM api.search_senses(expected.body,false,100,0,ARRAY['863016']) s
             WHERE s.id=q.id AND s.sense_id=expected.id
           )
         ) AS sense
         FROM unnest(%s::text[],%s::text[],%s::jsonb[]) q(id,head,senses)''',tuple(map(list,zip(*queries,strict=True))))
        for result in results:
            if result['detail'] != details.pop(result['id']) or not result['head'] or not result['sense']:
                raise ValueError(f'Anonymous detail, heading or sense failed: {result["id"]}')
        if details:
            raise ValueError('Anonymous verification omitted a registered Jirin item')
    finally:
        if conn.info.transaction_status.name != 'INERROR':
            conn.execute('RESET ROLE')


def register(conn, identity, rows, filename, write):
    if conn.info.host != '127.0.0.1' or conn.info.dbname != DATABASE:
        raise ValueError('This command requires the editorial isolation database')
    origin = source_config('ndl', SOURCE_ID)
    items = build_items(rows, origin, identity, filename)
    entry_ids = [i['detail']['id'] for i in items]
    sense_count = sum(len(i['detail']['senses']) for i in items)
    result = dict(sha256=identity, registered=len(items), anonymous_headword_and_sense=len(items), entry_ids=entry_ids)
    release = f'jirin-reviewed-qa:{identity}'
    start = perf_counter()
    with conn.transaction(force_rollback=not write):
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        stored = conn.execute('SELECT detail FROM published.provisional_releases WHERE source_id=%s',(release,)).fetchone()
        if stored:
            if stored['detail'] != result:
                raise ValueError('Jirin release identity changed')
            anonymous_checks(conn, items)
            return dict(result,status='verified_replay',seconds=perf_counter()-start)
        validate_batch(conn, rows, items)
        write_publication(conn, items, dict(id=identity,parameters=dict(profile=dict(dictionary='jirin'))))
        link_candidates(conn, ((SOURCE_ID, item['detail']) for item in items))
        updated = conn.execute('''UPDATE published.sources
          SET detail=jsonb_set(detail,'{entry_count}',to_jsonb((detail->>'entry_count')::int+%s)) WHERE id=863016''',(len(items),))
        if updated.rowcount!=1:
            raise ValueError('Missing Jirin source card')
        conn.execute('''UPDATE published.release_info SET detail=detail||jsonb_build_object(
          'entry_count',(detail->>'entry_count')::int+%s,'sense_count',(detail->>'sense_count')::int+%s)
          WHERE singleton''',(len(items),sense_count))
        anonymous_checks(conn, items)
        conn.execute('INSERT INTO published.provisional_releases VALUES(%s,%s,%s)',
                     (release,identity,Jsonb(result)))
    return dict(result,status='applied' if write else 'rolled_back',seconds=perf_counter()-start)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch',type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply',metavar='REHEARSAL_SHA256')
    mode.add_argument('--compare',action='store_true')
    args = parser.parse_args()
    identity,rows=receipt(args.batch)
    if args.apply and args.apply!=identity:
        raise ValueError('Batch differs from the rehearsal')
    with connect() as conn:
        if args.compare:
            measures={'batch':[],'individual':[]}
            for effort in ('batch','individual','individual','batch','batch','individual'):
                bundles=[rows] if effort=='batch' else [[r] for r in rows]
                start=perf_counter()
                for bundle in bundles:
                    trial=identity if effort=='batch' else digest(canonical(bundle))
                    report=register(conn,trial,bundle,args.batch.name,False)
                    if report['status']!='rolled_back':
                        raise ValueError('Benchmark must be run before the batch is applied')
                measures[effort].append(perf_counter()-start)
            result=dict(status='rolled_back',sha256=identity,entries=len(rows),trials=measures,
                        medians={k:median(v) for k,v in measures.items()})
        else:
            result=register(conn,identity,rows,args.batch.name,bool(args.apply))
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
