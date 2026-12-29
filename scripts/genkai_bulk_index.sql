-- Load with COPY in the candidate database only.
BEGIN;
DO $$
BEGIN
    IF current_database() <> 'kojimaru_ocr_candidates_dot' THEN
        RAISE EXCEPTION 'Expected the isolated OCR candidate database';
    END IF;
END $$;

CREATE TABLE ocr_candidate.genkai_whole_index (
    index_id text PRIMARY KEY CHECK (index_id ~ '^GENKAI:[0-9]{6}$'),
    published_id text UNIQUE NOT NULL CHECK (published_id ~ '^[0-9]+$'),
    page integer NOT NULL CHECK (page > 0),
    headword text NOT NULL,
    reading text NOT NULL,
    published_senses integer NOT NULL CHECK (published_senses >= 0),
    isolated_verified boolean NOT NULL,
    state text NOT NULL,
    label text NOT NULL,
    reason text,
    raw_ocr_quote text NOT NULL,
    citations jsonb NOT NULL CHECK (jsonb_typeof(citations) = 'array'),
    proof jsonb,
    scan_url text NOT NULL,
    canvas_id text NOT NULL,
    CHECK (
        (state = 'published' AND published_senses > 0 AND raw_ocr_quote = '')
        OR (state = 'source_only' AND published_senses = 0 AND raw_ocr_quote = '')
        OR (state IN ('prior_anchor', 'receipted_regions') AND published_senses = 0
            AND raw_ocr_quote <> '' AND jsonb_array_length(citations) > 0)
    )
);

-- @copy-whole-index@

DO $$
BEGIN
    IF (SELECT count(*) FROM ocr_candidate.genkai_whole_index) <> 39409 THEN
        RAISE EXCEPTION 'Incomplete Genkai index import';
    END IF;
END $$;

CREATE INDEX genkai_whole_index_headword_idx ON ocr_candidate.genkai_whole_index (headword);
CREATE INDEX genkai_whole_index_reading_idx ON ocr_candidate.genkai_whole_index (reading);
CREATE INDEX genkai_whole_index_ocr_idx
    ON ocr_candidate.genkai_whole_index USING pgroonga (raw_ocr_quote)
    WHERE published_senses = 0 AND raw_ocr_quote <> '';

CREATE FUNCTION api.get_genkai_index_candidate(index_key text)
RETURNS SETOF ocr_candidate.genkai_whole_index
LANGUAGE sql STABLE SECURITY INVOKER SET search_path = pg_catalog, ocr_candidate, public AS $$
    SELECT * FROM ocr_candidate.genkai_whole_index WHERE index_id = index_key;
$$;

CREATE FUNCTION api.search_genkai_index_candidates(q text, page_size integer DEFAULT 50, page_offset integer DEFAULT 0)
RETURNS SETOF ocr_candidate.genkai_whole_index
LANGUAGE sql STABLE SECURITY INVOKER SET search_path = pg_catalog, ocr_candidate, public AS $$
    SELECT i.*
    FROM ocr_candidate.genkai_whole_index i
    WHERE nullif(trim(q), '') IS NOT NULL AND i.published_senses = 0
      AND (i.index_id = q OR i.headword = q OR i.reading = q OR (i.raw_ocr_quote <> '' AND i.raw_ocr_quote &@ q))
    ORDER BY CASE WHEN i.index_id = q THEN 0 WHEN i.headword = q OR i.reading = q THEN 1 ELSE 2 END,
             i.index_id
    LIMIT greatest(1, least(page_size, 100)) OFFSET greatest(page_offset, 0);
$$;

REVOKE ALL ON ocr_candidate.genkai_whole_index FROM PUBLIC;
REVOKE EXECUTE ON FUNCTION api.get_genkai_index_candidate(text),
    api.search_genkai_index_candidates(text, integer, integer) FROM PUBLIC;
GRANT SELECT ON ocr_candidate.genkai_whole_index TO kokusho_anon;
GRANT EXECUTE ON FUNCTION api.get_genkai_index_candidate(text),
    api.search_genkai_index_candidates(text, integer, integer) TO kokusho_anon;
NOTIFY pgrst, 'reload schema';
COMMIT;
