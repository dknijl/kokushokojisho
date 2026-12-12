SET ROLE kokusho_owner;
CREATE TABLE published.provisional_releases(source_id text PRIMARY KEY REFERENCES published.ocr_sources(id),artifact_id text NOT NULL,detail jsonb NOT NULL);
GRANT SELECT,INSERT,UPDATE,DELETE ON published.provisional_releases TO kokusho_publisher;
RESET ROLE;
