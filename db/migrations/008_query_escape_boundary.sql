SET ROLE kokusho_owner;
CREATE OR REPLACE FUNCTION published.prepare_query(q text,query_mode text,page_size integer,page_offset integer)
RETURNS text LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE escaped text;
BEGIN
  IF query_mode='query' AND (char_length(q)-char_length(rtrim(q,E'\\'))) % 2 = 1 THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='unfinished query escape';
  END IF;
  escaped:=published.validate_query(q,query_mode,page_size,page_offset);
  RETURN CASE WHEN query_mode='literal' THEN '"'||escaped||'"' ELSE escaped END;
END $$;
RESET ROLE;
