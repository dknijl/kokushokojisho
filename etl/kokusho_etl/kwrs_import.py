"""Stage original volume files and publish only the pinned KWRS release."""
from psycopg.types.json import Jsonb

from .database import connect
from .kwrs import (CHANGES, EDITION, LICENSE, ORIGINAL, PARSER, PID, TITLE, URL,
                   VERSION, public_entry)
from .storage import canonical, digest


def stage(conn, lock, texts, entries, report, documents):
    identity = report['artifact_id']
    prior = conn.execute('SELECT parameters FROM ingest.extraction_runs WHERE id=%s',
                         (identity,)).fetchone()
    if prior:
        if prior['parameters'] != report:
            raise ValueError('KWRS run conflict')
        return
    asset = conn.execute("""
        INSERT INTO ingest.source_assets(provider,external_id,edition_label,manifest,
            rights_status,rights_checked_at,rights_checked_by,sha256,acquired_at)
        VALUES ('ninjal','kwrs',%s,%s,'approved',now(),'NINJAL KWRS CC BY 4.0',%s,now())
        RETURNING id""", (VERSION, Jsonb(lock), digest(canonical(lock)))).fetchone()['id']
    for v, text in zip(lock['volumes'], texts, strict=True):
        conn.execute("""INSERT INTO ingest.pages(asset_id,provider_page_key,seq,raw_text,layout_json)
                        VALUES (%s,%s,%s,%s,%s)""",
                     (asset, v['file'], v['volume'], text, Jsonb(v)))
    conn.execute("""INSERT INTO ingest.extraction_runs(id,asset_id,parser_version,schema_version,parameters,state)
                    VALUES (%s,%s,%s,2,%s,'validated')""", (identity, asset, PARSER, Jsonb(report)))
    work = conn.execute("""INSERT INTO dict.works(title,author,source_key)
                           VALUES (%s,'源順','ninjal:kwrs') RETURNING id""", (TITLE,)).fetchone()['id']
    edition = conn.execute("""
        INSERT INTO dict.editions(work_id,asset_id,provider,external_id,edition_label,rights,source_url,catalog_url)
        VALUES (%s,%s,'ninjal','kwrs',%s,%s,%s,%s) RETURNING id""",
        (work, asset, EDITION, Jsonb(LICENSE), ORIGINAL, URL)).fetchone()['id']
    with conn.cursor().copy('COPY ingest.candidates(run_id,source_entry_key,payload,payload_hash) FROM STDIN') as copy:
        for e in entries:
            copy.write_row((identity, e['key'], Jsonb(e), digest(canonical(e))))
    conn.execute("""CREATE TEMP TABLE kwrs_rows AS
        SELECT id AS candidate, source_entry_key AS key, 'ninjal:'||source_entry_key AS stable_key,
               payload->>'headword' AS word, payload->>'heading' AS heading, payload->>'raw' AS raw,
               payload->>'note' AS note, (payload->>'volume')::int AS volume,
               (payload->>'span_start')::int AS lo, (payload->>'span_end')::int AS hi
        FROM ingest.candidates WHERE run_id=%s""", (identity,))
    conn.execute('INSERT INTO dict.lexemes(stable_key,headword) SELECT stable_key,word FROM kwrs_rows')
    conn.execute("""INSERT INTO dict.source_entries(edition_id,lexeme_id,source_entry_key,
                       headword_original,original_text,ocr_status,candidate_id)
                    SELECT %s,l.id,r.key,r.heading,r.raw,'not_applicable',candidate
                    FROM kwrs_rows r JOIN dict.lexemes l USING(stable_key)""", (edition,))
    conn.execute("""INSERT INTO dict.source_senses(source_entry_id,ordinal,source_label,definition_original)
                    SELECT e.id,1,'注文（国語研翻字）',r.note FROM kwrs_rows r
                    JOIN dict.source_entries e ON e.candidate_id=r.candidate WHERE r.note<>''""")
    conn.execute('CREATE TEMP TABLE kwrs_forms(key text,surface text,kind text)')
    with conn.cursor().copy('COPY kwrs_forms FROM STDIN') as copy:
        for doc in documents:
            for form in doc['forms']:
                copy.write_row((doc['extraction_id'], form['text'], form['type']))
    conn.execute("""INSERT INTO dict.forms(lexeme_id,form_original,form_nfc,form_type,source_entry_id)
                    SELECT e.lexeme_id,surface,normalize(surface,NFC),kind,e.id
                    FROM kwrs_forms JOIN dict.source_entries e ON e.source_entry_key=key
                    WHERE e.edition_id=%s""", (edition,))
    count = conn.execute("""
        INSERT INTO dict.citations(edition_id,page_id,span_start,span_end,quote,quote_sha256,source_url,verified)
        SELECT %s,p.id,lo,hi,q,encode(sha256(convert_to(q,'UTF8')),'hex'),%s||p.provider_page_key,false
        FROM kwrs_rows r JOIN ingest.pages p ON p.asset_id=%s AND p.seq=r.volume
        CROSS JOIN LATERAL (SELECT coalesce(nullif(r.note,''),r.raw) AS q) t
        WHERE substr(p.raw_text,lo+1,hi-lo)=q""", (edition, URL+'txt/', asset)).rowcount
    if count != len(entries):
        raise ValueError('Unmatched KWRS transcription span')


