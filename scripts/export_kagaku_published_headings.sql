BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT jsonb_build_object(
    'id',d.lexeme_id::text,
    'key',d.detail->>'extraction_id',
    'head',d.detail->>'headword',
    'reading',d.detail->>'reading',
    'engine',d.detail#>>'{machine_extraction,engine}',
    'image_sha256',d.detail#>>'{machine_extraction,editorial_receipt,image_sha256}',
    'attestation_reviews',coalesce(d.detail#>'{machine_extraction,attestation_reviews}','[]'::jsonb),
    'headword_citations',jsonb_path_query_array(
        d.detail,'$.machine_extraction.fields[*] ? (@.name == "headword").values[*].citations[*]'))
FROM published.entry_details d JOIN published.entry_rank r USING(lexeme_id)
WHERE r.sources ? '2538644'
ORDER BY d.lexeme_id;
ROLLBACK;
