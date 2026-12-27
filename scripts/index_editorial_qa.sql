-- Run with psql outside a transaction, after creating the isolation database.
\set ON_ERROR_STOP on
DO $$
BEGIN
  IF current_database() <> 'kojimaru_editorial_qa' THEN
    RAISE EXCEPTION 'Expected the editorial isolation database';
  END IF;
END $$;

CREATE INDEX CONCURRENTLY IF NOT EXISTS editorial_index_entry
    ON published.entry_details ((detail#>>'{headword_index,entry_id}'))
    WHERE detail#>>'{headword_index,entry_id}' IS NOT NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS editorial_index_queue
    ON published.entry_details (lexeme_id)
    WHERE detail ? 'headword_index'
      AND (detail->'senses' = '[]'::jsonb OR detail#>>'{machine_extraction,engine}' = 'editorial-registration')
      AND coalesce(detail#>>'{machine_extraction,image_correction,indexed_tail_role}','') <> 'preceding';

-- The two sources can differ. Keep both arms of the conflict query indexable.
CREATE INDEX CONCURRENTLY IF NOT EXISTS editorial_sense_source
    ON published.entry_details ((detail#>>'{senses,0,citations,0,source_id}'))
    WHERE detail#>>'{senses,0,citations,0,source_id}' IS NOT NULL;
CREATE INDEX CONCURRENTLY IF NOT EXISTS editorial_machine_source
    ON published.entry_details ((detail#>>'{machine_extraction,citations,0,source_id}'))
    WHERE detail#>>'{machine_extraction,citations,0,source_id}' IS NOT NULL;
ANALYZE published.entry_details;

-- Direct literal lookup of inflected forms as well as headwords.
CREATE INDEX CONCURRENTLY IF NOT EXISTS editorial_forms_pgroonga
    ON published.entry_documents USING pgroonga (forms pgroonga_text_array_term_search_ops_v2)
    WITH (normalizers='');

-- Private, pinned results only. No entry or search API reads this schema.
CREATE SCHEMA IF NOT EXISTS editorial_lookup;
CREATE TABLE IF NOT EXISTS editorial_lookup.unidic (
    artifact text NOT NULL,
    spelling text NOT NULL,
    variants jsonb NOT NULL,
    PRIMARY KEY (artifact, spelling)
);

-- Immutable lexical evidence per scan plan. Separate from published senses.
CREATE TABLE IF NOT EXISTS editorial_lookup.links (
    plan text NOT NULL,
    artifact text NOT NULL,
    candidate text NOT NULL,
    evidence jsonb NOT NULL,
    PRIMARY KEY (plan, artifact, candidate)
);
