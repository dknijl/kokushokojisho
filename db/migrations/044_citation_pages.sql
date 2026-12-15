-- Narrow spread checks to pages first. The publication query still checks
-- the source ID and page together on each individual citation.
SET ROLE kokusho_owner;
CREATE INDEX entry_citation_pages_gin ON published.entry_details USING gin (
    (jsonb_path_query_array(detail,'$.senses[*].citations[*].page')
    || jsonb_path_query_array(detail,'$.machine_extraction.citations[*].page')
    || jsonb_path_query_array(detail,'$.headword_index.citations[*].page')
    || jsonb_path_query_array(detail,'$.source_transcription.citations[*].page')) jsonb_path_ops
);
RESET ROLE;
