SET ROLE kokusho_owner;
CREATE INDEX entry_documents_pgroonga_idx ON published.entry_documents
 USING pgroonga(search_text pgroonga_text_full_text_search_ops_v2)
 WITH (tokenizer='TokenBigram', normalizers='NormalizerNFKC150, NormalizerTable("normalized", "${table:public.pgroonga_synonyms_index}.normalized", "target", "target")');
CREATE INDEX example_documents_pgroonga_idx ON published.example_documents
 USING pgroonga(search_text pgroonga_text_full_text_search_ops_v2)
 WITH (tokenizer='TokenBigram', normalizers='NormalizerNFKC150, NormalizerTable("normalized", "${table:public.pgroonga_synonyms_index}.normalized", "target", "target")');
CREATE INDEX entry_documents_headword_idx ON published.entry_documents(headword);
CREATE INDEX entry_documents_sort_idx ON published.entry_documents(sort_key COLLATE "C",lexeme_id);

-- A small lexical validator bounds the public query language. It does not
-- translate expressions to SQL. Groonga remains the only query evaluator.
CREATE FUNCTION published.prepare_query(q text, query_mode text, page_size integer, page_offset integer)
RETURNS text LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER
SET search_path=pg_catalog,public AS $$
DECLARE c text; i integer:=1; depth integer:=0; tokens integer:=0;
  quoted boolean:=false; escaped boolean:=false; token text:='';
  expect_term boolean:=true; had_term boolean:=false;
BEGIN
  IF q IS NULL OR btrim(q)='' OR char_length(q)>512 OR octet_length(q)>2048 OR q ~ '[[:cntrl:]]' THEN
    RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='invalid query';
  END IF;
  IF query_mode IS NULL OR query_mode NOT IN ('literal','query') THEN
    RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='invalid query_mode';
  END IF;
  IF page_size IS NULL OR page_size NOT BETWEEN 1 AND 100 OR page_offset IS NULL OR page_offset NOT BETWEEN 0 AND 5000 THEN
    RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='invalid pagination';
  END IF;
  IF query_mode='literal' THEN RETURN public.pgroonga_query_escape(btrim(q)); END IF;
  WHILE i <= char_length(q)+1 LOOP
    c:=CASE WHEN i>char_length(q) THEN ' ' ELSE substr(q,i,1) END;
    IF escaped THEN token:=token||c; escaped:=false;
    ELSIF c=E'\\' THEN escaped:=true;
    ELSIF c='"' THEN
      quoted:=NOT quoted; token:=token||c;
    ELSIF quoted THEN token:=token||c;
    ELSE
      IF c IN (' ', '(', ')') THEN
        IF token<>'' THEN
          tokens:=tokens+1;
          IF token='OR' THEN
            IF expect_term THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='invalid query syntax'; END IF;
            expect_term:=true;
          ELSE
            IF token IN ('-','""') OR (left(token,1)='-' AND expect_term) THEN
              RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='invalid query syntax';
            END IF;
            expect_term:=false; had_term:=true;
          END IF;
          token:='';
        END IF;
        IF c='(' THEN depth:=depth+1; expect_term:=true;
        ELSIF c=')' THEN
          IF depth=0 OR expect_term THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='invalid query syntax'; END IF;
          depth:=depth-1; expect_term:=false;
        END IF;
      ELSIF c IN (':','*','>','<','~','@','`','{','}','[',']','&','|') THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='unsupported query operator';
      ELSE token:=token||c;
      END IF;
    END IF;
    IF depth>8 OR tokens>64 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='query too complex'; END IF;
    i:=i+1;
  END LOOP;
  IF quoted OR escaped OR depth<>0 OR expect_term OR NOT had_term THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='invalid query syntax';
  END IF;
  RETURN q;
END $$;

