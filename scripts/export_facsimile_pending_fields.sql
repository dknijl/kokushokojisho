BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT jsonb_build_object(
    'id', d.lexeme_id::text,
    'key', d.detail->>'extraction_id',
    'headword', d.detail->>'headword',
    'reading', d.detail->>'reading',
    'confirmed_fields', jsonb_path_query_array(d.detail, '$.machine_extraction.fields[*].name'),
    'pending_fields', d.detail#>'{machine_extraction,editorial_receipt,pending_fields}',
    'heading_citations', jsonb_path_query_array(
        d.detail, '$.machine_extraction.fields[*] ? (@.name == "headword").values[*].citations[*]'),
    'receipt_sha256', d.detail#>>'{machine_extraction,editorial_receipt,receipt_sha256}'
)
FROM published.entry_details d
WHERE d.detail#>'{machine_extraction,editorial_receipt,pending_fields}' IS NOT NULL
ORDER BY d.lexeme_id;

ROLLBACK;
