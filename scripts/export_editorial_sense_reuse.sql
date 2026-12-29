BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
WITH editorial AS MATERIALIZED (
 SELECT d.lexeme_id,d.detail
 FROM published.entry_details d
 WHERE d.detail#>>'{machine_extraction,engine}'='editorial-registration'
   AND jsonb_typeof(d.detail->'senses')='array'
   AND jsonb_array_length(d.detail->'senses')>0
), senses AS (
 SELECT e.lexeme_id,e.detail->>'headword' headword,e.detail->>'reading' reading,
        e.detail->>'extraction_id' extraction_id,s->>'id' sense_id,s->>'definition_original' definition,cite
 FROM editorial e
 CROSS JOIN LATERAL jsonb_array_elements(e.detail->'senses') s
 CROSS JOIN LATERAL jsonb_array_elements(s->'citations') cite
), candidate_ranges AS (
 SELECT lexeme_id,headword,reading,extraction_id,sense_id,definition,
   cite->>'source_id' source_id,(cite->>'page')::int page,
   (r->>'char_start')::int a,(r->>'char_end')::int b,r->>'raw_text' raw,
   cite->>'quote' printed
 FROM senses
 CROSS JOIN LATERAL jsonb_array_elements(
   CASE WHEN jsonb_typeof(cite->'ocr_ranges')='array' THEN cite->'ocr_ranges'
        WHEN cite->>'evidence_kind'='ndl_ocr' THEN jsonb_build_array(
         jsonb_build_object('char_start',cite->>'span_start','char_end',cite->>'span_end','raw_text',cite->>'quote'))
        ELSE '[]'::jsonb END
 ) r
 WHERE cite->>'source_id'<>''
), checked AS (
 SELECT c.*
 FROM candidate_ranges c JOIN published.ocr_pages o ON (o.source_id,o.page)=(c.source_id,c.page)
 WHERE c.a>=0 AND c.b>c.a AND c.b<=length(o.raw_text)
   AND c.raw=substr(o.raw_text,c.a+1,c.b-c.a) AND nullif(c.definition,'') IS NOT NULL
)
SELECT jsonb_build_object('entry_id',lexeme_id::text,'sense_id',sense_id,
 'headword',headword,'reading',reading,'extraction_id',extraction_id,'definition',definition,
 'source_id',source_id,'page',page,'start',a,'end',b,'raw',raw,'printed',printed)
FROM checked ORDER BY source_id,page,a,b,lexeme_id,sense_id;
ROLLBACK;
