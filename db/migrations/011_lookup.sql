SET ROLE kokusho_owner;
-- Derived only from the current public snapshot. No ingest/dict access by anon.
CREATE TABLE published.lookup_forms (
 lexeme_id bigint NOT NULL REFERENCES published.entry_details(lexeme_id) ON DELETE CASCADE,
 surface text NOT NULL CHECK(char_length(surface) BETWEEN 1 AND 32),
 match_key text COLLATE "C" NOT NULL CHECK(char_length(match_key) BETWEEN 1 AND 64),
 form_type text NOT NULL,conjugation text,provenance jsonb NOT NULL DEFAULT '{}',
 UNIQUE NULLS NOT DISTINCT(lexeme_id,surface,form_type,conjugation)
);
CREATE INDEX lookup_forms_match_key_idx ON published.lookup_forms(match_key);
CREATE TABLE published.lookup_normalization(singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),targets text NOT NULL,replacements text NOT NULL);
INSERT INTO published.lookup_normalization SELECT true,string_agg(target,'' ORDER BY target COLLATE "C"),string_agg(normalized,'' ORDER BY target COLLATE "C") FROM public.synonyms WHERE char_length(target)=1 AND char_length(normalized)=1;
CREATE FUNCTION published.word_key(q text) RETURNS text LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT translate(normalize(q,NFC),targets,replacements) FROM published.lookup_normalization WHERE singleton
$$;
CREATE FUNCTION published.lookup_envelope(q text) RETURNS jsonb LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('api_version','1','dataset_version',detail->>'version','query',q,'offset_unit','unicode_codepoint') FROM published.release_info WHERE singleton
$$;
CREATE FUNCTION published.validate_lookup(q text,maximum integer,n integer,cap integer) RETURNS void LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 IF q IS NULL OR char_length(q) NOT BETWEEN 1 AND maximum OR octet_length(q)>maximum*4 OR n IS NULL OR n NOT BETWEEN 1 AND cap THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Invalid lookup input or candidate limit'; END IF;
END $$;
CREATE FUNCTION published.lookup_candidates(q text,lo integer,hi integer,required_position integer DEFAULT NULL)
RETURNS TABLE(start_pos integer,end_pos integer,surface text,entry_id bigint,candidate jsonb,exact_rank integer)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH spans AS MATERIALIZED (
 SELECT s,e,substring(q FROM s+1 FOR e-s) surface FROM generate_series(lo,hi) starts(s)
 CROSS JOIN LATERAL generate_series(CASE WHEN required_position IS NULL THEN s+1 ELSE required_position+1 END,least(char_length(q),s+32)) ends(e)
 ), keys AS MATERIALIZED (SELECT spans.*,published.word_key(surface) k FROM spans WHERE surface !~ E'[\n\r]'),
 matches AS (
 SELECT DISTINCT ON(k.s,k.e,f.lexeme_id) k.s,k.e,k.surface,f.lexeme_id,f.form_type,f.conjugation,f.surface registered,d.detail,
 CASE WHEN k.surface=f.surface THEN 0 ELSE 1 END exact_rank
 FROM keys k JOIN published.lookup_forms f ON f.match_key=k.k JOIN published.entry_details d USING(lexeme_id)
 ORDER BY k.s,k.e,f.lexeme_id,exact_rank,(f.form_type='inflected'),f.surface COLLATE "C"
 ) SELECT s,e,m.surface,lexeme_id,
 jsonb_build_object('entry_id',lexeme_id::text,'surface',m.surface,'start',s,'end',e,'headword',detail->>'headword','reading',detail->>'reading',
 'part_of_speech',detail->>'part_of_speech','form_type',form_type,'conjugation',conjugation,'match_type',CASE WHEN exact_rank=0 THEN 'exact_surface' ELSE 'normalized' END,
 'senses',coalesce((SELECT jsonb_agg(jsonb_build_object('sense_id',sense->>'id','definition',left(sense->>'definition_modern',600),'review_status',sense->>'review_status',
 'citations',coalesce((SELECT jsonb_agg(c) FROM (SELECT c FROM jsonb_array_elements(sense->'citations') c LIMIT 1) x),'[]'::jsonb))) FROM (SELECT sense FROM jsonb_array_elements(detail->'senses') sense LIMIT 1) z),'[]'::jsonb),
 'has_more_senses',jsonb_array_length(detail->'senses')>1,'entry_url','/entries/'||lexeme_id::text),exact_rank
 FROM matches m
$$;
CREATE FUNCTION api.lookup_word(q text,max_candidates integer DEFAULT 10) RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE found jsonb;
BEGIN
 PERFORM published.validate_lookup(q,64,max_candidates,20);
 SELECT coalesce(jsonb_agg(candidate ORDER BY exact_rank,entry_id),'[]'::jsonb) INTO found FROM (
 SELECT * FROM published.lookup_candidates(q,0,0) WHERE end_pos=char_length(q) ORDER BY exact_rank,entry_id LIMIT max_candidates+1) x;
 RETURN published.lookup_envelope(q)||jsonb_build_object('candidates',(SELECT coalesce(jsonb_agg(v),'[]'::jsonb) FROM jsonb_array_elements(found) WITH ORDINALITY t(v,n) WHERE n<=max_candidates),'truncated',jsonb_array_length(found)>max_candidates);
