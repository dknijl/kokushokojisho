-- Most entries without senses are unrelated to facsimile review. Include
-- unmarked Dainihon headings as well as explicit pending fields.
CREATE INDEX IF NOT EXISTS entry_facsimile_pending ON published.entry_details (lexeme_id)
WHERE detail#>'{machine_extraction,editorial_receipt,pending_fields}' <> '{}'::jsonb
   OR (detail->'senses' = '[]'::jsonb AND (
       detail#>>'{machine_extraction,engine}' = 'editorial-registration'
       OR detail#>>'{machine_extraction,fields,0,values,0,citations,0,source_id}'
          IN ('1870620','1870644','1870670','1870700','1870727')));
