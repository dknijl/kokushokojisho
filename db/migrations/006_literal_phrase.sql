SET ROLE kokusho_owner;
ALTER FUNCTION published.prepare_query(text,text,integer,integer) RENAME TO validate_query;
-- pgroonga_query_escape does not escape the keyword OR. Wrapping its escaped
-- result in quotes makes literal mode one phrase, including whitespace.
CREATE FUNCTION published.prepare_query(q text,query_mode text,page_size integer,page_offset integer)
RETURNS text LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE escaped text;
BEGIN
  escaped:=published.validate_query(q,query_mode,page_size,page_offset);
  RETURN CASE WHEN query_mode='literal' THEN '"'||escaped||'"' ELSE escaped END;
END $$;
GRANT EXECUTE ON FUNCTION published.prepare_query(text,text,integer,integer) TO kokusho_anon;
RESET ROLE;
