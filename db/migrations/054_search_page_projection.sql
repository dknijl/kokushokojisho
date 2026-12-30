-- Keep index access and display projection separate from search pagination.
SET ROLE kokusho_owner;
CREATE OR REPLACE FUNCTION api.search_senses(q text, emotion boolean DEFAULT false, page_size integer DEFAULT 50,
 page_offset integer DEFAULT 0, source_ids text[] DEFAULT NULL)
RETURNS TABLE(id text,headword text,reading text,part_of_speech text,summary text,source_count integer,
 exact_rank integer,score double precision,match_kind text,sense_id text,sense_number integer,
 sense_status text,classification_code text,summary_highlights jsonb)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE
  parts text[] := regexp_split_to_array(btrim(q,' 　'),'[[:space:]　]+');
  terms text[];
  codes text[] := '{}';
  expression text;
BEGIN
  PERFORM published.validate_discovery(q,page_size,page_offset,source_ids);
  IF emotion IS NULL OR cardinality(parts)>16 THEN
    RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='expected up to 16 terms';
  END IF;
  terms := parts;
  IF emotion THEN
    -- Resolve only the selected 心 classifications. E.g. 寂しい also occurs
    -- under 貧富, which must not expand a query for loneliness.
    codes := ARRAY(SELECT DISTINCT w.code FROM published.emotion_words w
      WHERE w.word=ANY(parts) OR w.category=ANY(parts) OR w.code=ANY(parts)
         OR (length(w.word)>=3 AND strpos(q,w.word)>0));
    terms := parts || published.emotion_terms(q);
    IF cardinality(codes)>0 AND cardinality(terms)=cardinality(parts) THEN
      terms := terms || published.emotion_terms((SELECT string_agg(DISTINCT category,' ')
        FROM published.emotion_words WHERE code=ANY(codes)));
    END IF;
  END IF;
  SELECT string_agg('"'||public.pgroonga_query_escape(t)||'"',CASE WHEN emotion THEN ' OR ' ELSE ' ' END)
  INTO expression FROM (SELECT DISTINCT unnest(terms) t ORDER BY t) words;

  RETURN QUERY
  -- Keep the two index predicates in separate branches so a generic plan
  -- can use the matching index and skip the inactive branch.
  WITH candidates AS (
    SELECT s.lexeme_id,s.ordinal,NULL::text AS code,
           (s.modern<>'')::int AS priority,
           public.pgroonga_score(s.tableoid,s.ctid) AS relevance
    FROM published.sense_documents s
    WHERE NOT emotion AND (source_ids IS NULL OR s.sources ?| source_ids)
      AND s.body &@~ public.pgroonga_condition(expression,
             schema_name=>'published',index_name=>'published.sense_body_idx')
    UNION ALL
    SELECT s.lexeme_id,s.ordinal,NULL::text AS code,
           (SELECT count(DISTINCT k)::int FROM unnest(terms) k WHERE strpos(s.modern,k)>0)*10
             +(s.modern<>'')::int,
           public.pgroonga_score(s.tableoid,s.ctid)
    FROM published.sense_documents s
    WHERE emotion AND (source_ids IS NULL OR s.sources ?| source_ids)
      AND s.modern &@~ public.pgroonga_condition(expression,
             schema_name=>'published',index_name=>'published.sense_modern_idx')
    UNION ALL
    SELECT w.lexeme_id,NULL,w.code,
           CASE WHEN w.word=ANY(parts) THEN 25 ELSE 0 END,0
    FROM published.emotion_words w
    WHERE emotion AND w.code=ANY(codes) AND (source_ids IS NULL OR '9000000001'=ANY(source_ids))
  ), page AS MATERIALIZED (
    SELECT * FROM candidates c ORDER BY c.priority DESC,c.relevance DESC,c.lexeme_id,c.ordinal
    LIMIT page_size+1 OFFSET page_offset
  ), displayed AS (
    SELECT p.*,s.sense_id,s.status,d.headword,d.reading,d.part_of_speech,d.source_count,
      CASE WHEN p.code IS NOT NULL THEN d.summary
           WHEN emotion THEN s.modern
           WHEN s.modern='' THEN s.original
           WHEN EXISTS (SELECT FROM unnest(parts) t WHERE strpos(published.highlight_target(s.modern),published.highlight_target(t))=0)
             THEN concat_ws(' ／ 原文　',s.modern,nullif(s.original,''))
           ELSE s.modern END AS excerpt
    FROM page p JOIN published.entry_documents d USING(lexeme_id)
    LEFT JOIN published.sense_documents s ON s.lexeme_id=p.lexeme_id AND s.ordinal=p.ordinal
  )
  SELECT h.lexeme_id::text,h.headword,h.reading,h.part_of_speech,h.excerpt,h.source_count,
         h.priority::int,h.relevance,
         CASE WHEN h.code IS NOT NULL THEN 'classification' WHEN emotion THEN 'emotion' ELSE 'sense' END,
         h.sense_id,h.ordinal,h.status,h.code,
         to_jsonb(public.pgroonga_match_positions_character(published.highlight_target(h.excerpt),
           ARRAY(SELECT published.highlight_target(t) FROM unnest(terms) t)))
  FROM displayed h ORDER BY h.priority DESC,h.relevance DESC,h.lexeme_id,h.ordinal;
