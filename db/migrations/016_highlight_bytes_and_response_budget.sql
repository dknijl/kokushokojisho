SET ROLE kokusho_owner;
-- PGroonga 4.1.1 character offsets fail on some NFKC/NormalizerTable OCR.
-- Its byte offsets retain the original UTF-8 positions; convert those ourselves.
CREATE OR REPLACE FUNCTION published.match_positions(body text,q text,mode text,idx text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE prepared text; hit integer[]; encoded bytea; result jsonb:='[]';
BEGIN
 IF q IS NULL OR q='' THEN RETURN result; END IF;
 prepared:=published.prepare_query(q,mode,1,0);encoded:=convert_to(body,'UTF8');
 FOREACH hit SLICE 1 IN ARRAY public.pgroonga_match_positions_byte(body,public.pgroonga_query_extract_keywords(prepared),idx::cstring) LOOP
 result:=result||jsonb_build_array(jsonb_build_array(
 char_length(convert_from(substring(encoded FROM 1 FOR hit[1]),'UTF8')),
 char_length(convert_from(substring(encoded FROM hit[1]+1 FOR hit[2]),'UTF8'))));
 END LOOP;
 RETURN result;
END $$;
CREATE OR REPLACE FUNCTION published.bounded_groups(value jsonb,field text,budget integer DEFAULT 250000) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE available integer; kept jsonb;
BEGIN
 available:=budget-octet_length((value-field)::text)-length(field)-32;
 WITH sizes AS (SELECT v,n,sum(octet_length(v::text)+2) OVER(ORDER BY n) bytes FROM jsonb_array_elements(value->field) WITH ORDINALITY t(v,n))
 SELECT coalesce(jsonb_agg(v ORDER BY n),'[]'::jsonb) INTO kept FROM sizes WHERE bytes<=available;
 RETURN jsonb_set(value,ARRAY[field],kept)||jsonb_build_object('truncated',coalesce((value->>'truncated')::boolean,false) OR jsonb_array_length(kept)<jsonb_array_length(value->field));
END $$;
RESET ROLE;
