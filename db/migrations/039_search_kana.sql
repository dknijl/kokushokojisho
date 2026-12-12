-- Use the same kana pairs as lookup, expanding a single kana term only.
-- Keep search expressions intact and preserve literal preference and offsets.
SET ROLE kokusho_owner;
CREATE OR REPLACE FUNCTION api.search_entries(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50, page_offset integer DEFAULT 0, source_ids text[] DEFAULT NULL)
RETURNS TABLE(id text, headword text, reading text, part_of_speech text, summary text, source_count integer, exact_rank integer, score double precision, headword_highlights jsonb, reading_highlights jsonb, summary_highlights jsonb)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text; hira text; kata text;
  h CONSTANT text := 'ぁあぃいぅうぇえぉおかがきぎくぐけげこごさざしじすずせぜそぞただちぢっつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽまみむめもゃやゅゆょよらりるれろゎわゐゑをんゔゕゖゝゞ';
  k CONSTANT text := 'ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂッツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミムメモャヤュユョヨラリルレロヮワヰヱヲンヴヵヶヽヾ';
BEGIN
  v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
  IF normalize(btrim(q),NFC) COLLATE "C" ~ '^[ぁ-ゖァ-ヶゝゞヽヾー]+$' THEN
    hira:=translate(normalize(btrim(q),NFC),k,h);
    kata:=translate(normalize(btrim(q),NFC),h,k);
    IF hira<>btrim(q) THEN
      v_query:=v_query||' OR '||published.prepare_query(hira,'literal',page_size,page_offset);
    END IF;
    IF kata<>btrim(q) THEN
      v_query:=v_query||' OR '||published.prepare_query(kata,'literal',page_size,page_offset);
    END IF;
  END IF;
  IF source_ids IS NOT NULL AND (cardinality(source_ids) NOT BETWEEN 1 AND 100
     OR array_ndims(source_ids) <> 1 OR EXISTS (
       SELECT 1 FROM unnest(source_ids) s WHERE s IS NULL OR s !~ '^[0-9]{1,19}$')) THEN
    RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='invalid source_ids';
  END IF;
  RETURN QUERY SELECT d.lexeme_id::text,d.headword,d.reading,d.part_of_speech,d.summary,d.source_count,
    CASE WHEN d.headword=btrim(q) THEN 2 WHEN d.reading=btrim(q) OR btrim(q)=ANY(d.forms) THEN 1 ELSE 0 END,
    public.pgroonga_score(d.tableoid,d.ctid),
    published.match_positions(d.headword,q,query_mode,'published.entry_documents_pgroonga_idx'),
    published.match_positions(coalesce(d.reading,''),q,query_mode,'published.entry_documents_pgroonga_idx'),
    published.match_positions(d.summary,q,query_mode,'published.entry_documents_pgroonga_idx')
  FROM published.entry_documents d LEFT JOIN published.entry_rank e USING(lexeme_id)
  WHERE d.search_text OPERATOR(public.&@~) public.pgroonga_condition(v_query,schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx')
    AND (source_ids IS NULL OR e.sources ?| source_ids)
  ORDER BY (d.headword=btrim(q) OR coalesce(d.reading=btrim(q),false) OR btrim(q)=ANY(d.forms)) DESC,
    coalesce(d.headword IN (hira,kata) OR d.reading IN (hira,kata)
             OR hira=ANY(d.forms) OR kata=ANY(d.forms),false) DESC,
    coalesce(e.has_modern,false) DESC,7 DESC,8 DESC,d.sort_key COLLATE "C",d.lexeme_id
  LIMIT page_size+1 OFFSET page_offset;
END $$;
REVOKE ALL ON FUNCTION api.search_entries(text,text,integer,integer,text[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION api.search_entries(text,text,integer,integer,text[]) TO kokusho_anon;
RESET ROLE;
NOTIFY pgrst,'reload schema';