CREATE FUNCTION api.search_entries(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50, page_offset integer DEFAULT 0)
RETURNS TABLE(id text, headword text, reading text, part_of_speech text, summary text, source_count integer, exact_rank integer, score double precision)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text;
BEGIN
  v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
  RETURN QUERY SELECT d.lexeme_id::text,d.headword,d.reading,d.part_of_speech,d.summary,d.source_count,
    CASE WHEN d.headword=btrim(q) THEN 2 WHEN d.reading=btrim(q) OR btrim(q)=ANY(d.forms) THEN 1 ELSE 0 END,
    public.pgroonga_score(d.tableoid,d.ctid)
  FROM published.entry_documents d
  WHERE d.search_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,schema_name=>'published',index_name=>'entry_documents_pgroonga_idx')
  ORDER BY 7 DESC,8 DESC,d.sort_key COLLATE "C",d.lexeme_id
  LIMIT page_size+1 OFFSET page_offset;
END $$;

CREATE FUNCTION api.get_entry(entry_id text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
  IF entry_id IS NULL OR entry_id !~ '^[1-9][0-9]{0,18}$' OR entry_id::numeric>9223372036854775807 THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='invalid entry_id';
  END IF;
  RETURN (SELECT detail FROM published.entry_details WHERE lexeme_id=entry_id::bigint);
END $$;
CREATE FUNCTION api.search_examples(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50, page_offset integer DEFAULT 0, entry_id text DEFAULT NULL)
RETURNS TABLE(id text, lexeme_id text, quote text, detail jsonb, score double precision)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text;
BEGIN
  v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
  IF entry_id IS NOT NULL THEN PERFORM api.get_entry(entry_id); END IF;
  RETURN QUERY SELECT d.example_id::text,d.lexeme_id::text,d.quote,d.detail,public.pgroonga_score(d.tableoid,d.ctid)
  FROM published.example_documents d
  WHERE (entry_id IS NULL OR d.lexeme_id=entry_id::bigint)
    AND d.search_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,schema_name=>'published',index_name=>'example_documents_pgroonga_idx')
  ORDER BY 5 DESC,d.example_id LIMIT page_size+1 OFFSET page_offset;
END $$;
CREATE FUNCTION api.get_sources() RETURNS SETOF jsonb LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog
 AS $$ SELECT detail FROM published.sources ORDER BY id $$;
CREATE FUNCTION api.get_release_info() RETURNS jsonb LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog
 AS $$ SELECT detail FROM published.release_info WHERE singleton $$;
CREATE FUNCTION api.request_settings() RETURNS void LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog
 AS $$ BEGIN PERFORM set_config('statement_timeout','2s',true); END $$;
RESET ROLE;
ALTER ROLE kokusho_anon SET statement_timeout='2s';
GRANT USAGE ON SCHEMA api,published,public TO kokusho_anon;
GRANT SELECT ON ALL TABLES IN SCHEMA published TO kokusho_anon;
GRANT SELECT ON public.synonyms TO kokusho_anon;
GRANT EXECUTE ON FUNCTION published.prepare_query(text,text,integer,integer) TO kokusho_anon;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA api FROM PUBLIC;
GRANT EXECUTE ON FUNCTION api.search_entries(text,text,integer,integer),api.get_entry(text),
 api.search_examples(text,text,integer,integer,text),api.get_sources(),api.get_release_info(),api.request_settings() TO kokusho_anon;
GRANT USAGE ON SCHEMA ingest,dict TO kokusho_etl;
GRANT SELECT,INSERT,UPDATE ON ALL TABLES IN SCHEMA ingest,dict TO kokusho_etl;
REVOKE ALL ON ingest.releases FROM kokusho_etl;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA ingest,dict TO kokusho_etl;
GRANT USAGE ON SCHEMA ingest,dict,published TO kokusho_publisher;
GRANT SELECT ON ALL TABLES IN SCHEMA ingest,dict,published TO kokusho_publisher;
GRANT INSERT ON ingest.releases TO kokusho_publisher;
GRANT INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA published TO kokusho_publisher;
-- Direct PostgreSQL connections are private; the authenticator may only assume anon.
NOTIFY pgrst,'reload schema';
