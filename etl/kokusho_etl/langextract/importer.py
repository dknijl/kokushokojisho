"""Atomic, repeatable import of grounded LX evidence into canonical drafts.

Earlier canonical evidence is never silently replaced by a new model answer.
All individual attributes and their page spans remain in ingest.candidates;
existing forms, source_senses, citations and examples hold searchable facts.
"""
import json
from collections import defaultdict
from pathlib import Path
from psycopg.types.json import Jsonb
from ..database import connect
from ..providers import batch_for
from ..storage import canonical, digest, save_immutable
from .corpus import load_profile, source_pages
from .recovery import expected_windows
from .runtime import ROOT, read_run, run_lock, validate_run, statistics

VERSION = 'langextract-import-v1'
PRE_REGION_IMPORTER = '9c5058a3aff3ad3762db824eeff73d217351ec14038d30cceac00e6a2cd26752'
PRE_CONTINUATION_IMPORTER = '7ca34952690a15e679b110d58a8f6413a372ecb14dc64fa9530b9f16a2934c9f'


def evidence_record(entry):
    """Remove window-relative offsets; identity follows the original headword."""
    head = entry['fields']['headword'][0]
    anchor = [{k: s[k] for k in ('source_id', 'page', 'char_start', 'char_end')}
              for s in head['source_segments']]
    if 'image_reference' in entry:
        anchor[0]['image_region'] = entry['source_segments'][0]['image_region']
    if 'print_reference' in entry:
        anchor = [{'source_id': s['source_id'], 'page': s['page'],
                   'char_start': r['char_start'], 'char_end': r['char_end']}
                  for s in head['source_segments'] for r in s['ocr_ranges']]
    record = {'source_entry_key': 'lx:' + digest(canonical(anchor)),
              'raw_text': entry['raw_text'], 'source_segments': entry['source_segments'],
              'fields': {name: [{'text': value['text'], 'source_segments': value['source_segments']}
                                for value in values] for name, values in entry['fields'].items()},
              'ocr_status': entry.get('ocr_status','uncorrected'), 'boundary_status': 'machine_unreviewed'}
    if 'image_reference' in entry:
        record['image_reference'] = entry['image_reference']
    if 'print_reference' in entry:
        record['print_reference'] = entry['print_reference']
    return {**record, 'record_sha256': digest(canonical(record))}


