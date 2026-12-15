-- krm.build_entries already resolved krm_main.entry_id -> (Book, Kazama)
-- -> krm_ndl.NDL_url. Reuse that publication without reading private tables.
SET ROLE kokusho_owner;

-- The artifact hashes data/krm-v1.2.7.json (including both TSV digests)
-- and the two importer modules. A new artifact needs a fresh comparison.
CREATE FUNCTION published.krm_page_key(doc jsonb) RETURNS text
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE SET search_path=pg_catalog AS $$
 SELECT CASE WHEN doc->>'artifact_id'='8f94f535a8f39be95e7ab798cb625116b548285334483d0221541d2df61c0757'
              AND doc#>>'{transcription,version}'='v1.2.7'
              AND doc#>>'{transcription,doi}'='https://doi.org/10.5281/zenodo.22164768'
              AND doc#>>'{senses,0,citations,0,transcription_location,kazama_location}' ~ '^K(0[1-9]|10)[0-9]{6}$'
             THEN left(doc#>>'{senses,0,citations,0,transcription_location,kazama_location}',6)
        END
$$;

-- A repeated page is normal. Different frames for that page invalidate it
-- for every entry, including conflicts outside the requested result window.
CREATE INDEX krm_page_frames ON published.entry_details
 (published.krm_page_key(detail), (detail#>>'{senses,0,citations,0,source_url}'))
 WHERE detail ? 'transcription';

CREATE FUNCTION published.krm_page_url(doc jsonb) RETURNS text
LANGUAGE plpgsql STABLE STRICT SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE
 t jsonb;
 c jsonb;
 loc jsonb;
 page_key text;
 url text;
BEGIN
 IF NOT doc ? 'transcription' THEN RETURN NULL; END IF;
 page_key := published.krm_page_key(doc);
 IF page_key IS NULL OR right(page_key,3)='000' THEN RETURN NULL; END IF;
 t := doc->'transcription';
 c := doc#>'{senses,0,citations,0}';
 loc := c->'transcription_location';
 url := c->>'source_url';
 IF NOT coalesce(
    doc->>'extraction_id'='krm:'||(t->>'entry_id')
    AND t->>'entry_id' ~ '^F[0-9]{5}[bc]?$'
    AND loc->>'entry_id'=t->>'entry_id' AND loc->>'file'='krm_main.tsv'
    AND c#>>'{attribution,entry_id}'=t->>'entry_id'
    AND c#>>'{attribution,version}'=t->>'version'
    AND c#>>'{attribution,doi}'=t->>'doi'
    AND c->>'edition_label'=t->>'volume'
    AND t->>'volume'=(ARRAY['仏上','仏中','仏下本','仏下末','法上','法中','法下','僧上','僧中','僧下'])[substr(page_key,2,2)::int]
    AND c->>'source_id'=(2586890+substr(page_key,2,2)::int)::text
    AND c->>'page' ~ '^[1-9][0-9]*$'
    AND url='https://dl.ndl.go.jp/pid/'||(c->>'source_id')||'/1/'||(c->>'page')
    AND c->>'canvas_id'='https://dl.ndl.go.jp/api/iiif/'||(c->>'source_id')||'/canvas/'||(c->>'page')
    AND doc#>'{senses,0,citations,1}' IS NULL, false)
 THEN RETURN NULL; END IF;
 -- Two B-tree range probes avoid loading every transcription on this page.
 IF EXISTS (SELECT FROM published.entry_details d
            WHERE d.detail ? 'transcription' AND published.krm_page_key(d.detail)=page_key
              AND d.detail#>>'{senses,0,citations,0,source_url}' < url)
 OR EXISTS (SELECT FROM published.entry_details d
            WHERE d.detail ? 'transcription' AND published.krm_page_key(d.detail)=page_key
              AND d.detail#>>'{senses,0,citations,0,source_url}' > url)
 THEN RETURN NULL; END IF;
 RETURN url;
END $$;
REVOKE ALL ON FUNCTION published.krm_page_key(jsonb), published.krm_page_url(jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION published.krm_page_key(jsonb), published.krm_page_url(jsonb)
 TO kokusho_anon,kokusho_publisher;

-- Keep the existing ranking, filters and pagination. Read details only for
-- the returned rows, including the extra row used to detect another page.
ALTER FUNCTION api.search_entries(text,text,integer,integer,text[]) SET SCHEMA published;
CREATE FUNCTION api.search_entries(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50,
 page_offset integer DEFAULT 0, source_ids text[] DEFAULT NULL)
RETURNS TABLE(id text, headword text, reading text, part_of_speech text, summary text,
 source_count integer, exact_rank integer, score double precision, headword_highlights jsonb,
 reading_highlights jsonb, summary_highlights jsonb, ndl_page_url text)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT hit.*, (SELECT published.krm_page_url(d.detail)
                FROM published.entry_details d WHERE d.lexeme_id=hit.id::bigint)
 FROM published.search_entries(q,query_mode,page_size,page_offset,source_ids) hit
$$;
REVOKE ALL ON FUNCTION api.search_entries(text,text,integer,integer,text[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION api.search_entries(text,text,integer,integer,text[]) TO kokusho_anon;

-- Project the same field on lookup candidates before the existing text
-- and batch byte limits. Keep non-KRM candidate size and citations intact.
CREATE OR REPLACE FUNCTION published.lookup_candidates(q text,lo integer,hi integer,required_position integer DEFAULT NULL)
RETURNS TABLE(start_pos integer,end_pos integer,surface text,entry_id bigint,candidate jsonb,exact_rank integer)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH spans AS MATERIALIZED (
 SELECT s,e,substring(q FROM s+1 FOR e-s) surface FROM generate_series(lo,hi) starts(s)
 CROSS JOIN LATERAL generate_series(CASE WHEN required_position IS NULL THEN s+1 ELSE required_position+1 END,least(char_length(q),s+32)) ends(e)
 ), surfaces AS MATERIALIZED (SELECT DISTINCT surface FROM spans WHERE surface !~ E'[\n\r]'),
 keys AS MATERIALIZED (SELECT surface,translate(normalize(surface,NFC),targets,replacements) k FROM surfaces CROSS JOIN published.lookup_normalization),
 matches AS MATERIALIZED (
 SELECT DISTINCT ON(k.surface,f.lexeme_id) k.surface,f.lexeme_id,f.form_type,f.conjugation,d.detail,f.surface AS printed_form,
 CASE WHEN k.surface=f.surface THEN 0 ELSE 1 END exact_rank
 FROM keys k JOIN published.lookup_forms f ON f.match_key=k.k JOIN published.entry_details d USING(lexeme_id)
 ORDER BY k.surface,f.lexeme_id,exact_rank,CASE f.form_type WHEN 'headword' THEN 0 WHEN 'inflected' THEN 2 ELSE 1 END,f.form_type COLLATE "C",f.surface COLLATE "C"
 ), documents AS MATERIALIZED (SELECT m.surface,lexeme_id,
 jsonb_build_object('entry_id',lexeme_id::text,'surface',m.surface,'headword',detail->>'headword','reading',detail->>'reading',
 'part_of_speech',detail->>'part_of_speech','form_type',form_type,'conjugation',conjugation,'match_type',CASE WHEN exact_rank=0 THEN 'exact_surface' ELSE 'normalized' END,
 'senses',coalesce((SELECT jsonb_agg(jsonb_build_object('sense_id',sense->>'id','definition',left(coalesce(nullif(sense->>'definition_modern',''),sense->>'definition_original'),600),'review_status',sense->>'review_status','definition_kind',CASE WHEN coalesce(sense->>'definition_modern','')='' THEN 'original' ELSE 'modern' END,
 'citations',coalesce((SELECT jsonb_agg(jsonb_strip_nulls(jsonb_build_object('source_id',c->>'source_id','title',c->>'title','edition_label',c->>'edition_label','page',c->'page','source_url',c->>'source_url','rights',c->'rights','attribution',c->'attribution','image_rights',c->'image_rights'))) FROM (SELECT c FROM jsonb_array_elements(sense->'citations') c LIMIT 1) x),'[]'::jsonb))) FROM (SELECT sense FROM jsonb_array_elements(detail->'senses') sense LIMIT 1) z),'[]'::jsonb),
 'headword_index',detail->'headword_index',
 'machine_extraction',CASE WHEN detail?'machine_extraction' THEN jsonb_build_object(
 'definition_status',detail->'machine_extraction'->>'definition_status','review_status','provisional',
 'citations',(SELECT jsonb_agg(jsonb_build_object('source_id',c->>'source_id','title',c->>'title','edition_label',c->>'edition_label',
 'page',c->'page','source_url',c->>'source_url','rights',c->'rights'))
 FROM jsonb_array_elements(detail->'machine_extraction'->'citations') c)) ELSE NULL END,
 'source_transcription',CASE WHEN detail?'source_transcription' THEN ((detail->'source_transcription')-'fields'-'readings'-'citations')||jsonb_build_object('citations',
 (SELECT jsonb_agg(jsonb_build_object('source_id',c->>'source_id','title',c->>'title','edition_label',c->>'edition_label','page',c->'page','source_url',c->>'source_url','rights',c->'rights','image_rights',c->'image_rights')) FROM jsonb_array_elements(detail->'source_transcription'->'citations') c)) ELSE NULL END,
 'has_more_senses',jsonb_array_length(detail->'senses')>1,'entry_url','/entries/'||lexeme_id::text)
 || CASE WHEN detail ? 'transcription' THEN jsonb_build_object('ndl_page_url',published.krm_page_url(detail))
         ELSE '{}'::jsonb END AS candidate,
 CASE WHEN exact_rank=1 AND m.surface COLLATE "C" ~ '^[ぁ-ゖァ-ヶゝゞヽヾ]+$'
           AND printed_form COLLATE "C" ~ '^[ぁ-ゖァ-ヶゝゞヽヾ]+$'
      THEN 4 ELSE exact_rank*16 END + CASE
   WHEN jsonb_array_length(detail->'senses')=0 THEN 14
   WHEN coalesce(detail#>>'{senses,0,definition_modern}','')<>'' THEN 0
   WHEN detail#>>'{machine_extraction,definition_status}'='extracted'
     AND detail#>>'{machine_extraction,citations,0,evidence_kind}'='image_transcription_unreviewed' THEN 2
   ELSE 8
 END + CASE WHEN form_type='headword' THEN 0 ELSE 1 END AS rank
 FROM matches m)
 SELECT s.s,s.e,s.surface,d.lexeme_id,d.candidate||jsonb_build_object('start',s.s,'end',s.e),d.rank FROM spans s JOIN documents d USING(surface)
$$;
RESET ROLE;
NOTIFY pgrst,'reload schema';
