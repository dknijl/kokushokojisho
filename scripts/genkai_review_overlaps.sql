-- Run after loading the batch's key, page, a, and b into a temporary spans table.
-- Page containment uses the citation-pages index before expanding OCR ranges.
WITH prior AS MATERIALIZED (
    SELECT lexeme_id, detail->>'headword' AS heading,
           detail#>>'{headword_index,entry_id}' AS owner,
           jsonb_path_query_array(detail, '$.senses[*].citations[*]')
           || coalesce(detail#>'{machine_extraction,citations}', '[]'::jsonb) AS citations
    FROM published.entry_details
    WHERE (detail#>>'{senses,0,citations,0,source_id}' = '992954'
        OR detail#>>'{machine_extraction,citations,0,source_id}' = '992954')
      AND (jsonb_path_query_array(detail, '$.senses[*].citations[*].page')
        || jsonb_path_query_array(detail, '$.machine_extraction.citations[*].page')
        || jsonb_path_query_array(detail, '$.headword_index.citations[*].page')
        || jsonb_path_query_array(detail, '$.source_transcription.citations[*].page')) @> ANY (ARRAY(
          SELECT jsonb_build_array(page) FROM spans
          UNION
          SELECT jsonb_build_array(page::text) FROM spans
      ))
), ranges AS (
    SELECT p.lexeme_id, p.heading, p.owner, (c->>'page')::int AS page,
           (r->>'char_start')::int AS a, (r->>'char_end')::int AS b
    FROM prior p
    CROSS JOIN LATERAL jsonb_array_elements(p.citations) c
    CROSS JOIN LATERAL jsonb_array_elements(CASE
        WHEN jsonb_typeof(c->'ocr_ranges') = 'array' THEN c->'ocr_ranges'
        WHEN coalesce(c->>'evidence_kind', 'ndl_ocr') = 'ndl_ocr' THEN jsonb_build_array(
            jsonb_build_object('char_start', c->'span_start', 'char_end', c->'span_end'))
        ELSE '[]'::jsonb
    END) r
    WHERE c->>'source_id' = '992954'
)
SELECT DISTINCT jsonb_build_array(s.key, r.lexeme_id::text, r.heading, r.owner, r.page, r.a, r.b)
FROM spans s JOIN ranges r ON r.page = s.page AND s.a < r.b AND r.a < s.b
WHERE r.owner IS DISTINCT FROM s.key
ORDER BY 1;
