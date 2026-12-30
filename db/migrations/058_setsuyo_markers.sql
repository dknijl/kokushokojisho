-- Keep the exact legacy first-citation rule used in marker reconciliation.
SET ROLE kokusho_owner;
CREATE INDEX IF NOT EXISTS setsuyo_marker_candidates ON published.entry_details (lexeme_id)
WHERE detail#>>'{machine_extraction,citations,0,source_id}'='3439535'
   OR detail#>>'{senses,0,citations,0,source_id}'='3439535';
RESET ROLE;
