SET ROLE kokusho_owner;
-- Source OCR is a separate collection, never an approved dictionary sense.
CREATE TABLE published.ocr_sources (
  id text PRIMARY KEY CHECK (id ~ '^[1-9][0-9]*$'),
  detail jsonb NOT NULL,
  artifact_sha256 text NOT NULL CHECK (length(artifact_sha256)=64),
  loaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE published.ocr_pages (
  id text PRIMARY KEY,
  source_id text NOT NULL REFERENCES published.ocr_sources(id),
  page integer NOT NULL CHECK (page>0),
  raw_text text NOT NULL,
  source_url text NOT NULL,
  canvas_id text NOT NULL,
  UNIQUE(source_id,page)
);
CREATE INDEX ocr_pages_pgroonga_idx ON published.ocr_pages
 USING pgroonga(raw_text pgroonga_text_full_text_search_ops_v2)
 WITH (tokenizer='TokenBigram', normalizers='NormalizerNFKC150, NormalizerTable("normalized", "${table:public.pgroonga_synonyms_index}.normalized", "target", "target")');

CREATE FUNCTION api.search_ocr(q text, query_mode text DEFAULT 'literal', page_size integer DEFAULT 50, page_offset integer DEFAULT 0, filter_source text DEFAULT NULL)
RETURNS TABLE(id text, source_id text, title text, edition_label text, page integer, excerpt text, score double precision)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text;
BEGIN
  v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
  RETURN QUERY SELECT p.id,p.source_id,s.detail->>'title',s.detail->>'edition_label',p.page,
    substring(p.raw_text FROM greatest(1,strpos(p.raw_text,btrim(q))-70) FOR 280),
    public.pgroonga_score(p.tableoid,p.ctid)
  FROM published.ocr_pages p JOIN published.ocr_sources s ON s.id=p.source_id
  WHERE (filter_source IS NULL OR p.source_id=filter_source)
    AND p.raw_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,
      schema_name=>'published',index_name=>'published.ocr_pages_pgroonga_idx')
  ORDER BY 7 DESC,p.source_id COLLATE "C",p.page
  LIMIT page_size+1 OFFSET page_offset;
END $$;

CREATE FUNCTION api.get_ocr_page(page_id text) RETURNS jsonb
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
  SELECT to_jsonb(p) || jsonb_build_object('source',s.detail,'ocr_status','uncorrected')
  FROM published.ocr_pages p JOIN published.ocr_sources s ON s.id=p.source_id WHERE p.id=page_id
$$;
CREATE FUNCTION api.get_ocr_sources() RETURNS SETOF jsonb
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
  SELECT detail FROM published.ocr_sources ORDER BY id COLLATE "C"
$$;
CREATE OR REPLACE FUNCTION api.get_release_info() RETURNS jsonb
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
  SELECT detail || jsonb_build_object('ocr_source_count',(SELECT count(*) FROM published.ocr_sources),
    'ocr_page_count',(SELECT count(*) FROM published.ocr_pages)) FROM published.release_info WHERE singleton
$$;
REVOKE EXECUTE ON FUNCTION api.search_ocr(text,text,integer,integer,text),api.get_ocr_page(text),api.get_ocr_sources() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION api.search_ocr(text,text,integer,integer,text),api.get_ocr_page(text),api.get_ocr_sources() TO kokusho_anon;
GRANT SELECT ON published.ocr_sources,published.ocr_pages TO kokusho_anon;
GRANT SELECT,INSERT,UPDATE,DELETE ON published.ocr_sources,published.ocr_pages TO kokusho_publisher;
RESET ROLE;
NOTIFY pgrst,'reload schema';
