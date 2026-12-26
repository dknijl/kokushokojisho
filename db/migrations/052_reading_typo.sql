-- Keep a second reading lexicon with voicing intact. In the folded
-- lexicon, なこ… candidates crowd なごり out of the suggestions for なごぬ.
-- COALESCE gives the planner a distinct expression for this index.
SET ROLE kokusho_owner;
CREATE INDEX entry_reading_typo_idx ON published.entry_documents USING pgroonga ((coalesce(reading,'')))
 WITH (tokenizer='TokenDelimit',normalizers='NormalizerNFKC150("unify_kana", true)');

CREATE OR REPLACE FUNCTION api.search_fuzzy(q text, page_size integer DEFAULT 50, page_offset integer DEFAULT 0,
 source_ids text[] DEFAULT NULL)
RETURNS TABLE(id text,headword text,reading text,part_of_speech text,summary text,source_count integer,
 exact_rank integer,score double precision,match_kind text)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public SET enable_seqscan=off AS $$
DECLARE
  term text := btrim(q,' 　');
  folded text;
  unvoiced text;
  voicing CONSTANT text := 'NormalizerNFKC150("unify_kana_voiced_sound_mark", true)';
  literal text;
  ratio real;
  idx CONSTANT text := 'published.entry_spelling_idx';
BEGIN
  PERFORM published.validate_discovery(q,page_size,page_offset,source_ids);
  IF length(q)>64 OR term ~ '[[:space:]　]' THEN
    RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='expected one word up to 64 characters';
  END IF;
  folded := published.word_key(normalize(term,NFKC));
  unvoiced := public.pgroonga_normalize(folded,voicing);
  literal := '"' || public.pgroonga_query_escape(term) || '"';
  -- A fixed ratio of 0.34 allows increasingly many edits on long inputs.
  ratio := CASE WHEN length(folded)>=3 THEN 1.01/length(folded) ELSE 0 END;
  RETURN QUERY
  WITH candidates AS MATERIALIZED (
    SELECT d.lexeme_id,d.headword,d.reading,d.part_of_speech,d.summary,d.source_count,r.has_modern,
      CASE WHEN term IN (d.headword,d.reading) THEN 3
           WHEN folded IN (published.word_key(normalize(d.headword,NFKC)),published.word_key(normalize(d.reading,NFKC))) THEN 2
           WHEN unvoiced IN
             (public.pgroonga_normalize(published.word_key(normalize(d.headword,NFKC)),voicing),
              public.pgroonga_normalize(published.word_key(normalize(d.reading,NFKC)),voicing)) THEN 1
           ELSE 0 END AS priority
    FROM published.entry_documents d LEFT JOIN published.entry_rank r USING(lexeme_id)
    WHERE (d.headword &@~ public.pgroonga_condition(literal,schema_name=>'published',index_name=>idx,column_name=>'headword',fuzzy_max_distance_ratio=>ratio)
        OR d.reading &@~ public.pgroonga_condition(literal,schema_name=>'published',index_name=>idx,column_name=>'reading',fuzzy_max_distance_ratio=>ratio)
        OR (ratio>0 AND coalesce(d.reading,'') &@~ public.pgroonga_condition(literal,
             schema_name=>'published',index_name=>'published.entry_reading_typo_idx',fuzzy_max_distance_ratio=>ratio)))
      AND (source_ids IS NULL OR r.sources ?| source_ids)
  )
  SELECT c.lexeme_id::text,c.headword,c.reading,c.part_of_speech,c.summary,c.source_count,
         c.priority,c.priority::double precision,(ARRAY['fuzzy','voicing','variant','exact'])[c.priority+1]
  FROM candidates c
  ORDER BY c.priority DESC,c.has_modern DESC NULLS LAST,c.lexeme_id
  LIMIT page_size+1 OFFSET page_offset;
END $$;

RESET ROLE;
