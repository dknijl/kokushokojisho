-- psql -XqAt -v ON_ERROR_STOP=1. Both exports must see the same publication.
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT json_build_array('pending',index_id,page,reading,headword,published_id::text,citations)
FROM ocr_candidate.genkai_whole_index WHERE published_senses=0 ORDER BY index_id;

WITH prior AS MATERIALIZED (
    SELECT lexeme_id, detail#>>'{headword_index,entry_id}' AS owner,
           detail->>'headword' AS heading, detail->>'reading' AS reading,
           CASE WHEN detail ? 'machine_extraction' THEN 'machine'
                WHEN detail ? 'headword_index' THEN 'indexed'
                WHEN detail->'examples' IS DISTINCT FROM '[]'::jsonb
                  OR detail->'forms' IS DISTINCT FROM '[]'::jsonb
                  OR EXISTS (SELECT FROM jsonb_array_elements(detail->'senses') s
                             WHERE coalesce(s->>'definition_modern','') <> ''
                                OR s->>'ocr_status' IS DISTINCT FROM 'uncorrected'
                                OR s->'citations' IS DISTINCT FROM detail#>'{senses,0,citations}')
                  THEN 'protected'
                ELSE 'legacy' END AS kind,
           detail#>'{senses,0,citations}' AS first_citations,
           jsonb_path_query_array(detail, '$.senses[*].citations[*]')
           || coalesce(detail#>'{machine_extraction,citations}', '[]'::jsonb) AS citations
    FROM published.entry_rank rank JOIN published.entry_details USING (lexeme_id)
    WHERE rank.sources ? '992954'
)
SELECT json_build_array('old',lexeme_id::text,owner,heading,reading,kind,
    (SELECT json_agg(CASE WHEN c->>'source_id' IS DISTINCT FROM '992954' THEN NULL
       WHEN jsonb_typeof(c->'ocr_ranges')='array' THEN
        json_build_array(c->'page',null,null,null,false,
          (SELECT json_agg(json_build_array(r->'char_start',r->'char_end'))
           FROM jsonb_array_elements(c->'ocr_ranges') r))
       -- Without explicit OCR ranges, image transcriptions use character offsets
       -- within their own text. Those offsets cannot intersect source OCR.
       WHEN coalesce(c->>'evidence_kind','ndl_ocr') <> 'ndl_ocr' THEN NULL
       ELSE json_build_array(c->'page',c->'span_start',c->'span_end',c->'quote',
           CASE WHEN kind='legacy'
                THEN json_build_array(c->'bbox',c->'source_url',c->'canvas_id') END,null)
       END) FROM jsonb_array_elements(CASE WHEN kind='legacy' THEN first_citations ELSE citations END) c))
FROM prior WHERE jsonb_array_length(citations)>0 ORDER BY lexeme_id;
SELECT json_build_array('end',count(*)) FROM ocr_candidate.genkai_whole_index WHERE published_senses=0;
ROLLBACK;
