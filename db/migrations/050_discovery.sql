-- Keep typo tolerance away from the ordinary full-text and lookup indexes.
SET ROLE kokusho_owner;
SELECT pg_advisory_xact_lock(724019);
CREATE INDEX entry_spelling_idx ON published.entry_documents USING pgroonga (headword, reading)
 WITH (tokenizer='TokenDelimit', normalizers='NormalizerNFKC150("unify_kana", true, "unify_kana_voiced_sound_mark", true), NormalizerTable("normalized", "${table:public.pgroonga_synonyms_index}.normalized", "target", "target")');

CREATE FUNCTION published.validate_discovery(q text, page_size integer, page_offset integer, source_ids text[])
RETURNS void LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
BEGIN
  PERFORM published.validate_query(q,'literal',page_size,page_offset);
  IF btrim(q,' 　')='' OR (source_ids IS NOT NULL AND (
    cardinality(source_ids) NOT BETWEEN 1 AND 100 OR array_ndims(source_ids) <> 1
    OR EXISTS (SELECT FROM unnest(source_ids) s WHERE s IS NULL OR s !~ '^[0-9]{1,19}$'))) THEN
    RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='invalid query or sources';
  END IF;
END $$;

CREATE FUNCTION api.search_fuzzy(q text, page_size integer DEFAULT 50, page_offset integer DEFAULT 0,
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
        OR d.reading &@~ public.pgroonga_condition(literal,schema_name=>'published',index_name=>idx,column_name=>'reading',fuzzy_max_distance_ratio=>ratio))
      AND (source_ids IS NULL OR r.sources ?| source_ids)
  )
  SELECT c.lexeme_id::text,c.headword,c.reading,c.part_of_speech,c.summary,c.source_count,
         c.priority,c.priority::double precision,(ARRAY['fuzzy','voicing','variant','exact'])[c.priority+1]
  FROM candidates c
  ORDER BY c.priority DESC,c.has_modern DESC NULLS LAST,c.lexeme_id
  LIMIT page_size+1 OFFSET page_offset;
END $$;

-- One searchable document per sense. WLSP records have no senses and are
-- stored separately so a related classification can never become a gloss.
CREATE TABLE published.sense_documents (
  lexeme_id bigint REFERENCES published.entry_details ON DELETE CASCADE,
  ordinal integer, sense_id text NOT NULL, modern text NOT NULL, original text NOT NULL,
  status text, sources jsonb NOT NULL,
  body text GENERATED ALWAYS AS (modern || E'\n' || original) STORED,
  PRIMARY KEY(lexeme_id,ordinal)
);
CREATE TABLE published.emotion_words (
  lexeme_id bigint PRIMARY KEY REFERENCES published.entry_details ON DELETE CASCADE,
  word text NOT NULL, code text NOT NULL, category text NOT NULL
);
CREATE FUNCTION published.sense_rows(entry bigint, doc jsonb)
RETURNS TABLE(lexeme_id bigint,ordinal integer,sense_id text,modern text,original text,status text,sources jsonb)
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT entry,n::integer,coalesce(s->>'id',n::text),coalesce(s->>'definition_modern',''),
        coalesce(s->>'definition_original',''),coalesce(s->>'modernization_status',s->>'review_status'),
        jsonb_path_query_array(s,'$.citations[*].source_id')
 FROM jsonb_array_elements(doc->'senses') WITH ORDINALITY a(s,n)
 WHERE s->>'definition_modern'<>'' OR s->>'definition_original'<>''
$$;
CREATE FUNCTION published.emotion_row(entry bigint, doc jsonb)
RETURNS SETOF published.emotion_words LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT entry,doc->>'headword',t->>'classification_code',f->>'value'
 FROM (SELECT doc->'source_transcription' t) d
 CROSS JOIN LATERAL jsonb_array_elements(t->'fields') f
 WHERE t->>'dataset'='wlsp' AND t->>'classification_code' ~ '^[123][.](3002|301[0-4]|302[01]|304[12])$'
   AND f->>'label'='分類項目' AND f->>'value'<>''
$$;
CREATE FUNCTION published.refresh_discovery() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF TG_OP='UPDATE' THEN
   DELETE FROM published.sense_documents WHERE lexeme_id=OLD.lexeme_id;
   DELETE FROM published.emotion_words WHERE lexeme_id=OLD.lexeme_id;
 END IF;
 IF NEW.detail->'senses' <> '[]'::jsonb THEN
   INSERT INTO published.sense_documents(lexeme_id,ordinal,sense_id,modern,original,status,sources)
   SELECT * FROM published.sense_rows(NEW.lexeme_id,NEW.detail);
 END IF;
 IF NEW.detail#>>'{source_transcription,dataset}'='wlsp' THEN
   INSERT INTO published.emotion_words SELECT * FROM published.emotion_row(NEW.lexeme_id,NEW.detail);
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER refresh_discovery AFTER INSERT OR UPDATE OF detail ON published.entry_details
FOR EACH ROW EXECUTE FUNCTION published.refresh_discovery();
INSERT INTO published.sense_documents(lexeme_id,ordinal,sense_id,modern,original,status,sources)
SELECT s.* FROM published.entry_details d CROSS JOIN LATERAL published.sense_rows(d.lexeme_id,d.detail) s;
INSERT INTO published.emotion_words
SELECT w.* FROM published.entry_details d JOIN published.entry_rank r USING(lexeme_id)
CROSS JOIN LATERAL published.emotion_row(d.lexeme_id,d.detail) w WHERE r.sources ? '9000000001';
CREATE INDEX sense_body_idx ON published.sense_documents USING pgroonga (body)
 WITH (tokenizer='TokenBigram', normalizers='NormalizerNFKC150("unify_kana", true), NormalizerTable("normalized", "${table:public.pgroonga_synonyms_index}.normalized", "target", "target")');
CREATE INDEX sense_modern_idx ON published.sense_documents USING pgroonga (modern)
 WITH (tokenizer='TokenBigram', normalizers='NormalizerNFKC150("unify_kana", true)');
ANALYZE published.sense_documents;
ANALYZE published.emotion_words;
GRANT SELECT ON published.sense_documents,published.emotion_words TO kokusho_anon,kokusho_publisher;
GRANT INSERT,UPDATE,DELETE ON published.sense_documents,published.emotion_words TO kokusho_publisher;
GRANT EXECUTE ON FUNCTION published.sense_rows(bigint,jsonb),published.emotion_row(bigint,jsonb) TO kokusho_publisher;
GRANT EXECUTE ON FUNCTION published.validate_discovery(text,integer,integer,text[]),
 api.search_fuzzy(text,integer,integer,text[]) TO kokusho_anon;
RESET ROLE;
