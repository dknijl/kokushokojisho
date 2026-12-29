BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL ROLE kokusho_anon;

SELECT to_jsonb(candidate)
FROM (
    SELECT e.extraction_id AS id, e.source_id, e.page,
           e.machine_headword AS headword, e.machine_reading AS reading,
           coalesce(m.body_text, '') AS body, e.editorial_status AS label, e.scan_url AS url,
           coalesce(m.citations, e.citations) AS citations, e.citations AS entry_citations,
           'headword' AS category
    FROM ocr_candidate.entry e
    LEFT JOIN ocr_candidate.machine_body m USING (source_id, extraction_id)
    WHERE e.source_id IN ('1870620', '1870644', '1870670', '1870700', '1870727')
      AND e.promoted_entry_id IS NULL
) candidate
ORDER BY candidate.source_id, candidate.page, candidate.id;

ROLLBACK;
