-- Match any cited source before ranking and pagination, including entries without senses.
SET ROLE kokusho_owner;
CREATE FUNCTION published.entry_source_ids(doc jsonb) RETURNS jsonb
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE SET search_path=pg_catalog AS $$
 SELECT jsonb_path_query_array(doc,'$.senses[*].citations[*].source_id')
     || jsonb_path_query_array(doc,'$.headword_index.citations[*].source_id')
     || jsonb_path_query_array(doc,'$.source_transcription.citations[*].source_id')
     || jsonb_path_query_array(doc,'$.machine_extraction.citations[*].source_id')
$$;
REVOKE ALL ON FUNCTION published.entry_source_ids(jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION published.entry_source_ids(jsonb) TO kokusho_anon,kokusho_publisher;
CREATE INDEX entry_source_ids_gin ON published.entry_details USING gin (published.entry_source_ids(detail));
DROP FUNCTION api.search_entries(text,text,integer,integer);
CREATE FUNCTION api.search_entries(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50, page_offset integer DEFAULT 0, source_ids text[] DEFAULT NULL)
RETURNS TABLE(id text, headword text, reading text, part_of_speech text, summary text, source_count integer, exact_rank integer, score double precision, headword_highlights jsonb, reading_highlights jsonb, summary_highlights jsonb)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text;
BEGIN
  v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
  IF source_ids IS NOT NULL AND (cardinality(source_ids) NOT BETWEEN 1 AND 100
     OR array_ndims(source_ids) <> 1 OR EXISTS (
       SELECT 1 FROM unnest(source_ids) s WHERE s IS NULL OR s !~ '^[0-9]{1,19}$')) THEN
    RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='invalid source_ids';
  END IF;
  RETURN QUERY SELECT d.lexeme_id::text,d.headword,d.reading,d.part_of_speech,d.summary,d.source_count,
    CASE WHEN d.headword=btrim(q) THEN 2 WHEN d.reading=btrim(q) OR btrim(q)=ANY(d.forms) THEN 1 ELSE 0 END,
    public.pgroonga_score(d.tableoid,d.ctid),
    published.match_positions(d.headword,q,query_mode,'published.entry_documents_pgroonga_idx'),
    published.match_positions(coalesce(d.reading,''),q,query_mode,'published.entry_documents_pgroonga_idx'),
    published.match_positions(d.summary,q,query_mode,'published.entry_documents_pgroonga_idx')
  FROM published.entry_documents d LEFT JOIN published.entry_details e USING(lexeme_id)
  WHERE d.search_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx')
    AND (source_ids IS NULL OR published.entry_source_ids(e.detail) ?| source_ids)
  ORDER BY (d.headword=btrim(q) OR coalesce(d.reading=btrim(q),false) OR btrim(q)=ANY(d.forms)) DESC,
    (coalesce(e.detail->'senses'->0->>'definition_modern','')<>'') DESC,7 DESC,8 DESC,d.sort_key COLLATE "C",d.lexeme_id
  LIMIT page_size+1 OFFSET page_offset;
END $$;
REVOKE ALL ON FUNCTION api.search_entries(text,text,integer,integer,text[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION api.search_entries(text,text,integer,integer,text[]) TO kokusho_anon;
RESET ROLE;
NOTIFY pgrst,'reload schema';
