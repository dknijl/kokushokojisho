BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL ROLE kokusho_anon;

-- Export from databases with or without the newer Genkai link relation.
SELECT CASE WHEN has_table_privilege(to_regclass('ocr_candidate.unparsed_genkai_index_link'), 'SELECT')
    THEN $filter$
      AND NOT EXISTS (
          SELECT 1
          FROM ocr_candidate.unparsed_genkai_index_link l
          JOIN ocr_candidate.genkai_whole_index i USING (index_id)
          WHERE l.region_id = u.region_id AND i.published_senses = 0
            AND l.citation->>'quote' = u.raw_text
            AND i.raw_ocr_quote &@ u.raw_text
            AND EXISTS (SELECT 1 FROM jsonb_array_elements(i.citations) c WHERE c = l.citation)
      )
    $filter$ ELSE '' END AS genkai_duplicate_filter
\gset

WITH active_regions AS MATERIALIZED (
    SELECT region_id, source_id, page, raw_text, editorial_status, scan_url, span_start, span_end
    FROM ocr_candidate.unparsed_region u WHERE u.candidate_extraction_id IS NULL
    :genkai_duplicate_filter
), search_rows AS (
    SELECT i.index_id id, '992954' source_id, i.page, i.headword, i.reading, i.raw_ocr_quote body, i.label,
           i.scan_url url, i.citations, 'headword' category
    FROM ocr_candidate.genkai_whole_index i WHERE i.published_senses = 0
    UNION ALL
    SELECT e.extraction_id, e.source_id, e.page, e.machine_headword, e.machine_reading,
           coalesce(m.body_text, ''), e.editorial_status, e.scan_url, coalesce(m.citations, e.citations), 'headword'
    FROM ocr_candidate.entry e LEFT JOIN ocr_candidate.machine_body m USING (source_id, extraction_id)
    WHERE e.promoted_entry_id IS NULL
    UNION ALL
    SELECT u.region_id, u.source_id, u.page, '', '', u.raw_text, u.editorial_status, u.scan_url,
           jsonb_build_array(jsonb_build_object('page', u.page, 'start', u.span_start, 'end', u.span_end)), 'region'
    FROM active_regions u
    UNION ALL
    SELECT c.region_id, c.source_id, c.page, '', '', c.raw_text, c.editorial_status, c.scan_url,
           jsonb_build_array(jsonb_build_object('page', c.page, 'start', c.span_start, 'end', c.span_end, 'bbox', c.bbox)),
           'region'
    FROM ocr_candidate.classical_region c
    -- Older candidate databases do not have the link column yet.
    WHERE to_jsonb(c)->>'candidate_extraction_id' IS NULL
      AND NOT EXISTS (
        SELECT 1 FROM active_regions u
        WHERE u.source_id = c.source_id AND u.page = c.page
          AND (u.region_id = c.region_id OR (u.span_start = c.span_start AND u.span_end = c.span_end))
    )
)
SELECT to_jsonb(s) FROM search_rows s ORDER BY s.category, s.source_id, s.page, s.id;
ROLLBACK;