def prepare_import(identity, root=ROOT):
    """Recheck raw output against retained NDL pages before any database write."""
    run = read_run(identity, root); plan = run['plan']
    printed = plan['profile'].get('input_kind')=='ordered_ocr'
    approved = load_profile(plan['profile']['dictionary'], plan['profile']['volume'])
    if approved['source_id'] != plan['profile']['source_id']:
        raise ValueError('Extraction profile source differs from the configured dictionary')
    image = plan['profile'].get('input_kind') == 'image_transcription'
    pages = source_pages(approved if image or printed else plan['profile'], [p['page'] for p in plan['pages']])
    from .image_page import prepare,has_image_page
    if printed:
        from .printed_layout import prepare as prepare_printed
        profile,pages = prepare_printed(approved,pages)
        if profile != plan['profile']:
            raise ValueError('Expected current printed profile')
    elif image and not has_image_page(pages):
        from .image_page import prepare_section
        profile,pages = prepare_section(approved,pages,version=plan['profile']['version'])
        if profile!=plan['profile']:
            raise ValueError('Expected current image section')
    elif image or has_image_page(pages):
        profile,pages = prepare(approved,pages,version=plan['profile'].get('version'))
        if profile!=plan['profile']:
            raise ValueError('Expected current image transcription profile')
    if pages != plan['pages']:
        raise ValueError('Extraction input differs from retained source pages; do not import')
    if expected_windows(plan) != plan['windows']:
        raise ValueError('Extraction windows differ from the retained source')
    summary = validate_run(identity, root)
    if summary['missing_chunks']:
        raise ValueError('Extraction is incomplete; resume missing chunks before import')
    directory = root / identity
    report = json.loads((directory / 'validation' / (summary['report_id'] + '.json')).read_bytes())
    entries = report['entries']
    if image or printed:
        if not (directory / 'complete.json').is_file():
            raise ValueError('No completed, image-matched extraction')
        from .image_page import verify_responses
        verify_responses(plan,directory)
    if printed:
        from .printed_review import compare
        entries,held,checks = compare(pages,entries)
        report['errors'].extend(held)
        review_id = digest(canonical(checks))
    records = [evidence_record(entry) for entry in entries]
    if image or printed:
        if not records:
            raise ValueError('No image-matched entries for import')
        filename = f'entries-{review_id}.jsonl' if printed else 'entries.jsonl'
        save_immutable(directory / filename, b''.join(canonical(r)+b'\n' for r in records))
    if len({r['source_entry_key'] for r in records}) != len(records):
        raise ValueError('Duplicate headword source identity')
    _, batch = batch_for(pages[0]['source'])
    parameters = {'run_id': identity, 'report_id': summary['report_id'],
                  'profile': plan['profile'], 'settings': plan['settings'],
                  'langextract_version': plan['langextract_version'], 'extraction_code': plan['code'],
                  'importer_version': VERSION, 'importer_sha256': digest(Path(__file__).read_bytes()),
                  'raw_outputs': [{'chunk_id': w['id'], 'sha256': digest((directory / 'chunks' / w['id'] / 'raw.jsonl').read_bytes())}
                                  for w in plan['windows']],
                  'statistics': statistics(identity, root), 'review_status': 'pending'}
    if printed:
        parameters['printed_review'] = {'sha256':review_id,'checks':checks,'review_status':'ai_unreviewed'}
    if plan.get('recovery'):
        parameters['recovery']=plan['recovery']
    # JSONB object keys are strings, including codepoint offsets in reviews.
    # Keep the original canonical digest and compare the JSON representation.
    # Replay a published pre-region snapshot only if changing the importer
    # fingerprint alone reproduces its exact import ID. The DB independently
    # verifies the full provenance and rechecks the public details under lock.
    earlier = [dict(parameters, importer_sha256=sha)
               for sha in (PRE_REGION_IMPORTER, PRE_CONTINUATION_IMPORTER)]
    published_ids = {digest(canonical(p)): p for p in earlier}
    for path in (directory/'publication').glob('*.json'):
        release=json.loads(path.read_bytes())
        if (release.get('database_written') and release.get('status')=='published'
                and release.get('run_id')==identity and release.get('import_id') in published_ids
                and digest(canonical(release))==path.stem):
            parameters=published_ids[release['import_id']]
            break
    encoded = canonical(parameters)
    return {'id': digest(encoded), 'parameters': json.loads(encoded), 'pages': pages,
            'batch': batch, 'records': records, 'errors': report['errors'], 'uncovered': report['uncovered']}


def original_ranges(record):
    for span in record['source_segments']:
        for original in span.get('ocr_ranges', [span]):
            yield {**span, **original}


def disjoint_image_slots(record, span, prior, other):
    """Character offsets from different image transcriptions are not comparable."""
    a,b=(r.get('image_reference',{}) for r in (record,prior))
    if (span.get('page_id')==other.get('page_id') or 'ocr_ranges' in span or 'ocr_ranges' in other
            or any(not a.get(k) or a[k]!=b.get(k) for k in ('image_sha256','ocr_sha256'))
            or not a.get('ocr_boxes') or not b.get('ocr_boxes')
            or not set(a['ocr_boxes']).isdisjoint(b['ocr_boxes'])):
        return False
    regions=[s.get('image_region') for s in (span,other)]
    if not all(r and len(r)==4 and min(r[2:])>0 for r in regions):
        return False
    (x,y,w,h),(u,v,m,n)=regions
    return x+w<=u or u+m<=x or y+h<=v or v+n<=y


def separate_conflicts(records, previous):
    """Keep changed/overlapping re-extractions pending, including moved heads."""
    by_key = {p['source_entry_key']: p for p in previous}
    by_page = defaultdict(list)
    for record in previous:
        for span in original_ranges(record):
            by_page[(span['source_id'], span['page'])].append((span, record['source_entry_key']))
    additions = []; unchanged = []; errors = []
    for record in records:
        prior = by_key.get(record['source_entry_key'])
        if prior and prior['record_sha256'] == record['record_sha256']:
            unchanged.append(record['source_entry_key']); continue
        overlaps = set()
        for span in original_ranges(record):
            for other, key in by_page[(span['source_id'], span['page'])]:
                # A later transcription may shift a whole heading beyond its
                # previous interval. Keep the same physical slot quarantined.
                if (record.get('image_reference') and by_key[key].get('image_reference')
                        and span.get('image_region') and span['image_region']==other.get('image_region')):
                    overlaps.add(key)
                elif span['char_start'] < other['char_end'] and other['char_start'] < span['char_end']:
                    if not disjoint_image_slots(record,span,by_key[key],other):
                        overlaps.add(key)
        if prior or overlaps:
            errors.append({'reason': 'existing_canonical_conflict', 'candidate': record,
                           'existing_keys': sorted(overlaps | ({prior['source_entry_key']} if prior else set()))})
        else:
            additions.append(record)
    return additions, unchanged, errors


