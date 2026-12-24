"""Stage grouped WLSP records with exact source spans, then publish the validated run."""
from psycopg.types.json import Jsonb

from .database import connect
from .ninjal_publication import publish_documents
from .storage import canonical, digest
from .wlsp import (AUTHOR, CHANGES, CREDIT, LICENSE, PARSER, REPO, SOURCE_ID, TITLE, URL,
                   entries, public_entry)


def stage(conn, lock, text, report):
    identity = report['artifact_id']
    prior = conn.execute('SELECT parameters FROM ingest.extraction_runs WHERE id=%s',
                         (identity,)).fetchone()
    if prior:
        if prior['parameters'] != report:
            raise ValueError('WLSP run conflict')
        return
    asset = conn.execute("""
        INSERT INTO ingest.source_assets(provider,external_id,edition_label,manifest,
            rights_status,rights_checked_at,rights_checked_by,sha256,acquired_at)
        VALUES ('ninjal','wlsp',%s,%s,'approved',now(),'NINJAL WLSP CC BY-NC-SA 3.0',%s,now())
        RETURNING id""", (lock['version'], Jsonb(lock), digest(canonical(lock)))).fetchone()['id']
    page = conn.execute("""INSERT INTO ingest.pages(asset_id,provider_page_key,seq,raw_text,layout_json)
        VALUES (%s,'bunruidb.txt',1,%s,%s) RETURNING id""",
        (asset, text, Jsonb(lock['files']))).fetchone()['id']
    conn.execute("""INSERT INTO ingest.extraction_runs(id,asset_id,parser_version,schema_version,parameters,state)
        VALUES (%s,%s,%s,2,%s,'validated')""", (identity, asset, PARSER, Jsonb(report)))
    work = conn.execute("""INSERT INTO dict.works(title,author,source_key)
        VALUES (%s,%s,'ninjal:wlsp') RETURNING id""", (TITLE, AUTHOR)).fetchone()['id']
    edition = conn.execute("""
        INSERT INTO dict.editions(work_id,asset_id,provider,external_id,edition_label,rights,source_url,catalog_url)
        VALUES (%s,%s,'ninjal','wlsp',%s,%s,%s,%s) RETURNING id""",
        (work, asset, lock['version'], Jsonb(LICENSE), REPO, URL)).fetchone()['id']
    with conn.cursor().copy('COPY ingest.candidates(run_id,source_entry_key,payload,payload_hash) FROM STDIN') as copy:
        for e in entries(text):
            copy.write_row((identity, e['key'], Jsonb(e), digest(canonical(e))))
    conn.execute("""CREATE TEMP TABLE wlsp_rows AS
        SELECT id AS candidate,source_entry_key AS key,'ninjal:'||source_entry_key AS stable_key,
               payload->>'headword' AS word,payload->>'reading' AS reading,payload->>'heading' AS heading,
               payload->>'raw' AS raw,payload->'forms' AS forms,(payload->>'start')::int AS lo,
               (payload->>'end')::int AS hi,payload->>'line' AS line
        FROM ingest.candidates WHERE run_id=%s""", (identity,))
    conn.execute("""INSERT INTO dict.lexemes(stable_key,headword,reading)
        SELECT stable_key,word,reading FROM wlsp_rows""")
    count = conn.execute("""INSERT INTO dict.source_entries(edition_id,lexeme_id,source_entry_key,
        headword_original,reading_original,original_text,ocr_status,candidate_id)
        SELECT %s,l.id,r.key,r.heading,r.reading,r.raw,'not_applicable',candidate
        FROM wlsp_rows r JOIN dict.lexemes l USING(stable_key)""", (edition,)).rowcount
    if count != report['entries']:
        raise ValueError('Incomplete WLSP staging')
    conn.execute("""INSERT INTO dict.forms(lexeme_id,form_original,form_nfc,form_type,source_entry_id)
        SELECT e.lexeme_id,f.key,normalize(f.key,NFC),f.value,e.id FROM wlsp_rows r
        JOIN dict.source_entries e ON e.candidate_id=r.candidate
        CROSS JOIN LATERAL jsonb_each_text(r.forms) f""")
    conn.execute("""INSERT INTO dict.citations(edition_id,page_id,span_start,span_end,quote,quote_sha256,source_url)
        SELECT %s,%s,lo,hi,raw,encode(sha256(convert_to(raw,'UTF8')),'hex'),%s||line FROM wlsp_rows""",
        (edition, page, f"{REPO}/blob/{lock['commit']}/bunruidb.txt#L"))


def import_wlsp(lock, text, report, publish=False):
    with connect() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        stage(conn, lock, text, report)
    if publish:
        source = dict(id=SOURCE_ID, title=TITLE, author=AUTHOR, edition_label='ver.'+lock['version'],
                      provider='ninjal', external_id='wlsp', source_url=REPO, catalog_url=URL,
                      iiif_manifest_url=None, rights=LICENSE, entry_count=report['entries'],
                      modern_entry_count=0, quality=None, attribution=CREDIT, dataset_url=URL,
                      transcription_version=lock['version'], processing_notice=CREDIT+'。'+CHANGES,
                      snapshot_date=lock['snapshot_date'])
        documents = (public_entry(e, lock, report['artifact_id']) for e in entries(text))
        with connect(publisher=True) as conn:
            conn.execute('SELECT pg_advisory_xact_lock(724019)')
            publish_documents(conn, report, source, documents)
    return dict(report, status='published' if publish else 'staged')
