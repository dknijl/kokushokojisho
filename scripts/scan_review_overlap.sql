-- Read-only hints for visual review. Final checks run again on the submitted spans.
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
WITH prior AS MATERIALIZED (
    SELECT lexeme_id, detail->>'headword' AS heading, detail#>>'{headword_index,entry_id}' AS owner,
           jsonb_path_query_array(detail,'$.senses[*].citations[*]') ||
           coalesce(detail#>'{machine_extraction,citations}','[]') AS citations
    FROM published.entry_details
    WHERE detail#>>'{senses,0,citations,0,source_id}'='992954'
       OR detail#>>'{machine_extraction,citations,0,source_id}'='992954'
)
SELECT jsonb_build_array('992954',(c->>'page')::integer,
    (span->>'char_start')::integer,(span->>'char_end')::integer,
    lexeme_id::text, heading, owner)
FROM prior CROSS JOIN LATERAL jsonb_array_elements(citations) c
CROSS JOIN LATERAL jsonb_array_elements(CASE
    WHEN jsonb_typeof(c->'ocr_ranges')='array' THEN c->'ocr_ranges'
    WHEN coalesce(c->>'evidence_kind','ndl_ocr')='ndl_ocr' THEN jsonb_build_array(
        jsonb_build_object('char_start',c->'span_start','char_end',c->'span_end'))
    ELSE '[]'::jsonb END) span
WHERE c->>'source_id'='992954' AND span->>'char_start' IS NOT NULL AND span->>'char_end' IS NOT NULL;

WITH prior AS MATERIALIZED (
    SELECT lexeme_id,detail->>'headword' AS heading,coalesce(detail#>>'{machine_extraction,citations,0,page}',
           detail#>>'{senses,0,citations,0,page}')::int AS page, detail#>'{machine_extraction,red_mark}' AS mark,
           regexp_match(detail->>'extraction_id','^3439535_[0-9]+_([0-9]+)_([0-9]+)$') AS legacy
    FROM published.entry_details WHERE detail#>>'{machine_extraction,citations,0,source_id}'='3439535'
       OR detail#>>'{senses,0,citations,0,source_id}'='3439535'
)
SELECT jsonb_build_array('3439535',page,coalesce((mark->>0)::int+(mark->>2)::int/2,legacy[1]::int),
        coalesce((mark->>1)::int+(mark->>3)::int/2,legacy[2]::int),lexeme_id::text,heading,NULL)
FROM prior;
COMMIT;
