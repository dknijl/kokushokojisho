SET ROLE kokusho_owner;
ALTER TABLE ingest.candidates ADD COLUMN review_hash text;
RESET ROLE;