def snapshot_conflicts(snapshot, existing):
    """Retain a pinned, unpublished prefix as evidence alongside its full reading."""
    records = snapshot['records']
    result = separate_conflicts(records, [r['payload'] for r in existing])
    errors = result[2]
    if len(records) == len(errors) == 1 and len(errors[0]['existing_keys']) == 1:
        pages = snapshot['pages']
        if len(pages) == 2 and pages[0]['source_id'] == '992954' and pages[0].get('lineage', {}).get('joined'):
            from .genkai_continuation import completes_held_prefix
            key, = errors[0]['existing_keys']
            prior, = [r for r in existing if r['payload']['source_entry_key'] == key]
            if (prior['lexeme_status'] != 'withdrawn' and prior['review_status'] == 'pending'
                    and completes_held_prefix(records[0], prior['payload'], pages)):
                return records, [], []
    return result


def stage_pages(conn, snapshot):
    """Persist the exact input pages, rejecting conflicting earlier raw text."""
    source = snapshot['pages'][0]['source']; batch = snapshot['batch']
    asset = conn.execute('''INSERT INTO ingest.source_assets
      (provider,external_id,edition_label,manifest,rights_status,rights_checked_at,rights_checked_by,sha256,acquired_at)
      VALUES('ndl',%s,%s,%s,'approved',%s,%s,%s,%s)
      ON CONFLICT(provider,external_id,edition_label,sha256) DO UPDATE SET manifest=EXCLUDED.manifest RETURNING id''',
      (source['external_id'], source['edition_label'], Jsonb(source), source['rights_review']['checked_at'],
       source['rights_review']['reviewer'], batch['files']['fulltext.json']['sha256'],
       batch['files']['fulltext.json']['acquired_at'])).fetchone()['id']
    conn.execute('CREATE TEMP TABLE lx_pages(asset_id bigint,provider_page_key text,seq int,raw_text text,layout_json jsonb,canvas_id text) ON COMMIT DROP')
    with conn.cursor().copy('COPY lx_pages FROM STDIN') as copy:
        for p in snapshot['pages']:
            copy.write_row((asset, p['id'], p['page'], p['raw_text'],
                            Jsonb({'input_sha256': p['input_sha256'], 'batch_id': p['batch_id'],
                                   **{k:p[k] for k in ('lineage','printed_layout') if k in p}}), p['iiif_canvas_id']))
    if conn.execute('''SELECT 1 FROM lx_pages s JOIN ingest.pages p USING(asset_id,provider_page_key)
      WHERE p.raw_text<>s.raw_text OR p.canvas_id IS DISTINCT FROM s.canvas_id LIMIT 1''').fetchone():
        raise ValueError('Existing raw page conflicts with extraction input')
    conn.execute('''INSERT INTO ingest.pages(asset_id,provider_page_key,seq,raw_text,layout_json,canvas_id)
      SELECT * FROM lx_pages ON CONFLICT(asset_id,provider_page_key) DO NOTHING''')
    return asset


def stage_edition(conn, asset, source):
    key = 'ndl:' + source['external_id'] + ':' + source['edition_label']
    work = conn.execute('''INSERT INTO dict.works(title,author,source_key) VALUES(%s,%s,%s)
      ON CONFLICT(source_key) DO UPDATE SET title=EXCLUDED.title RETURNING id''',
      (source['title'], source.get('author'), key)).fetchone()['id']
    return conn.execute('''INSERT INTO dict.editions(work_id,asset_id,provider,external_id,edition_label,rights,source_url,catalog_url,iiif_manifest_url)
      VALUES(%s,%s,'ndl',%s,%s,%s,%s,%s,%s)
      ON CONFLICT(provider,external_id,edition_label) DO UPDATE SET asset_id=EXCLUDED.asset_id RETURNING id''',
      (work, asset, source['external_id'], source['edition_label'],
       Jsonb({'label': source['rights'], 'url': source['rights_url']}), source['source_url'],
       source['catalog_url'], source['iiif_manifest_url'])).fetchone()['id']


