BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;

-- Prefer the small partial index over a scan of every JSON document.
SET LOCAL enable_seqscan = off;
WITH candidates AS (
    SELECT lexeme_id, detail,
        CASE WHEN detail->'senses' <> '[]'::jsonb AND
            jsonb_path_exists(detail, '$.machine_extraction.fields[*] ? (@.name == "definition")')
        THEN (detail#>'{machine_extraction,editorial_receipt,pending_fields}') - 'definition'
        ELSE detail#>'{machine_extraction,editorial_receipt,pending_fields}' END AS pending,
        detail->'senses' = '[]'::jsonb
        AND detail#>>'{machine_extraction,engine}' = 'editorial-registration'
        AND detail#>>'{machine_extraction,definition_status}' = 'not_extracted'
        AND detail#>>'{machine_extraction,editorial_receipt,receipt_sha256}' IS NOT NULL
        AND jsonb_path_exists(detail, '
            $.machine_extraction.fields[*] ? (@.name == "headword").values[*].citations[*] ? (
                @.source_id == "1870620" || @.source_id == "1870644" || @.source_id == "1870670"
                || @.source_id == "1870700" || @.source_id == "1870727")')
        AND NOT jsonb_path_exists(detail, '$.machine_extraction.fields[*] ? (@.name == "definition")')
        AS unmarked_definition
    FROM published.entry_details
    WHERE detail#>'{machine_extraction,editorial_receipt,pending_fields}' <> '{}'::jsonb
       OR (detail->'senses' = '[]'::jsonb AND (
           detail#>>'{machine_extraction,engine}' = 'editorial-registration'
           OR detail#>>'{machine_extraction,fields,0,values,0,citations,0,source_id}'
              IN ('1870620','1870644','1870670','1870700','1870727')))
)
SELECT jsonb_build_object(
    'id', d.lexeme_id::text,
    'key', d.detail->>'extraction_id',
    'headword', d.detail->>'headword',
    'reading', d.detail->>'reading',
    'confirmed_fields', jsonb_path_query_array(d.detail, '$.machine_extraction.fields[*].name'),
    'pending_fields', CASE WHEN d.unmarked_definition AND NOT coalesce(d.pending ? 'definition', false)
        THEN coalesce(d.pending, '{}'::jsonb) || '{"definition":"original_review_required"}'::jsonb
        ELSE d.pending END,
    'heading_citations', jsonb_path_query_array(
        d.detail, '$.machine_extraction.fields[*] ? (@.name == "headword").values[*].citations[*]'),
    'receipt_sha256', d.detail#>>'{machine_extraction,editorial_receipt,receipt_sha256}'
)
FROM candidates d
WHERE d.pending <> '{}'::jsonb OR d.unmarked_definition
ORDER BY d.lexeme_id;

ROLLBACK;
