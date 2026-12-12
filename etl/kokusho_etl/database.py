"""Transactional staging, reviewed canonical records, and stable identities."""
import os
import unicodedata
import psycopg
from jsonschema import ValidationError
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from .storage import canonical, digest
from .providers import check_rights
from .validation import validate_candidate


def connect(publisher=False):
    key = 'PUBLISH_DATABASE_URL' if publisher else 'DATABASE_URL'
    if not os.environ.get(key):
        raise ValueError(f'{key} is required (use the Compose ETL service)')
    return psycopg.connect(os.environ[key], row_factory=dict_row)


def stage_run(run):
    source = run['source']
    check_rights(source)
    with connect() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        existing = conn.execute('SELECT parameters FROM ingest.extraction_runs WHERE id=%s', (run['id'],)).fetchone()
        if existing:
            if existing['parameters'] != run['parameters']:
                raise ValueError('Run identity conflict')
            return
        asset = conn.execute('''INSERT INTO ingest.source_assets
          (provider,external_id,edition_label,manifest,rights_status,rights_checked_at,rights_checked_by,sha256,acquired_at)
          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
          ON CONFLICT(provider,external_id,edition_label,sha256) DO UPDATE SET manifest=EXCLUDED.manifest RETURNING id''',
          (source['provider'],source['external_id'],source['edition_label'],Jsonb(source),source['rights_status'],
           source['rights_review']['checked_at'],source['rights_review']['reviewer'],run['asset_hash'],run['acquired_at'])).fetchone()['id']
        # COPY into a temporary staging table keeps bulk loading bounded and atomic.
        conn.execute('''CREATE TEMP TABLE stage_pages(asset_id bigint,provider_page_key text,seq integer,
          raw_text text,layout_json jsonb,image_width integer,image_height integer,canvas_id text) ON COMMIT DROP''')
        with conn.cursor().copy('COPY stage_pages (asset_id,provider_page_key,seq,raw_text,layout_json,image_width,image_height,canvas_id) FROM STDIN') as copy:
            for p in run['pages']:
                copy.write_row((asset,p['page_key'],p['seq'],p['raw_text'],Jsonb(p['lines']),p['width'],p['height'],p['canvas_id']))
        conn.execute('''INSERT INTO ingest.pages(asset_id,provider_page_key,seq,raw_text,layout_json,image_width,image_height,canvas_id)
          SELECT asset_id,provider_page_key,seq,raw_text,layout_json,image_width,image_height,canvas_id FROM stage_pages
          ON CONFLICT(asset_id,provider_page_key) DO NOTHING''')
        conn.execute('''INSERT INTO ingest.extraction_runs(id,asset_id,parser_version,schema_version,parameters,state)
          VALUES(%s,%s,%s,1,%s,'extracted')''', (run['id'],asset,run['parser_version'],Jsonb(run['parameters'])))
        for candidate in run['candidates']:
            conn.execute('''INSERT INTO ingest.candidates(run_id,source_entry_key,payload,payload_hash) VALUES(%s,%s,%s,%s)''',
                         (run['id'],candidate['source_entry_key'],Jsonb(candidate),digest(canonical(candidate))))


def run_pages(conn, run_id):
    rows = conn.execute('''SELECT p.* FROM ingest.pages p JOIN ingest.extraction_runs r ON r.asset_id=p.asset_id WHERE r.id=%s''', (run_id,)).fetchall()
    return {p['provider_page_key']: {'id':p['id'],'raw_text':p['raw_text'],'width':p['image_width'],
            'height':p['image_height'],'seq':p['seq'],'canvas_id':p['canvas_id']} for p in rows}


def validate_run(run_id):
    with connect() as conn:
        pages = run_pages(conn,run_id)
        rows = conn.execute('SELECT payload FROM ingest.candidates WHERE run_id=%s', (run_id,)).fetchall()
        if not rows:
            raise ValueError('Run has no candidates')
        errors = []
        for row in rows:
            try:
                validate_candidate(row['payload'],pages)
            except (ValueError, ValidationError) as error:
                # Validation results are explicitly failures, never skipped success.
                errors.append({'key':row['payload']['source_entry_key'],'error':str(error)})
        conn.execute('UPDATE ingest.extraction_runs SET state=%s,error=%s WHERE id=%s',
                     ('failed' if errors else 'validated', str(errors) if errors else None,run_id))
    return {'run_id':run_id,'count':len(rows),'errors':errors}


