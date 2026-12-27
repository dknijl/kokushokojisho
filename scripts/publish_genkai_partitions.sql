BEGIN;
SET LOCAL lock_timeout='8s';
SET LOCAL statement_timeout='90s';
SELECT pg_advisory_xact_lock(724019);
CREATE TEMP TABLE arcs (LIKE published.entry_redirects INCLUDING CONSTRAINTS) ON COMMIT DROP;
CREATE TEMP TABLE batch (data jsonb) ON COMMIT DROP;
COPY batch FROM STDIN CSV;
-- payload
\.
INSERT INTO arcs SELECT x.* FROM batch CROSS JOIN LATERAL
 jsonb_populate_record(NULL::published.entry_redirects,data->'arc') x WHERE data ? 'arc';
CREATE TEMP TABLE targets ON COMMIT DROP AS
 SELECT (data#>>'{after,id}')::bigint AS id, data->'before' AS prior, data->'after' AS final
 FROM batch WHERE data ? 'after';
ALTER TABLE targets ADD PRIMARY KEY(id);
CREATE TEMP TABLE baseline ON COMMIT DROP AS
 SELECT (SELECT count(*) FROM published.entry_details) AS total,
 (SELECT count(*) FROM published.entry_rank WHERE sources ? '992954') AS genkai,
 (SELECT count(*) FROM published.entry_details
  WHERE detail#>>'{headword_index,entry_id}' IS NOT NULL AND detail->'senses'<>'[]') AS indexed;
CREATE FUNCTION pg_temp.forms_for(k bigint) RETURNS jsonb LANGUAGE sql STABLE AS $$
 SELECT coalesce(jsonb_agg(to_jsonb(f) ORDER BY surface,form_type,conjugation NULLS FIRST),'[]')
 FROM published.lookup_forms f WHERE lexeme_id=k
$$;
DO $$
BEGIN
 IF current_database()<>'kokusho' OR NOT EXISTS(SELECT FROM baseline WHERE total=:total AND indexed=:indexed
 AND genkai=(SELECT (detail->>'entry_count')::int FROM published.sources WHERE id=992954))
 OR (SELECT count(*) FROM published.entry_rank WHERE sources ? '3439535')<>:setsuyo
 OR (SELECT count(*) FROM arcs)<>:groups OR (SELECT count(*) FROM targets)<>:targets
 THEN RAISE EXCEPTION 'Unexpected public baseline'; END IF;
 IF EXISTS(SELECT FROM batch b LEFT JOIN published.ocr_pages p ON p.source_id=b.data->>'source_id' AND p.page=(b.data->>'page')::int
 WHERE b.data ? 'page' AND (md5(p.raw_text) IS DISTINCT FROM b.data->>'sha'
 OR p.canvas_id IS DISTINCT FROM b.data->>'canvas_id' OR p.source_url IS DISTINCT FROM b.data->>'source_url'))
 THEN RAISE EXCEPTION 'Source page changed'; END IF;
 IF EXISTS(SELECT FROM arcs a LEFT JOIN published.entry_details d ON d.lexeme_id=a.previous_id
 LEFT JOIN published.entry_documents e USING(lexeme_id)
 WHERE d.detail IS DISTINCT FROM a.previous_detail OR to_jsonb(e) IS DISTINCT FROM a.previous_document
 OR pg_temp.forms_for(a.previous_id)<>a.previous_forms OR d.detail ? 'headword_index'
 OR EXISTS(SELECT FROM published.example_documents WHERE lexeme_id=a.previous_id)
 OR EXISTS(SELECT FROM published.entry_redirects WHERE previous_id IN (a.previous_id,a.current_id) OR current_id=a.previous_id))
 THEN RAISE EXCEPTION 'Legacy row or dependency changed'; END IF;
 IF EXISTS(SELECT FROM targets t LEFT JOIN published.entry_details d ON d.lexeme_id=t.id
 LEFT JOIN published.entry_documents e USING(lexeme_id)
 WHERE (t.prior IS NULL AND (d.lexeme_id IS NOT NULL OR EXISTS(SELECT FROM published.entry_redirects WHERE previous_id=t.id)))
 OR (t.prior IS NOT NULL AND (d.detail IS DISTINCT FROM t.prior->'detail' OR to_jsonb(e) IS DISTINCT FROM t.prior->'document'
 OR pg_temp.forms_for(t.id)<>t.prior->'forms' OR EXISTS(SELECT FROM published.example_documents WHERE lexeme_id=t.id))))
 THEN RAISE EXCEPTION 'Indexed row changed'; END IF;
END $$;
INSERT INTO published.entry_documents SELECT (jsonb_populate_record(NULL::published.entry_documents,t.final->'document')).*
 FROM targets t WHERE t.prior IS NULL;
INSERT INTO published.entry_details SELECT id,final->'detail' FROM targets WHERE prior IS NULL;
UPDATE published.entry_documents e SET forms=x.forms,summary=x.summary,search_text=x.search_text
 FROM targets t CROSS JOIN LATERAL jsonb_populate_record(NULL::published.entry_documents,t.final->'document') x
 WHERE e.lexeme_id=t.id AND t.prior<>t.final;
UPDATE published.entry_details d SET detail=t.final->'detail' FROM targets t WHERE d.lexeme_id=t.id AND t.prior<>t.final;
INSERT INTO published.lookup_forms SELECT x.* FROM targets t
 CROSS JOIN LATERAL jsonb_populate_recordset(NULL::published.lookup_forms,t.final->'forms') x
 WHERE t.prior IS DISTINCT FROM t.final AND NOT EXISTS(SELECT FROM published.lookup_forms f WHERE f.lexeme_id=x.lexeme_id
 AND f.surface=x.surface AND f.form_type=x.form_type AND f.conjugation IS NOT DISTINCT FROM x.conjugation);
INSERT INTO published.entry_redirects SELECT * FROM arcs;
DELETE FROM published.entry_documents e USING arcs a WHERE e.lexeme_id=a.previous_id;
UPDATE published.sources SET detail=jsonb_set(detail,'{entry_count}',to_jsonb((detail->>'entry_count')::int-:groups))
 WHERE id=992954 AND :groups>0;
UPDATE published.sources SET detail=jsonb_set(detail,'{entry_count}',to_jsonb((detail->>'entry_count')::int+:inserted))
 WHERE id=3439535 AND :inserted>0;
UPDATE published.release_info SET detail=detail||jsonb_build_object('entry_count',(SELECT count(*) FROM published.entry_details),
 'sense_count',CASE WHEN to_regclass('published.editorial_single_sense') IS NOT NULL
                            AND to_regclass('published.editorial_multiple_senses') IS NOT NULL THEN
            (SELECT count(*) FROM published.entry_details WHERE jsonb_array_length(detail->'senses')=1)
            + coalesce((SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details
                        WHERE jsonb_array_length(detail->'senses')>1),0)
        ELSE (SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details) END) WHERE singleton;
-- verify
DO $$
BEGIN
 IF (SELECT count(*) FROM published.entry_details)<>:total-:groups+:inserted
 OR (SELECT count(*) FROM published.entry_rank WHERE sources ? '3439535')<>:setsuyo+:inserted
 OR (SELECT count(*) FROM published.entry_rank WHERE sources ? '992954')<>(SELECT (detail->>'entry_count')::int FROM published.sources WHERE id=992954)
 OR (SELECT count(*) FROM published.entry_details WHERE detail#>>'{headword_index,entry_id}' IS NOT NULL AND detail->'senses'<>'[]')<>:indexed+:additions
 THEN RAISE EXCEPTION 'Public totals mismatch'; END IF;
 IF EXISTS(SELECT FROM arcs a LEFT JOIN published.entry_redirects r USING(previous_id)
 WHERE to_jsonb(a) IS DISTINCT FROM to_jsonb(r) OR EXISTS(SELECT FROM published.entry_documents WHERE lexeme_id=a.previous_id)
 OR EXISTS(SELECT FROM published.entry_details WHERE lexeme_id=a.previous_id)
 OR EXISTS(SELECT FROM published.entry_rank WHERE lexeme_id=a.previous_id)
 OR EXISTS(SELECT FROM published.sense_documents WHERE lexeme_id=a.previous_id)
 OR pg_temp.forms_for(a.previous_id)<>'[]')
 THEN RAISE EXCEPTION 'Archive mismatch'; END IF;
 IF EXISTS(SELECT FROM targets t LEFT JOIN published.entry_documents e ON e.lexeme_id=t.id
 LEFT JOIN published.entry_details d USING(lexeme_id)
 WHERE to_jsonb(e) IS DISTINCT FROM t.final->'document' OR d.detail IS DISTINCT FROM t.final->'detail'
 OR NOT EXISTS(SELECT FROM published.entry_rank WHERE lexeme_id=t.id AND sources ? (CASE WHEN t.final->'detail' ? 'headword_index' THEN '992954' ELSE '3439535' END))
 OR pg_temp.forms_for(t.id)<>t.final->'forms'
 OR (SELECT count(*) FROM published.sense_rows(t.id,d.detail))<>(SELECT count(*) FROM published.sense_documents WHERE lexeme_id=t.id))
 THEN RAISE EXCEPTION 'Published target mismatch'; END IF;
END $$;
GRANT SELECT ON targets, arcs TO kokusho_anon;
SET LOCAL ROLE kokusho_anon;
DO $$
BEGIN
 IF EXISTS(SELECT FROM targets t WHERE api.get_entry(t.id::text) IS DISTINCT FROM t.final->'detail')
 OR EXISTS(SELECT FROM arcs a JOIN targets t ON t.id=a.current_id WHERE api.get_entry(a.previous_id::text)
 IS DISTINCT FROM (t.final->'detail'||jsonb_build_object('previous_entry_id',a.previous_id::text)))
 THEN RAISE EXCEPTION 'Anonymous detail mismatch'; END IF;
END $$;
RESET ROLE;
SELECT json_build_object('genkai_source_entries_after',(detail->>'entry_count')::int) FROM published.sources WHERE id=992954;
