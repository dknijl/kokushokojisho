"""Shared publication of NINJAL datasets with source_transcription citations."""
from psycopg.types.json import Jsonb

from .storage import canonical, digest


def publish_documents(conn, report, source, documents):
    dataset = "ninjal:" + source["external_id"]
    identity = report['artifact_id']
    if not conn.execute("SELECT 1 FROM ingest.extraction_runs WHERE id=%s AND state='validated'",
                        (identity,)).fetchone():
        raise ValueError('Stage the dataset before publishing')
    prior = conn.execute("SELECT artifact_id FROM published.provisional_releases WHERE source_id=%s",
                         (dataset,)).fetchone()
    if prior:
        if prior['artifact_id'] != identity:
            raise ValueError('NINJAL snapshot changed. Review the new edition before publication.')
        return
    conn.execute('INSERT INTO published.sources VALUES (%s,%s)', (int(source['id']), Jsonb(source)))
    conn.execute('CREATE TEMP TABLE ninjal_public(id bigint PRIMARY KEY, detail jsonb, forms text[], summary text)')
    count = 0
    with conn.cursor().copy('COPY ninjal_public FROM STDIN') as copy:
        for d in documents:
            count += 1
            summary = (d['senses'][0]['definition_original'] if d['senses']
                       else d['source_transcription']['citations'][0]['edition_label'])
            if source['external_id'] == 'wlsp':
                summary = '分類語彙表 · ' + summary
            copy.write_row((int(d['id']), Jsonb(d), [f['text'] for f in d['forms']], summary[:240]))
    if count != source['entry_count']:
        raise ValueError('Incomplete NINJAL publication')
    conn.execute("""INSERT INTO published.entry_documents(lexeme_id,headword,reading,forms,summary,search_text,sort_key,source_count)
                    SELECT id, detail->>'headword', detail->>'reading', forms, summary,
                           array_to_string(forms,chr(10))||chr(10)||
                           CASE WHEN detail#>>'{source_transcription,dataset}'='wlsp'
                                THEN detail#>>'{source_transcription,citations,0,edition_label}'
                                ELSE detail->>'original_text' END,
                           detail->>'headword',1 FROM ninjal_public""")
    conn.execute('INSERT INTO published.entry_details SELECT id,detail FROM ninjal_public')
    conn.execute("""INSERT INTO published.lookup_forms(lexeme_id,surface,match_key,form_type,provenance)
                    SELECT id,f->>'text',published.word_key(f->>'text'),f->>'type',
                           jsonb_build_object('artifact_id',detail->>'artifact_id','source_key',detail->>'extraction_id')
                    FROM ninjal_public CROSS JOIN LATERAL jsonb_array_elements(detail->'forms') f
                    WHERE char_length(f->>'text') BETWEEN 1 AND 32""")
    conn.execute("INSERT INTO published.provisional_releases VALUES (%s,%s,%s)",
                 (dataset, identity, Jsonb(report)))
    versions = conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
    conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object(
        'version',%s::text,'published_at',now(),'entry_count',(SELECT count(*) FROM published.entry_details),
        'sense_count',(SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details),
        'sources',(SELECT jsonb_agg(id::text) FROM published.sources)) WHERE singleton""",
                 (digest(canonical(versions)),))