END $$;
CREATE FUNCTION api.lookup_at(q text,"position" integer DEFAULT 0,max_candidates integer DEFAULT 10) RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE found jsonb;
BEGIN
 PERFORM published.validate_lookup(q,128,max_candidates,20);
 IF "position" IS NULL OR "position"<0 OR "position">=char_length(q) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Position outside text'; END IF;
 SELECT coalesce(jsonb_agg(candidate ORDER BY end_pos-start_pos DESC,exact_rank,start_pos,entry_id),'[]'::jsonb) INTO found FROM (
 SELECT * FROM published.lookup_candidates(q,greatest(0,"position"-31),"position","position") ORDER BY end_pos-start_pos DESC,exact_rank,start_pos,entry_id LIMIT max_candidates+1) x;
 RETURN published.lookup_envelope(q)||jsonb_build_object('position',"position",'candidates',(SELECT coalesce(jsonb_agg(v),'[]'::jsonb) FROM jsonb_array_elements(found) WITH ORDINALITY t(v,n) WHERE n<=max_candidates),'truncated',jsonb_array_length(found)>max_candidates);
END $$;
CREATE FUNCTION api.lookup_text(q text,max_candidates integer DEFAULT 3) RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE found jsonb;
BEGIN
 PERFORM published.validate_lookup(q,1024,max_candidates,5);
 WITH ranked AS (SELECT *,row_number() OVER(PARTITION BY start_pos,end_pos ORDER BY exact_rank,entry_id) rn FROM published.lookup_candidates(q,0,char_length(q)-1)),
 spans AS (SELECT start_pos,end_pos,surface,jsonb_agg(candidate ORDER BY rn) FILTER(WHERE rn<=max_candidates) candidates,max(rn)>max_candidates truncated FROM ranked GROUP BY start_pos,end_pos,surface ORDER BY start_pos,end_pos DESC LIMIT 257)
 SELECT coalesce(jsonb_agg(jsonb_build_object('start',start_pos,'end',end_pos,'surface',surface,'candidates',candidates,'truncated',truncated) ORDER BY start_pos,end_pos DESC),'[]'::jsonb) INTO found FROM spans;
 RETURN published.lookup_envelope(q)||jsonb_build_object('matches',(SELECT coalesce(jsonb_agg(v),'[]'::jsonb) FROM jsonb_array_elements(found) WITH ORDINALITY t(v,n) WHERE n<=256),'truncated',jsonb_array_length(found)>256);
END $$;
CREATE FUNCTION api.lookup_batch(items jsonb,max_candidates integer DEFAULT 5) RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE item jsonb; seen text[]:='{}'; total integer:=0; results jsonb:='[]'; response jsonb;
BEGIN
 IF items IS NULL OR jsonb_typeof(items)<>'array' OR jsonb_array_length(items) NOT BETWEEN 1 AND 32 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Expected 1 to 32 items'; END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(items) LOOP
 IF jsonb_typeof(item)<>'object' OR jsonb_typeof(item->'key') IS DISTINCT FROM 'string' OR length(item->>'key') NOT BETWEEN 1 AND 64 OR item->>'key'=ANY(seen) OR jsonb_typeof(item->'q') IS DISTINCT FROM 'string' OR (item-'key'-'q'-'position')<>'{}'::jsonb THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Invalid or duplicate batch item'; END IF;
 seen:=array_append(seen,item->>'key');total:=total+length(item->>'q');
 PERFORM published.validate_lookup(item->>'q',CASE WHEN item?'position' THEN 128 ELSE 64 END,max_candidates,20);
 IF item?'position' AND (jsonb_typeof(item->'position') IS DISTINCT FROM 'number' OR (item->>'position') !~ '^[0-9]{1,3}$' OR (item->>'position')::int>=length(item->>'q')) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Invalid batch position'; END IF;
 END LOOP;
 IF total>2048 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batch text exceeds limit'; END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(items) LOOP
 response:=CASE WHEN item?'position' THEN api.lookup_at(item->>'q',(item->>'position')::int,max_candidates) ELSE api.lookup_word(item->>'q',max_candidates) END;
 results:=results||jsonb_build_array(jsonb_build_object('key',item->>'key','candidates',response->'candidates','truncated',response->'truncated'));
 END LOOP;
 RETURN (published.lookup_envelope('')-'query'-'offset_unit')||jsonb_build_object('results',results);
END $$;
GRANT SELECT ON published.lookup_forms,published.lookup_normalization TO kokusho_anon,kokusho_publisher;
GRANT INSERT,UPDATE,DELETE ON published.lookup_forms TO kokusho_publisher;
GRANT EXECUTE ON FUNCTION published.word_key(text),published.lookup_envelope(text),published.validate_lookup(text,integer,integer,integer),published.lookup_candidates(text,integer,integer,integer) TO kokusho_anon,kokusho_publisher;
GRANT EXECUTE ON FUNCTION api.lookup_word(text,integer),api.lookup_at(text,integer,integer),api.lookup_text(text,integer),api.lookup_batch(jsonb,integer) TO kokusho_anon;
RESET ROLE;
NOTIFY pgrst,'reload schema';
