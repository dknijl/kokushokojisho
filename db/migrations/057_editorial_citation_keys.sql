-- A page number alone selects unrelated volumes. Keep the exact source,
-- citation and interval checks in the caller. Nonstandard page encodings
-- remain candidates for every query against their own source.
SET ROLE kokusho_owner;
CREATE OR REPLACE FUNCTION published.editorial_citation_keys(doc jsonb) RETURNS text[]
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE SET search_path=pg_catalog AS $$
  SELECT ARRAY(
    SELECT DISTINCT (c->>'source_id') || ':' ||
      CASE WHEN c->>'page' ~ '^[0-9]{1,9}$' THEN ((c->>'page')::integer)::text ELSE '*' END
    FROM jsonb_array_elements(
      jsonb_path_query_array(doc,'$.senses[*].citations[*]') ||
      jsonb_path_query_array(doc,'$.machine_extraction.citations[*]') ||
      jsonb_path_query_array(doc,'$.headword_index.citations[*]') ||
      jsonb_path_query_array(doc,'$.source_transcription.citations[*]')) c
    WHERE c->>'source_id' IS NOT NULL AND c->>'page' IS NOT NULL
    ORDER BY 1)
$$;

REVOKE ALL ON FUNCTION published.editorial_citation_keys(jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION published.editorial_citation_keys(jsonb) TO kokusho_publisher,kokusho_etl;
CREATE INDEX IF NOT EXISTS entry_citation_keys_gin ON published.entry_details
  USING gin (published.editorial_citation_keys(detail));
RESET ROLE;
