SET ROLE kokusho_owner;
-- Empty normalizer carrier keeps NFKC150 semantics without NormalizerTable's
-- offset loss. No data is duplicated into this table.
CREATE TABLE published.highlight_normalizer_template(body text);
CREATE INDEX highlight_normalizer_idx ON published.highlight_normalizer_template USING pgroonga(body) WITH(normalizers='NormalizerNFKC150');
GRANT SELECT ON published.highlight_normalizer_template TO kokusho_anon;
CREATE FUNCTION published.highlight_target(body text) RETURNS text
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT translate(body,coalesce(string_agg(s.target,'' ORDER BY s.target),''),coalesce(string_agg(s.normalized,'' ORDER BY s.target),''))
 FROM (SELECT DISTINCT m[1] target FROM published.lookup_normalization n CROSS JOIN LATERAL regexp_matches(body,'['||n.targets||']','g') m) used
 JOIN public.synonyms s USING(target)
$$;
CREATE OR REPLACE FUNCTION published.match_positions(body text,q text,mode text,idx text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE prepared text; targets text; replacements text; keywords text[];
BEGIN
 IF q IS NULL OR q='' OR body IS NULL OR body='' THEN RETURN '[]'::jsonb; END IF;
 prepared:=published.prepare_query(q,mode,1,0);
 SELECT n.targets,n.replacements INTO targets,replacements FROM published.lookup_normalization n WHERE singleton;
 SELECT array_agg(translate(keyword,targets,replacements)) INTO keywords FROM unnest(public.pgroonga_query_extract_keywords(prepared)) keyword;
 RETURN coalesce(to_jsonb(public.pgroonga_match_positions_character(published.highlight_target(body),coalesce(keywords,ARRAY[]::text[]),'published.highlight_normalizer_idx'::cstring)),'[]'::jsonb);
END $$;
GRANT EXECUTE ON FUNCTION published.highlight_target(text) TO kokusho_anon;
CREATE OR REPLACE FUNCTION api.search_ocr(q text,query_mode text DEFAULT 'literal',page_size integer DEFAULT 50,page_offset integer DEFAULT 0,filter_source text DEFAULT NULL)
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
 ), snippets AS MATERIALIZED (
 SELECT h.*,substring(h.raw_text FROM greatest(1,coalesce((published.match_positions(h.raw_text,q,query_mode,'published.ocr_pages_pgroonga_idx')->0->>0)::int,0)-69) FOR 280) snippet FROM hits h)
 SELECT h.id,h.source_id,h.detail->>'title',h.detail->>'edition_label',h.page,h.snippet,h.rank,
 published.match_positions(h.snippet,q,query_mode,'published.ocr_pages_pgroonga_idx') FROM snippets h;
END $$;
RESET ROLE;
