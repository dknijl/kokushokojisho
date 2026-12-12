-- Carry source attribution and separate image rights into every lookup RPC.
SET ROLE kokusho_owner;
ALTER TABLE ingest.source_assets DROP CONSTRAINT source_assets_provider_check;
ALTER TABLE ingest.source_assets ADD CONSTRAINT source_assets_provider_check CHECK(provider IN ('ndl','kokusho','krm','ninjal'));
-- Dataset releases may describe structured indexes without an OCR source of their own.
ALTER TABLE published.provisional_releases DROP CONSTRAINT provisional_releases_source_id_fkey;
CREATE OR REPLACE FUNCTION published.lookup_candidates(q text,lo integer,hi integer,required_position integer DEFAULT NULL)
RETURNS TABLE(start_pos integer,end_pos integer,surface text,entry_id bigint,candidate jsonb,exact_rank integer)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH spans AS MATERIALIZED (
 SELECT s,e,substring(q FROM s+1 FOR e-s) surface FROM generate_series(lo,hi) starts(s)
 CROSS JOIN LATERAL generate_series(CASE WHEN required_position IS NULL THEN s+1 ELSE required_position+1 END,least(char_length(q),s+32)) ends(e)
 ), surfaces AS MATERIALIZED (SELECT DISTINCT surface FROM spans WHERE surface !~ E'[\n\r]'),
 keys AS MATERIALIZED (SELECT surface,translate(normalize(surface,NFC),targets,replacements) k FROM surfaces CROSS JOIN published.lookup_normalization),
 matches AS MATERIALIZED (
 SELECT DISTINCT ON(k.surface,f.lexeme_id) k.surface,f.lexeme_id,f.form_type,f.conjugation,d.detail,
 CASE WHEN k.surface=f.surface THEN 0 ELSE 1 END exact_rank
 FROM keys k JOIN published.lookup_forms f ON f.match_key=k.k JOIN published.entry_details d USING(lexeme_id)
 ORDER BY k.surface,f.lexeme_id,exact_rank,CASE f.form_type WHEN 'headword' THEN 0 WHEN 'inflected' THEN 2 ELSE 1 END,f.form_type COLLATE "C",f.surface COLLATE "C"
 ), documents AS MATERIALIZED (SELECT m.surface,lexeme_id,
 jsonb_build_object('entry_id',lexeme_id::text,'surface',m.surface,'headword',detail->>'headword','reading',detail->>'reading',
 'part_of_speech',detail->>'part_of_speech','form_type',form_type,'conjugation',conjugation,'match_type',CASE WHEN exact_rank=0 THEN 'exact_surface' ELSE 'normalized' END,
 'senses',coalesce((SELECT jsonb_agg(jsonb_build_object('sense_id',sense->>'id','definition',left(coalesce(nullif(sense->>'definition_modern',''),sense->>'definition_original'),600),'review_status',sense->>'review_status','definition_kind',CASE WHEN coalesce(sense->>'definition_modern','')='' THEN 'original' ELSE 'modern' END,
 'citations',coalesce((SELECT jsonb_agg(jsonb_strip_nulls(jsonb_build_object('source_id',c->>'source_id','title',c->>'title','edition_label',c->>'edition_label','page',c->'page','source_url',c->>'source_url','rights',c->'rights','attribution',c->'attribution','image_rights',c->'image_rights'))) FROM (SELECT c FROM jsonb_array_elements(sense->'citations') c LIMIT 1) x),'[]'::jsonb))) FROM (SELECT sense FROM jsonb_array_elements(detail->'senses') sense LIMIT 1) z),'[]'::jsonb),
 'headword_index',detail->'headword_index',
 'has_more_senses',jsonb_array_length(detail->'senses')>1,'entry_url','/entries/'||lexeme_id::text) AS candidate,exact_rank*16+CASE WHEN jsonb_array_length(detail->'senses')=0 THEN 8 ELSE 0 END+CASE WHEN coalesce(detail->'senses'->0->>'definition_modern','')='' THEN 4 ELSE 0 END+CASE WHEN form_type='headword' THEN 0 ELSE 2 END AS rank
 FROM matches m)
 SELECT s.s,s.e,s.surface,d.lexeme_id,d.candidate||jsonb_build_object('start',s.s,'end',s.e),d.rank FROM spans s JOIN documents d USING(surface)
$$;
CREATE OR REPLACE FUNCTION api.get_entry(entry_id text,q text DEFAULT '',query_mode text DEFAULT 'literal') RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE result jsonb;
BEGIN
 IF entry_id IS NULL OR entry_id !~ '^[1-9][0-9]{0,18}$' OR entry_id::numeric>9223372036854775807 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='invalid entry_id'; END IF;
 SELECT detail INTO result FROM published.entry_details WHERE lexeme_id=entry_id::bigint;
 IF result IS NULL OR q='' THEN RETURN result; END IF;
 RETURN result||jsonb_build_object('senses',coalesce((SELECT jsonb_agg(s||jsonb_build_object(
 'original_highlights',published.match_positions(s->>'definition_original',q,query_mode,'published.entry_documents_pgroonga_idx'),
 'modern_highlights',published.match_positions(s->>'definition_modern',q,query_mode,'published.entry_documents_pgroonga_idx')) ORDER BY n)
 FROM jsonb_array_elements(result->'senses') WITH ORDINALITY t(s,n)),'[]'::jsonb));
END $$;

RESET ROLE;
NOTIFY pgrst,'reload schema';
