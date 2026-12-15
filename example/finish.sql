-- Only in the isolated build cluster, after export.sql's output has been loaded.
\set ON_ERROR_STOP on
DO $$
BEGIN
  IF (SELECT detail->>'version' FROM published.release_info) IS DISTINCT FROM 'unpublished'
     OR (SELECT count(*) FROM published.sources) <> 26
     OR (SELECT count(*) FROM published.ocr_sources) <> 24
     OR EXISTS (SELECT FROM pg_authid WHERE rolpassword IS NOT NULL) THEN
    RAISE EXCEPTION 'Expected a fresh, password-free sample cluster covering all sources';
  END IF;
END $$;

UPDATE published.release_info SET detail = detail || jsonb_build_object(
  'version', 'kojimaru-sample-20261215',
  'publication_status', 'provisional',
  'sources', (SELECT jsonb_agg(id::text ORDER BY id) FROM published.sources),
  'example_count', (SELECT count(*) FROM published.example_documents),
  'entry_count', (SELECT count(*) FROM published.entry_documents),
  'sense_count', (SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details)
);
ALTER ROLE kokusho_etl NOLOGIN;
ALTER ROLE kokusho_publisher NOLOGIN;
VACUUM (FREEZE, ANALYZE);