def export_review(run_id):
    with connect() as conn:
        rows = conn.execute('SELECT * FROM ingest.candidates WHERE run_id=%s ORDER BY id', (run_id,)).fetchall()
    if not rows:
        raise ValueError('Run has no candidates')
    return [{'run_id':run_id,'candidate_id':str(r['id']),'expected_hash':r['payload_hash'],
             'decision':'pending','reviewer':'','reason':'','payload':r['payload']} for r in rows]


def import_review(records):
    if not records:
        raise ValueError('Review file is empty')
    with connect() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        for record in records:
            decision = record.get('decision')
            if decision not in ('approved','rejected') or not record.get('reviewer','').strip() or not record.get('reason','').strip():
                raise ValueError('Each review needs an approved/rejected decision, reviewer and reason')
            row = conn.execute('SELECT * FROM ingest.candidates WHERE id=%s AND run_id=%s FOR UPDATE',
                               (record['candidate_id'],record['run_id'])).fetchone()
            if row is None:
                raise ValueError('Unknown candidate')
            review_hash = digest(canonical(record))
            if row['review_hash'] == review_hash:
                continue
            payload = record['payload']
            new_hash = digest(canonical(payload))
            if row['payload_hash'] != record['expected_hash']:
                if row['payload_hash'] == new_hash and row['review_status'] == decision and row['reviewer'] == record['reviewer']:
                    continue  # Exact replay of an already committed review.
                raise ValueError('Stale review; export the current candidate again')
            if payload['source_entry_key'] != row['source_entry_key']:
                raise ValueError('Stable entry keys cannot be silently changed')
            pages = run_pages(conn,record['run_id'])
            validate_candidate(payload,pages,approved=decision=='approved')
            if decision=='approved':
                apply_approved(conn,row,payload,pages,record)
            elif row['review_status']=='approved':
                conn.execute("UPDATE dict.senses SET review_status='withdrawn' WHERE source_sense_id IN (SELECT ss.id FROM dict.source_senses ss JOIN dict.source_entries e ON e.id=ss.source_entry_id WHERE e.candidate_id=%s)",(row['id'],))
            conn.execute('''INSERT INTO dict.revisions(entity_type,entity_id,old_value,new_value,reason,editor)
              VALUES('candidate',%s,%s,%s,%s,%s)''', (str(row['id']),Jsonb(row['payload']),Jsonb(payload),record['reason'],record['reviewer']))
            conn.execute('''UPDATE ingest.candidates SET payload=%s,payload_hash=%s,review_status=%s,reviewer=%s,review_hash=%s,reviewed_at=now() WHERE id=%s''',
                         (Jsonb(payload),new_hash,decision,record['reviewer'],review_hash,row['id']))
            conn.execute("UPDATE ingest.extraction_runs SET state='reviewed' WHERE id=%s",(record['run_id'],))
    return len(records)


