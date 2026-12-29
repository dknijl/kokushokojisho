-- Run with psql outside a transaction on both editorial databases.
\set ON_ERROR_STOP on
DO $$
BEGIN
  IF current_database() NOT IN ('kokusho', 'kojimaru_editorial_qa') THEN
    RAISE EXCEPTION 'Unexpected dictionary database';
  END IF;
END $$;

-- Keep the count exact under MVCC. Avoid detoasting every dictionary entry.
CREATE INDEX CONCURRENTLY IF NOT EXISTS editorial_single_sense
 ON published.entry_details (lexeme_id) WHERE jsonb_array_length(detail->'senses') = 1;
CREATE INDEX CONCURRENTLY IF NOT EXISTS editorial_multiple_senses
 ON published.entry_details (lexeme_id) WHERE jsonb_array_length(detail->'senses') > 1;
CREATE INDEX CONCURRENTLY IF NOT EXISTS editorial_defined_index
 ON published.entry_details (lexeme_id)
 WHERE detail#>>'{headword_index,entry_id}' IS NOT NULL AND detail->'senses'<>'[]';

-- Resolve printed cross-references without scanning dictionary details. Keep
-- all matching rows so validation can still detect duplicate index identities.
CREATE INDEX CONCURRENTLY IF NOT EXISTS editorial_genkai_index_id
 ON published.entry_details ((detail#>>'{headword_index,entry_id}'))
 WHERE detail#>>'{headword_index,entry_id}' IS NOT NULL;
