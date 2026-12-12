SET ROLE kokusho_owner;
CREATE OR REPLACE FUNCTION published.match_positions(body text,q text,mode text,idx text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE prepared text;
BEGIN
 IF q IS NULL OR q='' THEN RETURN '[]'::jsonb; END IF;
 prepared:=published.prepare_query(q,mode,1,0);
 RETURN coalesce(to_jsonb(public.pgroonga_match_positions_character(body,public.pgroonga_query_extract_keywords(prepared),idx::cstring)),'[]'::jsonb);
END $$;
RESET ROLE;
