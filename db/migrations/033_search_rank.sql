-- Cache only the values used by the result ranking. Avoid detoasting the full
-- entry and parsing all its citations for each hit on a common one-letter query.
SET ROLE kokusho_owner;
SELECT pg_advisory_xact_lock(724019);
CREATE TABLE published.entry_rank (
  lexeme_id bigint PRIMARY KEY REFERENCES published.entry_details ON DELETE CASCADE,
  sources jsonb NOT NULL, has_modern boolean NOT NULL
);
GRANT SELECT ON published.entry_rank TO kokusho_anon;
GRANT SELECT, INSERT, UPDATE, DELETE ON published.entry_rank TO kokusho_publisher;
CREATE FUNCTION published.refresh_entry_rank() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
  INSERT INTO published.entry_rank VALUES (
    NEW.lexeme_id, published.entry_source_ids(NEW.detail),
    coalesce(NEW.detail->'senses'->0->>'definition_modern','')<>'')
  ON CONFLICT (lexeme_id) DO UPDATE SET sources=excluded.sources,has_modern=excluded.has_modern;
  RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION published.refresh_entry_rank() FROM PUBLIC;
CREATE TRIGGER refresh_entry_rank AFTER INSERT OR UPDATE OF detail ON published.entry_details
FOR EACH ROW EXECUTE FUNCTION published.refresh_entry_rank();

INSERT INTO published.entry_rank SELECT lexeme_id, published.entry_source_ids(detail),
  coalesce(detail->'senses'->0->>'definition_modern','')<>'' FROM published.entry_details;
CREATE INDEX entry_rank_sources_gin ON published.entry_rank USING gin(sources);
ANALYZE published.entry_rank;
DROP INDEX published.entry_source_ids_gin;
CREATE OR REPLACE FUNCTION api.search_entries(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50, page_offset integer DEFAULT 0, source_ids text[] DEFAULT NULL)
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
  FROM published.entry_documents d LEFT JOIN published.entry_rank e USING(lexeme_id)
  WHERE d.search_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx')
    AND (source_ids IS NULL OR e.sources ?| source_ids)
  ORDER BY (d.headword=btrim(q) OR coalesce(d.reading=btrim(q),false) OR btrim(q)=ANY(d.forms)) DESC,
    coalesce(e.has_modern,false) DESC,7 DESC,8 DESC,d.sort_key COLLATE "C",d.lexeme_id
  LIMIT page_size+1 OFFSET page_offset;
END $$;
REVOKE ALL ON FUNCTION api.search_entries(text,text,integer,integer,text[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION api.search_entries(text,text,integer,integer,text[]) TO kokusho_anon;
RESET ROLE;
NOTIFY pgrst,'reload schema';