END $$;
CREATE OR REPLACE FUNCTION published.search_entries(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50, page_offset integer DEFAULT 0, source_ids text[] DEFAULT NULL)
RETURNS TABLE(id text, headword text, reading text, part_of_speech text, summary text, source_count integer, exact_rank integer, score double precision, headword_highlights jsonb, reading_highlights jsonb, summary_highlights jsonb)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text; variants text[];
BEGIN
  v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
  variants:=published.search_variants(q);
  IF source_ids IS NOT NULL AND (cardinality(source_ids) NOT BETWEEN 1 AND 100
     OR array_ndims(source_ids) <> 1 OR EXISTS (
       SELECT 1 FROM unnest(source_ids) s WHERE s IS NULL OR s !~ '^[0-9]{1,19}$')) THEN
    RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='invalid source_ids';
  END IF;
  RETURN QUERY
  -- Ranking needs the indexed document. Highlights are only needed for
  -- the rows returned after pagination, including the lookahead row.
  WITH page AS MATERIALIZED (
    SELECT d.lexeme_id,d.headword,d.reading,d.part_of_speech,d.summary,d.source_count,d.sort_key,
      (d.headword=btrim(q) OR coalesce(d.reading=btrim(q),false) OR btrim(q)=ANY(d.forms)) AS exact_term,
      d.headword=ANY(variants) AS variant_headword,
      coalesce(d.reading=ANY(variants) OR variants && d.forms,false) AS variant_form,
      coalesce(e.has_modern,false) AS modern,
      CASE WHEN d.headword=btrim(q) THEN 2 WHEN d.reading=btrim(q) OR btrim(q)=ANY(d.forms) THEN 1 ELSE 0 END AS exact,
      public.pgroonga_score(d.tableoid,d.ctid) AS relevance
    FROM published.entry_documents d LEFT JOIN published.entry_rank e USING(lexeme_id)
    WHERE d.search_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx')
      AND (source_ids IS NULL OR e.sources ?| source_ids)
    ORDER BY exact_term DESC,variant_headword DESC,variant_form DESC,modern DESC,exact DESC,relevance DESC,
      d.sort_key COLLATE "C",d.lexeme_id
    LIMIT page_size+1 OFFSET page_offset
  )
  SELECT p.lexeme_id::text,p.headword,p.reading,p.part_of_speech,p.summary,p.source_count,p.exact,p.relevance,
    published.match_positions(p.headword,q,query_mode,'published.entry_documents_pgroonga_idx'),
    published.match_positions(coalesce(p.reading,''),q,query_mode,'published.entry_documents_pgroonga_idx'),
    published.match_positions(p.summary,q,query_mode,'published.entry_documents_pgroonga_idx')
  FROM page p
  ORDER BY p.exact_term DESC,p.variant_headword DESC,p.variant_form DESC,p.modern DESC,p.exact DESC,p.relevance DESC,
    p.sort_key COLLATE "C",p.lexeme_id;

END $$;
RESET ROLE;