def insert_drafts(conn, records, identity, edition, asset):
    """COPY new canonical facts; each list item and citation stays separate."""
    conn.execute('CREATE TEMP TABLE lx_entries(key text,stable_key text,headword text,reading text,pos text,raw_text text) ON COMMIT DROP')
    conn.execute('CREATE TEMP TABLE lx_fields(key text,kind text,ordinal int,text text,page_key text,start_pos int,end_pos int,quote text,canvas text,url text,bbox jsonb) ON COMMIT DROP')
    with conn.cursor().copy('COPY lx_entries FROM STDIN') as copy:
        for r in records:
            fields = r['fields']
            reading = next(iter(fields.get('reading', []) or fields.get('historical_reading', [])), {}).get('text')
            pos = next(iter(fields.get('part_of_speech', [])), {}).get('text')
            copy.write_row((r['source_entry_key'], r['source_entry_key'], fields['headword'][0]['text'], reading, pos, r['raw_text']))
    with conn.cursor().copy('COPY lx_fields FROM STDIN') as copy:
        for r in records:
            fields = {**r['fields'], 'entry': [{'text': r['raw_text'], 'source_segments': r['source_segments']}]}
            for name, values in fields.items():
                for ordinal, value in enumerate(values, 1):
                    for span in value['source_segments']:
                        copy.write_row((r['source_entry_key'], name, ordinal, value['text'], span['page_id'], span['char_start'],
                                        span['char_end'], span['raw_text'], span['iiif_canvas_id'], span['source_url'],
                                        Jsonb(span['image_region']) if span.get('image_region') else None))
    conn.execute('''INSERT INTO dict.lexemes(stable_key,headword,reading,part_of_speech)
      SELECT stable_key,headword,reading,pos FROM lx_entries''')
    conn.execute('''INSERT INTO dict.source_entries(edition_id,lexeme_id,source_entry_key,headword_original,reading_original,original_text,ocr_status,candidate_id)
      SELECT %s,l.id,s.key,s.headword,s.reading,s.raw_text,'uncorrected',c.id FROM lx_entries s
      JOIN dict.lexemes l USING(stable_key) JOIN ingest.candidates c ON c.run_id=%s AND c.source_entry_key=s.key''', (edition, identity))
    conn.execute('''INSERT INTO dict.forms(lexeme_id,form_original,form_nfc,form_type,source_entry_id)
      SELECT DISTINCT e.lexeme_id,f.text,normalize(f.text,NFC),
      CASE f.kind WHEN 'headword' THEN 'headword' WHEN 'variants' THEN 'variant' ELSE 'historical_kana' END,e.id
      FROM lx_fields f JOIN dict.source_entries e ON e.edition_id=%s AND e.source_entry_key=f.key
      WHERE f.kind IN ('headword','reading','historical_reading','variants','kunyomi','onyomi') ON CONFLICT DO NOTHING''', (edition,))
    conn.execute('''INSERT INTO dict.source_senses(source_entry_id,ordinal,definition_original)
      SELECT DISTINCT e.id,f.ordinal,f.text FROM lx_fields f
      JOIN dict.source_entries e ON e.edition_id=%s AND e.source_entry_key=f.key WHERE f.kind='definition' ''', (edition,))
    conn.execute('''INSERT INTO dict.citations(edition_id,page_id,span_start,span_end,quote,quote_sha256,canvas_id,source_url,bbox)
      SELECT DISTINCT %s,p.id,f.start_pos,f.end_pos,f.quote,encode(sha256(convert_to(f.quote,'UTF8')),'hex'),f.canvas,f.url,f.bbox
      FROM lx_fields f JOIN ingest.pages p ON p.asset_id=%s AND p.provider_page_key=f.page_key
      ON CONFLICT(edition_id,page_id,span_start,span_end) DO NOTHING''', (edition, asset))
    # A cross-page example has one canonical example and retains all its spans
    # in the candidate; its first citation is the navigation entry point.
    conn.execute('''INSERT INTO dict.examples(lexeme_id,quote,citation_id)
      SELECT DISTINCT ON (f.key,f.ordinal) e.lexeme_id,f.text,c.id FROM lx_fields f
      JOIN dict.source_entries e ON e.edition_id=%s AND e.source_entry_key=f.key
      JOIN ingest.pages p ON p.asset_id=%s AND p.provider_page_key=f.page_key
      JOIN dict.citations c ON c.edition_id=e.edition_id AND c.page_id=p.id AND c.span_start=f.start_pos AND c.span_end=f.end_pos
      WHERE f.kind='examples' ORDER BY f.key,f.ordinal,p.seq,f.start_pos''', (edition, asset))


