-- Run with psql -Xq -v ON_ERROR_STOP=1 against a populated Kojimaru database.
-- stdout is a psql input stream for an empty, migrated sample database.
CREATE TEMP TABLE sample_ids (lexeme_id bigint PRIMARY KEY);
CREATE TEMP TABLE sample_pages (id text PRIMARY KEY);
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;

-- Balance the eight dictionaries, allowing each volume a share. Prioritize
-- common comparison words and entries with modern glosses where available.
INSERT INTO sample_ids
WITH ranked AS (
  SELECT lexeme_id, (sources->>0)::bigint AS source_id,
         row_number() OVER (PARTITION BY sources->>0
           ORDER BY headword IN ('春','花','猫','望月','月','海','水','山','川','櫻','日','人','風','雪','麝香') DESC,
                    has_modern DESC, lexeme_id) AS position
  FROM published.entry_rank JOIN published.entry_documents USING (lexeme_id)
  -- Reproduce the frozen eight-dictionary sample, which predates WLSP and UniDic.
  WHERE NOT (sources ?| ARRAY['9000000001','9000000002'])
)
SELECT lexeme_id FROM ranked
WHERE position <= CASE
  WHEN source_id BETWEEN 2586891 AND 2586900 THEN :entries / 10
  WHEN source_id IN (1870620,1870644,1870670,1870700,1870727) THEN :entries / 5
  WHEN source_id = 1286982 THEN :entries - 761
  ELSE :entries END;

-- Keep OCR excerpts from every witness. Prefer pages containing the demo terms.
INSERT INTO sample_pages
SELECT id FROM (
  SELECT id, row_number() OVER (PARTITION BY source_id
      ORDER BY (raw_text LIKE '%春%') DESC, (raw_text LIKE '%月%') DESC,
               length(raw_text) > 100 DESC, page) AS position
  FROM published.ocr_pages
) ranked WHERE position <= :pages;

\echo BEGIN;
\echo SET ROLE kokusho_owner;
\echo COPY published.ocr_sources FROM stdin;
COPY (SELECT s.id, s.detail || jsonb_build_object('page_count', count(*),
        'text_page_count', count(*) FILTER (WHERE btrim(raw_text)<>''),
        'processing_notice','国書古辞書の試用版。OCR本文は抜粋です。'||(s.detail->>'processing_notice')),
        s.artifact_sha256, s.loaded_at
      FROM published.ocr_sources s JOIN published.ocr_pages p ON p.source_id=s.id
      JOIN sample_pages t ON t.id=p.id GROUP BY s.id ORDER BY s.id) TO STDOUT;
\echo '\\.'
\echo COPY published.ocr_pages FROM stdin;
COPY (SELECT p.* FROM published.ocr_pages p JOIN sample_pages USING (id) ORDER BY source_id,page) TO STDOUT;
\echo '\\.'
\echo COPY published.entry_documents FROM stdin;
COPY (SELECT d.* FROM published.entry_documents d JOIN sample_ids USING (lexeme_id) ORDER BY lexeme_id) TO STDOUT;
\echo '\\.'
\echo COPY published.entry_details FROM stdin;
COPY (SELECT d.* FROM published.entry_details d JOIN sample_ids USING (lexeme_id) ORDER BY lexeme_id) TO STDOUT;
\echo '\\.'
\echo COPY published.lookup_forms FROM stdin;
COPY (SELECT f.* FROM published.lookup_forms f JOIN sample_ids USING (lexeme_id)
      ORDER BY lexeme_id,surface,form_type,conjugation) TO STDOUT;
\echo '\\.'
\echo COPY published.example_documents FROM stdin;
COPY (SELECT d.* FROM published.example_documents d JOIN sample_ids USING (lexeme_id) ORDER BY example_id) TO STDOUT;
\echo '\\.'
\echo COPY published.sources FROM stdin;
COPY (WITH counts AS (
        SELECT source_id::bigint AS id, count(DISTINCT lexeme_id) AS entries
        FROM published.entry_rank JOIN sample_ids USING (lexeme_id),
             LATERAL jsonb_array_elements_text(sources) AS src(source_id)
        GROUP BY source_id
      )
      SELECT id, (detail - ARRAY['index_only_count','index_entry_count','header_bound_count',
          'index_linked_count','unlinked_ocr_count','langextract_bound_index_count','modern_entry_count'])
        || jsonb_build_object('entry_count', entries, 'processing_notice',
          '国書古辞書の試用版。収録数はこのサンプルの件数です。' ||
          CASE WHEN id=992954 THEN '国立国語研究所『言海』見出しデータベース Ver.202510（CC BY 4.0）と原典の語義を照合。翻刻・OCRは未校正、現代語説明はAIによる未審査の案です。'
               ELSE detail->>'processing_notice' END)
      FROM published.sources JOIN counts USING (id) ORDER BY id) TO STDOUT;
\echo '\\.'
\echo COMMIT;
COMMIT;
