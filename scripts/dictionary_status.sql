-- PostgreSQL only. Count source records, including separate legacy OCR rows.
-- The NDL facsimile of KRM has no second, independent set of entries.
BEGIN READ ONLY;
WITH records AS MATERIALIZED (
    SELECT CASE
        WHEN detail #>> '{transcription,version}' = 'v1.2.7' THEN 'KRM'
        WHEN detail ? 'source_transcription' THEN detail #>> '{source_transcription,dataset}'
        WHEN detail ? 'headword_index' THEN 'genkai-index'
        ELSE coalesce(detail #>> '{senses,0,citations,0,source_id}',
                      detail #>> '{machine_extraction,fields,0,values,0,citations,0,source_id}',
                      'unattributed')
        END AS source,
        jsonb_array_length(detail->'senses') AS senses,
        jsonb_array_length(jsonb_path_query_array(
            detail, '$.senses[*] ? (@.definition_modern != null && @.definition_modern != "")'
        )) AS drafts
    FROM published.entry_details
), sources(source) AS (
    VALUES ('2538644') -- 下學集 is in the OCR corpus even when no entries are published.
    UNION SELECT DISTINCT source FROM records
)
SELECT coalesce(s.source, 'total') AS source,
       count(r.source) AS records,
       count(*) FILTER (WHERE senses > 0) AS with_sense_field,
       coalesce(sum(senses), 0) AS sense_fields,
       count(*) FILTER (WHERE drafts > 0) AS with_modern_draft,
       coalesce(sum(drafts), 0) AS modern_drafts
FROM sources s LEFT JOIN records r USING (source)
GROUP BY ROLLUP(s.source)
ORDER BY 1;
ROLLBACK;
