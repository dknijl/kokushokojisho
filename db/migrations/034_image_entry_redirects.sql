-- Preserve old dictionary URLs and the full, unmodified OCR search snapshot.
SET ROLE kokusho_owner;
SELECT pg_advisory_xact_lock(724019);
CREATE TABLE published.entry_redirects (
  previous_id bigint PRIMARY KEY,
  current_id bigint NOT NULL REFERENCES published.entry_details(lexeme_id),
  previous_detail jsonb NOT NULL,
  previous_document jsonb NOT NULL,
  previous_forms jsonb NOT NULL,
  audit jsonb NOT NULL,
  CHECK (previous_id <> current_id AND previous_detail->>'id'=previous_id::text
         AND previous_document->>'lexeme_id'=previous_id::text)
);
GRANT SELECT,INSERT ON published.entry_redirects TO kokusho_publisher;
GRANT SELECT(previous_id,current_id) ON published.entry_redirects TO kokusho_anon;

ALTER FUNCTION api.get_entry(text,text,text) SET SCHEMA published;
CREATE FUNCTION api.get_entry(entry_id text,q text DEFAULT '',query_mode text DEFAULT 'literal') RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE replacement bigint;
BEGIN
 IF entry_id IS NULL OR entry_id !~ '^[1-9][0-9]{0,18}$' OR entry_id::numeric>9223372036854775807 THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='invalid entry_id';
 END IF;
 SELECT current_id INTO replacement FROM published.entry_redirects WHERE previous_id=entry_id::bigint;
 IF FOUND THEN
    RETURN published.get_entry(replacement::text,q,query_mode)||jsonb_build_object('previous_entry_id',entry_id);
 END IF;
 RETURN published.get_entry(entry_id,q,query_mode);
END $$;
REVOKE ALL ON FUNCTION api.get_entry(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION api.get_entry(text,text,text) TO kokusho_anon;
RESET ROLE;
NOTIFY pgrst,'reload schema';
