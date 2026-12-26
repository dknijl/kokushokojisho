SET ROLE kokusho_owner;
-- Explicit, inspectable search hints. These aren't annotations of the source.
CREATE FUNCTION published.emotion_terms(input text)
RETURNS text[] LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 WITH rules(pattern,words) AS (VALUES
   ('会えな|別れ|離れ離れ|名残', '別れ 心が残 恋し'),
   ('思い出|懐かし|なつかし|昔を', '思い出 昔のこと 懐かし'),
   ('心が温|温かい気持|心が暖|慰め|癒や', '慰め 心が和 温かい'),
   ('寂し|淋し|さびし|さみし|孤独', '寂し 淋し 心細'),
   ('苦悩・悲哀|悲し|かなし|悲哀', '悲し 嘆き 心が痛 寂し'),
   ('不安|心細|心配', '心細 不安 心配'),
   ('恋し|こいし|会いたい|慕う', '恋し 恋い 慕う'),
   ('愛し|いとし|かわい|可愛|好悪・愛憎', 'いとし かわい 愛し'),
   ('喜び|うれし|嬉し|よろこ|幸せ', 'うれし 喜び 喜ぶ 幸せ'),
   ('安心|安ら|ほっと|穏やか', '安心 安ら 穏やか'),
   ('怒り|腹が立|悔し', '怒り 怒る 悔し'),
   ('恐れ|怖い|こわい', '恐れ 恐ろし 怖い'),
   ('感動|胸が熱|興奮', '感動 心を動か 興奮'),
   ('感謝|ありがた', '感謝 ありがた'),
   ('恥ずかし|恥じ', '恥ずかし 恥じ'),
   ('期待|待ち遠し', '待ち望 期待 待ち遠し'),
   ('失望|がっかり', '失望 がっかり 落胆')
 )
 SELECT ARRAY(SELECT DISTINCT term FROM rules CROSS JOIN LATERAL
   unnest(string_to_array(words,' ')) term WHERE input ~ pattern ORDER BY term)
$$;

CREATE FUNCTION api.search_senses(q text, emotion boolean DEFAULT false, page_size integer DEFAULT 50,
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
  WITH matches AS MATERIALIZED (
    SELECT s.lexeme_id,s.ordinal,s.sense_id,s.status,s.modern,s.original,
           CASE WHEN emotion THEN (SELECT count(DISTINCT k) FROM unnest(terms) k WHERE strpos(s.modern,k)>0)
                ELSE 0 END AS evidence,
           public.pgroonga_score(s.tableoid,s.ctid) AS relevance
    FROM published.sense_documents s
    WHERE (source_ids IS NULL OR s.sources ?| source_ids)
      AND ((NOT emotion AND s.body &@~ public.pgroonga_condition(expression,
             schema_name=>'published',index_name=>'published.sense_body_idx'))
        OR (emotion AND s.modern &@~ public.pgroonga_condition(expression,
             schema_name=>'published',index_name=>'published.sense_modern_idx')))
  ), candidates AS (
    SELECT m.lexeme_id,m.ordinal,m.sense_id,m.status,m.modern,m.original,NULL::text AS code,
      (CASE WHEN emotion THEN m.evidence*10 ELSE 0 END + (m.modern<>'')::int) AS priority,m.relevance
    FROM matches m
    UNION ALL
    SELECT w.lexeme_id,NULL,NULL,NULL,NULL,NULL,w.code,
      CASE WHEN w.word=ANY(parts) THEN 25 ELSE 0 END,0
    FROM published.emotion_words w
    WHERE emotion AND w.code=ANY(codes) AND (source_ids IS NULL OR '9000000001'=ANY(source_ids))
  ), page AS MATERIALIZED (
    SELECT * FROM candidates c ORDER BY c.priority DESC,c.relevance DESC,c.lexeme_id,c.ordinal
    LIMIT page_size+1 OFFSET page_offset
  ), displayed AS (
    SELECT p.*,d.headword,d.reading,d.part_of_speech,d.source_count,
      CASE WHEN p.code IS NOT NULL THEN d.summary
           WHEN emotion THEN p.modern
           WHEN p.modern='' THEN p.original
           WHEN EXISTS (SELECT FROM unnest(parts) t WHERE strpos(published.highlight_target(p.modern),published.highlight_target(t))=0)
             THEN concat_ws(' ／ 原文　',p.modern,nullif(p.original,''))
           ELSE p.modern END AS excerpt
    FROM page p JOIN published.entry_documents d USING(lexeme_id)
  )
  SELECT h.lexeme_id::text,h.headword,h.reading,h.part_of_speech,h.excerpt,h.source_count,
         h.priority::int,h.relevance,
         CASE WHEN h.code IS NOT NULL THEN 'classification' WHEN emotion THEN 'emotion' ELSE 'sense' END,
         h.sense_id,h.ordinal,h.status,h.code,
         to_jsonb(public.pgroonga_match_positions_character(published.highlight_target(h.excerpt),
           ARRAY(SELECT published.highlight_target(t) FROM unnest(terms) t)))
  FROM displayed h ORDER BY h.priority DESC,h.relevance DESC,h.lexeme_id,h.ordinal;
END $$;
GRANT EXECUTE ON FUNCTION published.emotion_terms(text),
 api.search_senses(text,boolean,integer,integer,text[]) TO kokusho_anon;
RESET ROLE;
NOTIFY pgrst,'reload schema';
