SET ROLE kokusho_owner;
-- PGroonga 4.1.1 character offsets fail on some NFKC/NormalizerTable OCR.
-- Its byte offsets retain the original UTF-8 positions; convert those ourselves.
CREATE OR REPLACE FUNCTION published.match_positions(body text,q text,mode text,idx text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE prepared text; hit integer[]; encoded bytea; positions integer[]; result jsonb:='[]';
BEGIN
 IF q IS NULL OR q='' THEN RETURN result; END IF;
 prepared:=published.prepare_query(q,mode,1,0);encoded:=convert_to(body,'UTF8');
 positions:=public.pgroonga_match_positions_byte(body,public.pgroonga_query_extract_keywords(prepared),idx::cstring);
 IF cardinality(positions)=0 THEN RETURN result; END IF;
 FOREACH hit SLICE 1 IN ARRAY positions LOOP
 result:=result||jsonb_build_array(jsonb_build_array(
 char_length(convert_from(substring(encoded FROM 1 FOR hit[1]),'UTF8')),
 char_length(convert_from(substring(encoded FROM hit[1]+1 FOR hit[2]),'UTF8'))));
 END LOOP;
 RETURN result;
END $$;
RESET ROLE;
