-- Expand one term before PGroonga tokenizes it. Romanizing the entire index
-- would lose kana distinctions (じ/ぢ) and Japanese substring matches.
SET ROLE kokusho_owner;

-- This empty template supplies the normalizer for character offsets. Fold
-- half-width kana here, so dakuten still count towards the original length.
ALTER INDEX published.highlight_normalizer_idx SET (normalizers='NormalizerNFKC150("unify_kana", true)');
REINDEX INDEX published.highlight_normalizer_idx;

-- Invert Groonga's syllables once per cached plan. Prefer じ/ず for ji/zu.
CREATE FUNCTION published.romaji_syllables() RETURNS jsonb
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
  WITH kana(s) AS (
    SELECT chr(i) FROM generate_series(ascii('ぁ'),ascii('ゖ')) i
    WHERE chr(i) NOT IN ('ぢ','づ')
    UNION ALL
    SELECT base || suffix FROM unnest(string_to_array('きぎしじちにひびぴみり',NULL)) base
    CROSS JOIN unnest(ARRAY['ゃ','ゅ','ょ']) suffix
  )
  SELECT jsonb_object_agg(public.pgroonga_normalize(s,'NormalizerNFKC150("unify_to_romaji", true)'),s)
    || '{"fu":"ふ","si":"し","ti":"ち","tu":"つ","zi":"じ","di":"ぢ","du":"づ",
         "sya":"しゃ","syu":"しゅ","syo":"しょ","tya":"ちゃ","tyu":"ちゅ","tyo":"ちょ",
         "zya":"じゃ","zyu":"じゅ","zyo":"じょ","n-":"ん","n''":"ん","-":"ー"}'::jsonb
  FROM kana
$$;

CREATE FUNCTION published.romaji_to_hiragana(word text) RETURNS text
LANGUAGE plpgsql IMMUTABLE STRICT SET search_path=pg_catalog AS $$
DECLARE
  syllables CONSTANT jsonb := published.romaji_syllables();
  result text := '';
  part text;
  kana text;
  i integer := 1;
BEGIN
  WHILE i <= length(word) LOOP
    part := substr(word,i,3);
    IF part ~ '^([bcdfghjkpqrstvxyz])\1|^tch' THEN
      kana := 'っ';
      part := left(part,1);
    ELSIF part ~ '^m[bmp]' THEN
      kana := 'ん';
      part := 'm';
    ELSE
      -- Longest complete syllable first, e.g. shi, then sh, then s.
      LOOP
        kana := syllables->>part;
        EXIT WHEN kana IS NOT NULL;
        IF length(part)=1 THEN RETURN NULL; END IF;
        part := left(part,-1);
      END LOOP;
    END IF;
    result := result || kana;
    i := i + length(part);
  END LOOP;
  RETURN result;
END $$;

CREATE FUNCTION published.search_variants(q text) RETURNS text[]
LANGUAGE plpgsql IMMUTABLE STRICT SET search_path=pg_catalog AS $$
DECLARE
  original text := btrim(q);
  word text := public.pgroonga_normalize(original,'NormalizerNFKC150("unify_kana", true)');
  hira text;
  kata text;
  roma text;
BEGIN
  IF word COLLATE "C" ~ '^[ぁ-ゖゝゞヽヾー]+$' THEN
    hira := translate(word,'ヽヾ','ゝゞ');
  ELSIF word COLLATE "C" ~ '^[a-z][a-z''-]*$' THEN
    hira := published.romaji_to_hiragana(word);
  END IF;
  IF hira IS NULL THEN RETURN ARRAY[]::text[]; END IF;
  kata := translate(public.pgroonga_normalize(hira,'NormalizerNFKC150("unify_to_katakana", true)'),'ゝゞ','ヽヾ');
  roma := replace(public.pgroonga_normalize(hira,'NormalizerNFKC150("unify_to_romaji", true)'),'ー','-');
  IF roma COLLATE "C" !~ '[a-z]' THEN roma := NULL; END IF;
  RETURN ARRAY(SELECT DISTINCT v FROM unnest(ARRAY[hira,kata,roma]) v
               WHERE v <> original AND length(v) <= 512);
END $$;

-- Shared by entries, examples, OCR and match_positions. Only the original
-- input may contain query syntax. Quote each generated term independently.
CREATE OR REPLACE FUNCTION published.prepare_query(q text,query_mode text,page_size integer,page_offset integer)
RETURNS text LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE prepared text; variant text;
BEGIN
  IF query_mode='query' AND (char_length(q)-char_length(rtrim(q,E'\\'))) % 2 = 1 THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='unfinished query escape';
  END IF;
  prepared:=published.validate_query(q,query_mode,page_size,page_offset);
  IF query_mode='literal' THEN prepared:='"'||prepared||'"'; END IF;
  FOREACH variant IN ARRAY published.search_variants(q) LOOP
    prepared:=prepared||' OR "'||public.pgroonga_query_escape(variant)||'"';
  END LOOP;
  RETURN prepared;
END $$;

GRANT EXECUTE ON FUNCTION published.romaji_syllables(),published.romaji_to_hiragana(text),
  published.search_variants(text) TO kokusho_anon;

CREATE OR REPLACE FUNCTION published.search_entries(q text, query_mode text DEFAULT 'query', page_size integer DEFAULT 50, page_offset integer DEFAULT 0, source_ids text[] DEFAULT NULL)
RETURNS TABLE(id text, headword text, reading text, part_of_speech text, summary text, source_count integer, exact_rank integer, score double precision, headword_highlights jsonb, reading_highlights jsonb, summary_highlights jsonb)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE v_query text; variants text[];
BEGIN
  v_query:=published.prepare_query(q,query_mode,page_size,page_offset);
  variants:=published.search_variants(q);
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
    (d.headword=ANY(variants)) DESC,
    coalesce(d.reading=ANY(variants) OR variants && d.forms,false) DESC,
    coalesce(e.has_modern,false) DESC,7 DESC,8 DESC,d.sort_key COLLATE "C",d.lexeme_id
  LIMIT page_size+1 OFFSET page_offset;
END $$;
RESET ROLE;
