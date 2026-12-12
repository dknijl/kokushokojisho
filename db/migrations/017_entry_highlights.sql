SET ROLE kokusho_owner;
DROP FUNCTION api.search_entries(text,text,integer,integer);
CREATE FUNCTION api.search_entries(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50, page_offset integer DEFAULT 0)
RETURNS TABLE(id text, headword text, reading text, part_of_speech text, summary text, source_count integer, exact_rank integer, score double precision, headword_highlights jsonb, reading_highlights jsonb, summary_highlights jsonb)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text;
BEGIN
  v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
  RETURN QUERY SELECT d.lexeme_id::text,d.headword,d.reading,d.part_of_speech,d.summary,d.source_count,
    CASE WHEN d.headword=btrim(q) THEN 2 WHEN d.reading=btrim(q) OR btrim(q)=ANY(d.forms) THEN 1 ELSE 0 END,
    public.pgroonga_score(d.tableoid,d.ctid),
    published.match_positions(d.headword,q,query_mode,'published.entry_documents_pgroonga_idx'),
    published.match_positions(coalesce(d.reading,''),q,query_mode,'published.entry_documents_pgroonga_idx'),
    published.match_positions(d.summary,q,query_mode,'published.entry_documents_pgroonga_idx')
  FROM published.entry_documents d
  WHERE d.search_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx')
  ORDER BY 7 DESC,8 DESC,d.sort_key COLLATE "C",d.lexeme_id
  LIMIT page_size+1 OFFSET page_offset;
END $$;
DROP FUNCTION api.get_entry(text);
CREATE FUNCTION api.get_entry(entry_id text,q text DEFAULT '',query_mode text DEFAULT 'literal') RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE result jsonb;
BEGIN
 IF entry_id IS NULL OR entry_id !~ '^[1-9][0-9]{0,18}$' OR entry_id::numeric>9223372036854775807 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='invalid entry_id'; END IF;
 SELECT detail INTO result FROM published.entry_details WHERE lexeme_id=entry_id::bigint;
 IF result IS NULL OR q='' THEN RETURN result; END IF;
 RETURN result||jsonb_build_object('senses',(SELECT jsonb_agg(s||jsonb_build_object(
 'original_highlights',published.match_positions(s->>'definition_original',q,query_mode,'published.entry_documents_pgroonga_idx'),
 'modern_highlights',published.match_positions(s->>'definition_modern',q,query_mode,'published.entry_documents_pgroonga_idx')) ORDER BY n)
 FROM jsonb_array_elements(result->'senses') WITH ORDINALITY t(s,n)));
END $$;
GRANT EXECUTE ON FUNCTION api.search_entries(text,text,integer,integer),api.get_entry(text,text,text) TO kokusho_anon;
RESET ROLE;
NOTIFY pgrst,'reload schema';