def stage_import(snapshot):
    """One transaction covers run, pending evidence, exceptions and new drafts."""
    identity = snapshot['id']; source = snapshot['pages'][0]['source']
    with connect() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        previous = conn.execute('SELECT parameters FROM ingest.extraction_runs WHERE id=%s', (identity,)).fetchone()
        if previous:
            if previous['parameters']['provenance'] != snapshot['parameters']:
                raise ValueError('Import snapshot identity conflict')
            return {**previous['parameters']['result'], 'replayed': True}
        asset = stage_pages(conn, snapshot); edition = stage_edition(conn, asset, source)
        existing = conn.execute('''SELECT c.payload,c.review_status,l.status AS lexeme_status
          FROM dict.source_entries e JOIN ingest.candidates c ON c.id=e.candidate_id
          JOIN dict.lexemes l ON l.id=e.lexeme_id
          WHERE e.edition_id=%s AND e.source_entry_key LIKE 'lx:%%' ''', (edition,)).fetchall()
        additions, unchanged, conflicts = snapshot_conflicts(snapshot, existing)
        result = {'import_id': identity, 'run_id': snapshot['parameters']['run_id'], 'status': 'canonical_drafts',
                  'canonical_added': len(additions), 'canonical_unchanged': len(unchanged), 'canonical_conflicts': len(conflicts),
                  'validation_errors': len(snapshot['errors']), 'uncovered_spans': len(snapshot['uncovered']),
                  'review_status': 'pending', 'published': False, 'replayed': False}
        conn.execute('''INSERT INTO ingest.extraction_runs(id,asset_id,parser_version,schema_version,parameters,state)
          VALUES(%s,%s,%s,3,%s,'validated')''',
          (identity, asset, VERSION, Jsonb({'provenance': snapshot['parameters'], 'result': result})))
        with conn.cursor().copy('COPY ingest.candidates(run_id,source_entry_key,payload,payload_hash) FROM STDIN') as copy:
            for r in snapshot['records']:
                copy.write_row((identity, r['source_entry_key'], Jsonb(r), digest(canonical(r))))
        with conn.cursor().copy('COPY ingest.extraction_errors(run_id,ordinal,reason,payload) FROM STDIN') as copy:
            for i, error in enumerate(snapshot['errors'] + conflicts + snapshot['uncovered'], 1):
                copy.write_row((identity, i, error['reason'], Jsonb(error)))
        insert_drafts(conn, additions, identity, edition, asset)
    return result


def import_run(identity, dry_run=False, root=ROOT, publish=False, expect_preview=None):
    if expect_preview is not None and (not publish or dry_run):
        raise ValueError('--expect-preview requires --publish without --dry-run')
    # Validate the ID before creating the lock directory.
    read_run(identity, root)
    with run_lock(root / identity):
        snapshot = prepare_import(identity, root)
        if publish:
            from .publication import publish_snapshot
            if not dry_run: stage_import(snapshot)
            result = publish_snapshot(snapshot, dry_run=dry_run, expect_preview=expect_preview)
            report = root / identity / 'publication' / (digest(canonical(result)) + '.json')
            save_immutable(report, canonical(result))
            return {**result, 'report_path': str(report)}
        if dry_run:
            return {'import_id': snapshot['id'], 'run_id': identity, 'status': 'import_planned_only',
                    'entries': len(snapshot['records']), 'errors': len(snapshot['errors']),
                    'uncovered_spans': len(snapshot['uncovered']), 'database_written': False, 'model_called': False}
        return stage_import(snapshot)
