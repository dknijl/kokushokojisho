-- Allocate limited space to long matches across the text, then restore reading order.
SET ROLE kokusho_owner;
CREATE OR REPLACE FUNCTION api.lookup_text(q text,max_candidates integer DEFAULT 3)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE envelope jsonb; budget integer; result jsonb;
BEGIN
 PERFORM published.validate_lookup(q,1024,max_candidates,5);
 envelope := published.lookup_envelope(q)||jsonb_build_object('matches','[]'::jsonb,'truncated',false);
 budget := 250000-octet_length(envelope::text);
 WITH ranked AS (
   SELECT *,row_number() OVER(PARTITION BY start_pos,end_pos ORDER BY exact_rank,entry_id) rn
   FROM published.lookup_candidates(q,0,char_length(q)-1)
 ), spans AS (
   SELECT start_pos,end_pos,jsonb_build_object(
     'start',start_pos,'end',end_pos,'surface',surface,
     'candidates',jsonb_agg(candidate ORDER BY rn) FILTER(WHERE rn<=max_candidates),
     'truncated',max(rn)>max_candidates) AS item
   FROM ranked GROUP BY start_pos,end_pos,surface
   ORDER BY end_pos-start_pos DESC,start_pos LIMIT 257
 ), sized AS (
   SELECT *,row_number() OVER priority AS position,
     sum(octet_length(item::text)+2) OVER priority - 2 AS bytes
   FROM spans WINDOW priority AS (ORDER BY end_pos-start_pos DESC,start_pos)
 ), chosen AS (
   SELECT *,position<=256 AND bytes<=budget AS keep FROM sized
 )
 SELECT envelope||jsonb_build_object(
   'matches',coalesce(jsonb_agg(item ORDER BY start_pos,end_pos DESC) FILTER(WHERE keep),'[]'::jsonb),
   'truncated',coalesce(bool_or(NOT keep),false))
 INTO result FROM chosen;
 RETURN result;
END $$;
RESET ROLE;
