CREATE EXTENSION IF NOT EXISTS pgroonga WITH SCHEMA public;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE ROLE kokusho_owner NOLOGIN;
CREATE ROLE kokusho_anon NOLOGIN;
CREATE ROLE kokusho_authenticator LOGIN NOINHERIT;
CREATE ROLE kokusho_etl LOGIN;
CREATE ROLE kokusho_publisher LOGIN;
GRANT kokusho_anon TO kokusho_authenticator;
CREATE SCHEMA ingest AUTHORIZATION kokusho_owner;
CREATE SCHEMA dict AUTHORIZATION kokusho_owner;
CREATE SCHEMA published AUTHORIZATION kokusho_owner;
CREATE SCHEMA api AUTHORIZATION kokusho_owner;
GRANT CREATE ON SCHEMA public TO kokusho_owner;
SET ROLE kokusho_owner;
ALTER DEFAULT PRIVILEGES REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
REVOKE ALL ON SCHEMA ingest, dict, published, api FROM PUBLIC;

CREATE TABLE ingest.source_assets (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  provider text NOT NULL CHECK (provider IN ('ndl','kokusho')),
  external_id text NOT NULL,
  edition_label text NOT NULL,
  manifest jsonb NOT NULL,
  rights_status text NOT NULL CHECK (rights_status IN ('pending_review','approved','rejected')),
  rights_checked_at timestamptz,
  rights_checked_by text,
  sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
  acquired_at timestamptz NOT NULL,
  UNIQUE(provider,external_id,edition_label,sha256)
);
CREATE TABLE ingest.pages (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  asset_id bigint NOT NULL REFERENCES ingest.source_assets,
  provider_page_key text NOT NULL,
  seq integer NOT NULL CHECK(seq > 0),
  raw_text text NOT NULL,
  layout_json jsonb NOT NULL,
  image_width integer,
  image_height integer,
  canvas_id text,
  UNIQUE(asset_id,provider_page_key)
);
CREATE TABLE ingest.extraction_runs (
  id text PRIMARY KEY,
  asset_id bigint NOT NULL REFERENCES ingest.source_assets,
  parser_version text NOT NULL,
  schema_version integer NOT NULL,
  parameters jsonb NOT NULL,
  state text NOT NULL CHECK(state IN ('extracted','validated','reviewed','failed')),
  error text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE ingest.candidates (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  run_id text NOT NULL REFERENCES ingest.extraction_runs,
  source_entry_key text NOT NULL,
  payload jsonb NOT NULL,
  payload_hash text NOT NULL,
  review_status text NOT NULL DEFAULT 'pending' CHECK(review_status IN ('pending','approved','rejected')),
  reviewer text,
  reviewed_at timestamptz,
  UNIQUE(run_id,source_entry_key)
);
CREATE TABLE dict.works (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  title text NOT NULL,
  author text,
  source_key text NOT NULL UNIQUE
);
CREATE TABLE dict.editions (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  work_id bigint NOT NULL REFERENCES dict.works,
  asset_id bigint NOT NULL REFERENCES ingest.source_assets,
  provider text NOT NULL,
  external_id text NOT NULL,
  edition_label text NOT NULL,
  year_from integer,
  year_to integer,
  rights jsonb NOT NULL,
  source_url text NOT NULL,
  catalog_url text NOT NULL,
  iiif_manifest_url text,
  UNIQUE(provider,external_id,edition_label),
  CHECK(year_from IS NULL OR year_to IS NULL OR year_from <= year_to)
);
CREATE TABLE dict.lexemes (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  stable_key text NOT NULL UNIQUE,
  headword text NOT NULL CHECK(headword <> ''),
  reading text,
  part_of_speech text,
  status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','approved','withdrawn'))
);
CREATE TABLE dict.source_entries (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  edition_id bigint NOT NULL REFERENCES dict.editions,
  lexeme_id bigint NOT NULL REFERENCES dict.lexemes,
  source_entry_key text NOT NULL,
  headword_original text NOT NULL,
  reading_original text,
  original_text text NOT NULL,
  ocr_status text NOT NULL CHECK(ocr_status IN ('uncorrected','corrected','human_verified')),
  candidate_id bigint NOT NULL REFERENCES ingest.candidates,
  UNIQUE(edition_id,source_entry_key)
);
CREATE TABLE dict.forms (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  lexeme_id bigint NOT NULL REFERENCES dict.lexemes,
  form_original text NOT NULL,
  form_nfc text NOT NULL,
  form_type text NOT NULL CHECK(form_type IN ('headword','variant','historical_kana','modern_kana','inflected')),
  source_entry_id bigint NOT NULL REFERENCES dict.source_entries,
  UNIQUE(lexeme_id,form_original,form_type)
);
CREATE TABLE dict.citations (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  edition_id bigint NOT NULL REFERENCES dict.editions,
  page_id bigint NOT NULL REFERENCES ingest.pages,
  span_start integer NOT NULL CHECK(span_start >= 0),
  span_end integer NOT NULL CHECK(span_end > span_start),
  quote text NOT NULL,
  quote_sha256 text NOT NULL,
  bbox jsonb,
  coordinate_system text NOT NULL DEFAULT 'original_image_pixels',
  canvas_id text,
  source_url text NOT NULL,
  verified boolean NOT NULL DEFAULT false,
  UNIQUE(edition_id,page_id,span_start,span_end)
);
CREATE TABLE dict.source_senses (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  source_entry_id bigint NOT NULL REFERENCES dict.source_entries,
  ordinal integer NOT NULL CHECK(ordinal > 0),
  source_label text,
  definition_original text NOT NULL,
  UNIQUE(source_entry_id,ordinal)
);
CREATE TABLE dict.senses (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  lexeme_id bigint NOT NULL REFERENCES dict.lexemes,
  source_sense_id bigint NOT NULL UNIQUE REFERENCES dict.source_senses,
  definition_modern text NOT NULL CHECK(definition_modern <> ''),
  ordinal integer NOT NULL CHECK(ordinal > 0),
  review_status text NOT NULL CHECK(review_status IN ('draft','approved','withdrawn')),
  reviewer text,
  version integer NOT NULL DEFAULT 1,
  era_from integer,
  era_to integer
);
CREATE TABLE dict.sense_evidence (
  sense_id bigint NOT NULL REFERENCES dict.senses,
  source_sense_id bigint NOT NULL REFERENCES dict.source_senses,
  citation_id bigint NOT NULL REFERENCES dict.citations,
  relation text NOT NULL CHECK(relation IN ('supports','disagrees','partial')),
  verified boolean NOT NULL DEFAULT false,
  PRIMARY KEY(sense_id,source_sense_id,citation_id)
);
CREATE TABLE dict.examples (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  lexeme_id bigint NOT NULL REFERENCES dict.lexemes,
  sense_id bigint REFERENCES dict.senses,
  quote text NOT NULL,
  context_left text,
  context_right text,
  citation_id bigint NOT NULL REFERENCES dict.citations,
  era_from integer,
  era_to integer,
  review_status text NOT NULL DEFAULT 'draft' CHECK(review_status IN ('draft','approved','withdrawn'))
);
CREATE TABLE dict.revisions (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  entity_type text NOT NULL,
  entity_id text NOT NULL,
  old_value jsonb,
  new_value jsonb NOT NULL,
  reason text NOT NULL,
  editor text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE ingest.releases (
  id text PRIMARY KEY,
  snapshot jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  reason text NOT NULL
);
CREATE TABLE published.entry_documents (
  lexeme_id bigint PRIMARY KEY,
  headword text NOT NULL,
  reading text,
  part_of_speech text,
  forms text[] NOT NULL,
  summary text NOT NULL,
  search_text text NOT NULL,
  sort_key text NOT NULL,
  source_count integer NOT NULL CHECK(source_count >= 1)
);
CREATE TABLE published.entry_details (
  lexeme_id bigint PRIMARY KEY REFERENCES published.entry_documents ON DELETE CASCADE,
  detail jsonb NOT NULL
);
CREATE TABLE published.example_documents (
  example_id bigint PRIMARY KEY,
  lexeme_id bigint NOT NULL REFERENCES published.entry_documents,
  quote text NOT NULL,
  search_text text NOT NULL,
  detail jsonb NOT NULL
);
CREATE TABLE published.sources (id bigint PRIMARY KEY, detail jsonb NOT NULL);
CREATE TABLE published.release_info (
  singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
  detail jsonb NOT NULL
);
INSERT INTO published.release_info VALUES(true, '{"version":"unpublished","entry_count":0,"sense_count":0,"example_count":0,"sources":[],"published_at":null,"schema_version":1}');
CREATE TABLE public.synonyms (target text PRIMARY KEY, normalized text NOT NULL);
CREATE INDEX pgroonga_synonyms_index ON public.synonyms
 USING pgroonga(target pgroonga_text_term_search_ops_v2) INCLUDE(normalized);
RESET ROLE;
REVOKE CREATE ON SCHEMA public FROM kokusho_owner;
