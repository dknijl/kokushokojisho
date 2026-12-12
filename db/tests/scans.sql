BEGIN;
INSERT INTO published.entry_documents VALUES(9007199254740993,'筆道',NULL,NULL,'{}','TEST ONLY','筆道','01',1);
SET LOCAL enable_indexscan=off;
SET LOCAL enable_bitmapscan=off;
CREATE TEMP TABLE seq_ids AS SELECT id FROM api.search_entries('笔衟');
EXPLAIN (ANALYZE,BUFFERS) SELECT lexeme_id FROM published.entry_documents
 WHERE search_text &@~ pgroonga_condition('笔衟',schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx');
DISCARD PLANS;
SET LOCAL enable_indexscan=on;
SET LOCAL enable_bitmapscan=on;
SET LOCAL enable_seqscan=off;
CREATE TEMP TABLE idx_ids AS SELECT id FROM api.search_entries('笔衟');
EXPLAIN (ANALYZE,BUFFERS) SELECT lexeme_id FROM published.entry_documents
 WHERE search_text &@~ pgroonga_condition('笔衟',schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx');
DO $$ BEGIN
 IF (SELECT array_agg(id) FROM seq_ids) IS DISTINCT FROM ARRAY['9007199254740993']::text[] THEN RAISE EXCEPTION 'cold seq scan missed variant'; END IF;
 IF (SELECT array_agg(id) FROM idx_ids) IS DISTINCT FROM ARRAY['9007199254740993']::text[] THEN RAISE EXCEPTION 'index scan missed variant'; END IF;
END $$;
ROLLBACK;
