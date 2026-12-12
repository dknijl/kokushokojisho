SET ROLE kokusho_owner;
CREATE FUNCTION published.match_positions(body text,q text,mode text,idx text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE prepared text;
BEGIN
 IF q IS NULL OR q='' THEN RETURN '[]'::jsonb; END IF;
 prepared:=published.prepare_query(q,mode,1,0);
 RETURN coalesce(to_jsonb(public.pgroonga_match_positions_character(body,public.pgroonga_query_extract_keywords(prepared),idx)),'[]'::jsonb);
END $$;
DROP FUNCTION api.search_ocr(text,text,integer,integer,text);
CREATE FUNCTION api.search_ocr(q text,query_mode text DEFAULT 'literal',page_size integer DEFAULT 50,page_offset integer DEFAULT 0,filter_source text DEFAULT NULL)
RETURNS TABLE(id text,source_id text,title text,edition_label text,page integer,excerpt text,score double precision,highlights jsonb)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text;
BEGIN
 v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
 RETURN QUERY WITH hits AS MATERIALIZED (
 SELECT p.*,s.detail,public.pgroonga_score(p.tableoid,p.ctid) rank
 FROM published.ocr_pages p JOIN published.ocr_sources s ON s.id=p.source_id
 WHERE (filter_source IS NULL OR p.source_id=filter_source)
 AND p.raw_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,index_name=>'published.ocr_pages_pgroonga_idx')
 ORDER BY rank DESC,p.source_id COLLATE "C",p.page LIMIT page_size+1 OFFSET page_offset
 ), snippets AS (
 SELECT h.*,substring(h.raw_text FROM greatest(1,coalesce((published.match_positions(h.raw_text,q,query_mode,'published.ocr_pages_pgroonga_idx')->0->>0)::int,0)-69) FOR 280) snippet FROM hits h)
 SELECT h.id,h.source_id,h.detail->>'title',h.detail->>'edition_label',h.page,h.snippet,h.rank,
 published.match_positions(h.snippet,q,query_mode,'published.ocr_pages_pgroonga_idx') FROM snippets h;
END $$;
DROP FUNCTION api.get_ocr_page(text);
CREATE FUNCTION api.get_ocr_page(page_id text,q text DEFAULT '',query_mode text DEFAULT 'literal') RETURNS jsonb
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT to_jsonb(p)||jsonb_build_object('source',s.detail,'ocr_status','uncorrected',
 'highlights',published.match_positions(p.raw_text,q,query_mode,'published.ocr_pages_pgroonga_idx'))
 FROM published.ocr_pages p JOIN published.ocr_sources s ON s.id=p.source_id WHERE p.id=page_id
$$;
GRANT EXECUTE ON FUNCTION published.match_positions(text,text,text,text),api.search_ocr(text,text,integer,integer,text),api.get_ocr_page(text,text,text) TO kokusho_anon;
RESET ROLE;
NOTIFY pgrst,'reload schema';