def apply_approved(conn, row, candidate, pages, review):
    asset = conn.execute('''SELECT a.* FROM ingest.source_assets a JOIN ingest.extraction_runs r ON r.asset_id=a.id WHERE r.id=%s''',(row['run_id'],)).fetchone()
    source = asset['manifest']
    check_rights(source)
    source_key = f"{source['provider']}:{source['external_id']}:{source['edition_label']}"
    work = conn.execute('''INSERT INTO dict.works(title,author,source_key) VALUES(%s,%s,%s)
      ON CONFLICT(source_key) DO UPDATE SET title=EXCLUDED.title RETURNING id''', (source['title'],source.get('author'),source_key)).fetchone()['id']
    edition = conn.execute('''INSERT INTO dict.editions(work_id,asset_id,provider,external_id,edition_label,year_from,year_to,rights,source_url,catalog_url,iiif_manifest_url)
      VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(provider,external_id,edition_label)
      DO UPDATE SET asset_id=EXCLUDED.asset_id,rights=EXCLUDED.rights RETURNING id''',
      (work,asset['id'],source['provider'],source['external_id'],source['edition_label'],source.get('publication_year_from'),source.get('publication_year_to'),
       Jsonb({'label':source['rights'],'url':source['rights_url'],'review':source['rights_review']}),source['source_url'],source['catalog_url'],source.get('iiif_manifest_url'))).fetchone()['id']
    lexeme = conn.execute('''INSERT INTO dict.lexemes(stable_key,headword,reading,part_of_speech,status)
      VALUES(%s,%s,%s,%s,'approved') ON CONFLICT(stable_key) DO UPDATE SET headword=EXCLUDED.headword,
      reading=EXCLUDED.reading,part_of_speech=EXCLUDED.part_of_speech,status='approved' RETURNING id''',
      (source_key+':'+candidate['source_entry_key'],candidate['headword_original'],candidate.get('reading_original'),candidate.get('part_of_speech'))).fetchone()['id']
    entry = conn.execute('''INSERT INTO dict.source_entries(edition_id,lexeme_id,source_entry_key,headword_original,reading_original,original_text,ocr_status,candidate_id)
      VALUES(%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(edition_id,source_entry_key) DO UPDATE SET
      original_text=EXCLUDED.original_text,headword_original=EXCLUDED.headword_original,reading_original=EXCLUDED.reading_original,
      ocr_status=EXCLUDED.ocr_status,candidate_id=EXCLUDED.candidate_id RETURNING id''',
      (edition,lexeme,candidate['source_entry_key'],candidate['headword_original'],candidate.get('reading_original'),candidate['original_text'],candidate['ocr_status'],row['id'])).fetchone()['id']
    # Existing forms are replaced only by this edition's explicitly reviewed set.
    conn.execute('DELETE FROM dict.forms WHERE source_entry_id=%s',(entry,))
    forms = [{'text':candidate['headword_original'],'type':'headword'}] + candidate['forms']
    for form in forms:
        conn.execute('''INSERT INTO dict.forms(lexeme_id,form_original,form_nfc,form_type,source_entry_id) VALUES(%s,%s,%s,%s,%s)
          ON CONFLICT(lexeme_id,form_original,form_type) DO UPDATE SET source_entry_id=EXCLUDED.source_entry_id''',
          (lexeme,form['text'],unicodedata.normalize('NFC',form['text']),form['type'],entry))
    conn.execute("UPDATE dict.senses SET review_status='withdrawn' WHERE source_sense_id IN (SELECT id FROM dict.source_senses WHERE source_entry_id=%s)",(entry,))
    for ordinal,sense in enumerate(candidate['senses'],1):
        source_sense = conn.execute('''INSERT INTO dict.source_senses(source_entry_id,ordinal,source_label,definition_original) VALUES(%s,%s,%s,%s)
          ON CONFLICT(source_entry_id,ordinal) DO UPDATE SET definition_original=EXCLUDED.definition_original,source_label=EXCLUDED.source_label RETURNING id''',
          (entry,ordinal,sense.get('source_label'),sense['definition_original'])).fetchone()['id']
        sense_id = conn.execute('''INSERT INTO dict.senses(lexeme_id,source_sense_id,definition_modern,ordinal,review_status,reviewer)
          VALUES(%s,%s,%s,%s,'approved',%s) ON CONFLICT(source_sense_id) DO UPDATE SET definition_modern=EXCLUDED.definition_modern,
          review_status='approved',reviewer=EXCLUDED.reviewer,version=dict.senses.version+1 RETURNING id''',
          (lexeme,source_sense,sense['definition_modern'],ordinal,review['reviewer'])).fetchone()['id']
        conn.execute('DELETE FROM dict.sense_evidence WHERE sense_id=%s',(sense_id,))
        for span in sense['evidence']:
            p = pages[span['page_key']]
            citation = conn.execute('''INSERT INTO dict.citations(edition_id,page_id,span_start,span_end,quote,quote_sha256,bbox,canvas_id,source_url,verified)
              VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,true) ON CONFLICT(edition_id,page_id,span_start,span_end)
              DO UPDATE SET verified=true RETURNING id''',
              (edition,p['id'],span['start'],span['end'],span['quote'],digest(span['quote'].encode()),Jsonb(span['bbox']),p['canvas_id'],source['source_url']+'/'+str(p['seq']))).fetchone()['id']
            conn.execute('''INSERT INTO dict.sense_evidence(sense_id,source_sense_id,citation_id,relation,verified)
              VALUES(%s,%s,%s,'supports',true) ON CONFLICT DO NOTHING''',(sense_id,source_sense,citation))