def publish_documents(conn, report, documents):
    identity = report['artifact_id']
    if not conn.execute("SELECT 1 FROM ingest.extraction_runs WHERE id=%s AND state='validated'",
                        (identity,)).fetchone():
        raise ValueError('Stage KWRS before publishing')
    prior = conn.execute("SELECT artifact_id FROM published.provisional_releases WHERE source_id='ninjal:kwrs'").fetchone()
    if prior:
        if prior['artifact_id'] != identity:
            raise ValueError('KWRS snapshot changed. Review the new edition before publication.')
        return
    source = dict(id=PID, title=TITLE, author='源順', edition_label=EDITION, provider='ninjal',
                  external_id='kwrs', source_url=ORIGINAL, catalog_url=URL, iiif_manifest_url=None,
                  rights=LICENSE, entry_count=len(documents), modern_entry_count=0, quality=None,
                  attribution='国立国語研究所', transcription_version=VERSION, dataset_url=URL,
                  processing_notice='全20巻。各巻冒頭の目録等は配布元で省略。'+CHANGES)
    conn.execute('INSERT INTO published.sources VALUES (%s,%s)', (int(PID), Jsonb(source)))
    conn.execute('CREATE TEMP TABLE kwrs_public(id bigint PRIMARY KEY, detail jsonb, forms text[], summary text)')
    with conn.cursor().copy('COPY kwrs_public FROM STDIN') as copy:
        for d in documents:
            summary = (d['senses'][0]['definition_original'] if d['senses']
                       else d['source_transcription']['citations'][0]['edition_label'])
            copy.write_row((int(d['id']), Jsonb(d), [f['text'] for f in d['forms']], summary[:240]))
    conn.execute("""INSERT INTO published.entry_documents(lexeme_id,headword,forms,summary,search_text,sort_key,source_count)
                    SELECT id, detail->>'headword', forms, summary,
                           array_to_string(forms,chr(10))||chr(10)||(detail->>'original_text'),
                           detail->>'headword',1 FROM kwrs_public""")
    conn.execute('INSERT INTO published.entry_details SELECT id,detail FROM kwrs_public')
    conn.execute("""INSERT INTO published.lookup_forms(lexeme_id,surface,match_key,form_type,provenance)
                    SELECT id,f->>'text',published.word_key(f->>'text'),f->>'type',
                           jsonb_build_object('artifact_id',detail->>'artifact_id','source_key',detail->>'extraction_id')
                    FROM kwrs_public CROSS JOIN LATERAL jsonb_array_elements(detail->'forms') f
                    WHERE char_length(f->>'text') BETWEEN 1 AND 32""")
    conn.execute("INSERT INTO published.provisional_releases VALUES ('ninjal:kwrs',%s,%s)",
                 (identity, Jsonb(report)))
    versions = conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
    conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object(
        'version',%s::text,'published_at',now(),'entry_count',(SELECT count(*) FROM published.entry_details),
        'sense_count',(SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details),
        'sources',(SELECT jsonb_agg(id::text) FROM published.sources)) WHERE singleton""",
                 (digest(canonical(versions)),))


def import_volumes(lock, texts, entries, report, publish=False):
    documents = [public_entry(e, lock, report['artifact_id']) for e in entries]
    with connect() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        stage(conn, lock, texts, entries, report, documents)
    if publish:
        with connect(publisher=True) as conn:
            conn.execute('SELECT pg_advisory_xact_lock(724019)')
            publish_documents(conn, report, documents)
    return dict(report, status='published' if publish else 'staged')
