-- Prefer source-bound explanations among equally exact forms; retain homonym choices.
SET ROLE kokusho_owner;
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
 'citations',coalesce((SELECT jsonb_agg(jsonb_build_object('source_id',c->>'source_id','title',c->>'title','edition_label',c->>'edition_label','page',c->'page','source_url',c->>'source_url','rights',c->'rights')) FROM (SELECT c FROM jsonb_array_elements(sense->'citations') c LIMIT 1) x),'[]'::jsonb))) FROM (SELECT sense FROM jsonb_array_elements(detail->'senses') sense LIMIT 1) z),'[]'::jsonb),
 'has_more_senses',jsonb_array_length(detail->'senses')>1,'entry_url','/entries/'||lexeme_id::text) AS candidate,exact_rank*8+CASE WHEN coalesce(detail->'senses'->0->>'definition_modern','')='' THEN 4 ELSE 0 END+CASE WHEN form_type='headword' THEN 0 ELSE 2 END AS rank
 FROM matches m)
 SELECT s.s,s.e,s.surface,d.lexeme_id,d.candidate||jsonb_build_object('start',s.s,'end',s.e),d.rank FROM spans s JOIN documents d USING(surface)
$$;
CREATE OR REPLACE FUNCTION api.search_entries(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50, page_offset integer DEFAULT 0)
RETURNS TABLE(id text, headword text, reading text, part_of_speech text, summary text, source_count integer, exact_rank integer, score double precision, headword_highlights jsonb, reading_highlights jsonb, summary_highlights jsonb)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text;
BEGIN
  v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
  RETURN QUERY SELECT d.lexeme_id::text,d.headword,d.reading,d.part_of_speech,d.summary,d.source_count,
    CASE WHEN d.headword=btrim(q) THEN 2 WHEN d.reading=btrim(q) OR btrim(q)=ANY(d.forms) THEN 1 ELSE 0 END,
    public.pgroonga_score(d.tableoid,d.ctid),
    published.match_positions(d.headword,q,query_mode,'published.entry_documents_pgroonga_idx'),
    published.match_positions(coalesce(d.reading,''),q,query_mode,'published.entry_documents_pgroonga_idx'),
    published.match_positions(d.summary,q,query_mode,'published.entry_documents_pgroonga_idx')
  FROM published.entry_documents d LEFT JOIN published.entry_details e USING(lexeme_id)
  WHERE d.search_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx')
  ORDER BY (d.headword=btrim(q) OR coalesce(d.reading=btrim(q),false) OR btrim(q)=ANY(d.forms)) DESC,
    (coalesce(e.detail->'senses'->0->>'definition_modern','')<>'') DESC,7 DESC,8 DESC,d.sort_key COLLATE "C",d.lexeme_id
  LIMIT page_size+1 OFFSET page_offset;
END $$;
RESET ROLE;
NOTIFY pgrst,'reload schema';
