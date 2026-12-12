-- Give the first candidate of each long word space before spending the
-- response budget on its homophones. Keep the original ordering on return.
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
   SELECT start_pos,end_pos,surface,max(rn) AS total,
          jsonb_agg(candidate ORDER BY rn) FILTER(WHERE rn<=max_candidates) AS options,
          row_number() OVER (ORDER BY end_pos-start_pos DESC,start_pos) AS priority
   FROM ranked GROUP BY start_pos,end_pos,surface
   ORDER BY end_pos-start_pos DESC,start_pos LIMIT 257
 ), sized AS (
   SELECT start_pos,end_pos,surface,total,priority,candidate,n,
     sum(octet_length(candidate::text)+2+
         CASE WHEN n=1 THEN octet_length(jsonb_build_object(
           'start',start_pos,'end',end_pos,'surface',surface,
           'candidates','[]'::jsonb,'truncated',false)::text) ELSE 0 END)
       OVER (ORDER BY (end_pos-start_pos=1),n,priority) - 2 AS bytes
   FROM spans CROSS JOIN LATERAL jsonb_array_elements(options) WITH ORDINALITY AS c(candidate,n)
 ), chosen AS (
   SELECT *,priority<=256 AND bytes<=budget AS keep FROM sized
 ), items AS (
   SELECT start_pos,end_pos,bool_or(NOT keep) AS omitted,bool_or(keep) AS visible,
     jsonb_build_object('start',start_pos,'end',end_pos,'surface',surface,
       'candidates',jsonb_agg(candidate ORDER BY n) FILTER(WHERE keep),
       'truncated',count(*) FILTER(WHERE keep)<total) AS item
   FROM chosen GROUP BY start_pos,end_pos,surface,total
 )
 SELECT envelope||jsonb_build_object(
   'matches',coalesce(jsonb_agg(item ORDER BY start_pos,end_pos DESC) FILTER(WHERE visible),'[]'::jsonb),
   'truncated',coalesce(bool_or(omitted),false))
 INTO result FROM items;
 RETURN result;
END $$;
RESET ROLE;
