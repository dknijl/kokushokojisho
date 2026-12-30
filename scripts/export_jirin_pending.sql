BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT jsonb_build_object(
    'id', lexeme_id::text, 'key', detail->>'extraction_id',
    'pos', detail->'part_of_speech', 'headword', detail->'headword',
    'reading', detail->'reading', 'fields', detail#>'{machine_extraction,fields}',
    'heading', h, 'page', h->'page'
)
FROM published.entry_details
CROSS JOIN LATERAL (
    SELECT jsonb_path_query_first(detail,
        '$.machine_extraction.fields[*] ? (@.name == "headword").values[*].citations[*]') AS h
) AS heading
WHERE detail->>'extraction_id' LIKE '863016\_%'
  AND detail->'senses' = '[]'
  AND detail#>>'{machine_extraction,definition_status}' = 'not_extracted'
ORDER BY lexeme_id;
ROLLBACK;
