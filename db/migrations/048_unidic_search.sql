-- UniDic identifies a lexical record by lemma ID, not by a page in a book.
-- Include its dataset in the same pre-pagination source filter as citations.
SET ROLE kokusho_owner;
SELECT pg_advisory_xact_lock(724019);
CREATE OR REPLACE FUNCTION published.entry_source_ids(doc jsonb) RETURNS jsonb
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE SET search_path=pg_catalog AS $$
 SELECT jsonb_path_query_array(doc,'$.senses[*].citations[*].source_id')
     || jsonb_path_query_array(doc,'$.headword_index.citations[*].source_id')
     || jsonb_path_query_array(doc,'$.source_transcription.citations[*].source_id')
     || jsonb_path_query_array(doc,'$.machine_extraction.citations[*].source_id')
     || jsonb_path_query_array(doc,'$.unidic.source_id')
$$;
RESET ROLE;
