-- A lemma may have thousands of forms. Choose an example only for the
-- returned page, so ranking and pagination still use the indexed document.
SET ROLE kokusho_owner;
CREATE FUNCTION published.unidic_excerpt(u jsonb, q text, query_mode text) RETURNS text
LANGUAGE sql STABLE STRICT SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH terms AS MATERIALIZED (
   SELECT array_prepend(btrim(q),published.search_variants(q)) AS words,
          CASE WHEN query_mode='query' THEN regexp_split_to_array(btrim(q),'[[:space:]]+')
               ELSE ARRAY[btrim(q)] END AS parts
 ), forms AS (
   SELECT v, gnum, vnum, concat_ws(' · ',nullif(v->>4,''),nullif(v->>5,''),
              CASE WHEN v->>6 <> v->>5 THEN nullif(v->>6,'') END,
              CASE WHEN v->>2 <> v->>4 THEN nullif(v->>2,'') END,
              CASE WHEN v->>3 <> v->>5 THEN nullif(v->>3,'') END,
              nullif(v->>0,''),nullif(v->>1,'')) AS example
   FROM jsonb_array_elements(u->'groups') WITH ORDINALITY groups(g,gnum)
   CROSS JOIN LATERAL jsonb_array_elements(g->'variants') WITH ORDINALITY variants(v,vnum)
 )
 SELECT 'UniDic · ' || left(example,230) FROM forms CROSS JOIN terms
 ORDER BY (v->>4=ANY(words) OR v->>5=ANY(words) OR v->>6=ANY(words)) DESC,
          (v ?| words) DESC,
          (SELECT count(*) FROM unnest(parts) term WHERE strpos(example,term)>0) DESC,
          gnum,vnum LIMIT 1
$$;
GRANT EXECUTE ON FUNCTION published.unidic_excerpt(jsonb,text,text) TO kokusho_anon;

CREATE OR REPLACE FUNCTION api.search_entries(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50,
 page_offset integer DEFAULT 0, source_ids text[] DEFAULT NULL)
RETURNS TABLE(id text, headword text, reading text, part_of_speech text, summary text,
 source_count integer, exact_rank integer, score double precision, headword_highlights jsonb,
 reading_highlights jsonb, summary_highlights jsonb, ndl_page_url text)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH hits AS MATERIALIZED (
   SELECT hit.*, published.unidic_excerpt(d.detail->'unidic',q,query_mode) AS excerpt,
          published.krm_page_url(d.detail) AS page_url
   FROM published.search_entries(q,query_mode,page_size,page_offset,source_ids) WITH ORDINALITY hit
   LEFT JOIN published.entry_details d ON d.lexeme_id=hit.id::bigint
 )
 SELECT h.id,h.headword,h.reading,h.part_of_speech,coalesce(h.excerpt,h.summary),
        h.source_count,h.exact_rank,h.score,h.headword_highlights,h.reading_highlights,
        CASE WHEN h.excerpt IS NULL THEN h.summary_highlights
             ELSE published.match_positions(h.excerpt,q,query_mode,'published.entry_documents_pgroonga_idx') END,
        h.page_url
 FROM hits h ORDER BY h.ordinality
$$;
RESET ROLE;
