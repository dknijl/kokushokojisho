SET ROLE kokusho_owner;
ALTER TABLE ingest.source_assets DROP CONSTRAINT source_assets_provider_check;
ALTER TABLE ingest.source_assets ADD CONSTRAINT source_assets_provider_check CHECK(provider IN ('ndl','kokusho','krm'));
ALTER TABLE dict.source_entries DROP CONSTRAINT source_entries_ocr_status_check;
ALTER TABLE dict.source_entries ADD CONSTRAINT source_entries_ocr_status_check CHECK(ocr_status IN ('uncorrected','corrected','human_verified','not_applicable'));
ALTER TABLE dict.forms DROP CONSTRAINT forms_form_type_check;
ALTER TABLE dict.forms ADD CONSTRAINT forms_form_type_check CHECK(form_type IN ('headword','variant','historical_kana','modern_kana','inflected','source_entry_id','headword_character'));
CREATE TABLE ingest.extraction_errors(
 run_id text NOT NULL REFERENCES ingest.extraction_runs,
 ordinal integer NOT NULL CHECK(ordinal>0),
 reason text NOT NULL,
 payload jsonb NOT NULL,
 PRIMARY KEY(run_id,ordinal)
);
GRANT SELECT,INSERT ON ingest.extraction_errors TO kokusho_etl;
GRANT SELECT ON ingest.extraction_errors TO kokusho_publisher;
RESET ROLE;
