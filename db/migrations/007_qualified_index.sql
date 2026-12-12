SET ROLE kokusho_owner;
-- PGroonga 4.1.1 sequential lookup needs a schema-qualified index_name even
-- with schema_name set. Verified with cold backend plans, not only cached SPI.
CREATE OR REPLACE FUNCTION api.search_entries(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50, page_offset integer DEFAULT 0)
RETURNS TABLE(id text, headword text, reading text, part_of_speech text, summary text, source_count integer, exact_rank integer, score double precision)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text;
BEGIN
  v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
  RETURN QUERY SELECT d.lexeme_id::text,d.headword,d.reading,d.part_of_speech,d.summary,d.source_count,
    CASE WHEN d.headword=btrim(q) THEN 2 WHEN d.reading=btrim(q) OR btrim(q)=ANY(d.forms) THEN 1 ELSE 0 END,
    public.pgroonga_score(d.tableoid,d.ctid)
  FROM published.entry_documents d
  WHERE d.search_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx')
  ORDER BY 7 DESC,8 DESC,d.sort_key COLLATE "C",d.lexeme_id
  LIMIT page_size+1 OFFSET page_offset;
END $$;
CREATE OR REPLACE FUNCTION api.search_examples(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50, page_offset integer DEFAULT 0, entry_id text DEFAULT NULL)
RETURNS TABLE(id text, lexeme_id text, quote text, detail jsonb, score double precision)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text;
BEGIN
  v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
  IF entry_id IS NOT NULL THEN PERFORM api.get_entry(entry_id); END IF;
  RETURN QUERY SELECT d.example_id::text,d.lexeme_id::text,d.quote,d.detail,public.pgroonga_score(d.tableoid,d.ctid)
  FROM published.example_documents d
  WHERE (entry_id IS NULL OR d.lexeme_id=entry_id::bigint)
    AND d.search_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,schema_name=>'published',index_name=>'published.example_documents_pgroonga_idx')
  ORDER BY 5 DESC,d.example_id LIMIT page_size+1 OFFSET page_offset;
END $$;
RESET ROLE;
