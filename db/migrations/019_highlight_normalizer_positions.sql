SET ROLE kokusho_owner;
-- PGroonga 4.1.1 NormalizerTable loses source offsets on some OCR strings,
-- including in the byte-position API. Apply the one-codepoint variant map
-- first, preserving character counts, then use the default NFKC matcher.
CREATE OR REPLACE FUNCTION published.match_positions(body text,q text,mode text,idx text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE prepared text; targets text; replacements text; keywords text[];
BEGIN
 IF q IS NULL OR q='' OR body IS NULL OR body='' THEN RETURN '[]'::jsonb; END IF;
 prepared:=published.prepare_query(q,mode,1,0);
 SELECT n.targets,n.replacements INTO targets,replacements FROM published.lookup_normalization n WHERE singleton;
 SELECT array_agg(translate(keyword,targets,replacements)) INTO keywords FROM unnest(public.pgroonga_query_extract_keywords(prepared)) keyword;
 RETURN coalesce(to_jsonb(public.pgroonga_match_positions_character(translate(body,targets,replacements),coalesce(keywords,ARRAY[]::text[]))),'[]'::jsonb);
END $$;
RESET ROLE;
