-- Synthetic fixtures live only inside a rollback transaction / disposable DB.
BEGIN;
INSERT INTO published.entry_documents VALUES
 (9007199254740993,'筆道',NULL,NULL,'{}','TEST ONLY','筆道 A B','01',1),
 (9007199254740994,'书',NULL,NULL,'{}','TEST ONLY','书 A','02',1),
 (9007199254740995,'あはれ','あはれ',NULL,ARRAY['あわれ'],'TEST ONLY','あはれ あわれ B','03',1),
 (9007199254740996,'ゐ',NULL,NULL,'{}','TEST ONLY','ゐ','04',1),
 (9007199254740997,'い',NULL,NULL,'{}','TEST ONLY','い','05',1),
 (9007199254740998,'が',NULL,NULL,'{}','TEST ONLY','が','06',1),
 (9007199254740999,'𠮷',NULL,NULL,'{}','TEST ONLY','𠮷','07',1),
 (9007199254741000,'葛󠄀',NULL,NULL,'{}','TEST ONLY','葛󠄀','08',1),
 (9007199254741001,'𛀁',NULL,NULL,'{}','TEST ONLY','𛀁','09',1);
INSERT INTO published.entry_details VALUES
 (9007199254740993,'{"senses":[{"citations":[{"source_id":"1"}]}]}'),
 (9007199254740994,'{"machine_extraction":{"citations":[{"source_id":"2"}]}}'),
 (9007199254740995,'{"source_transcription":{"citations":[{"source_id":"3"},{"source_id":"4"}]}}');
DO $$ DECLARE indexed text[]; sequential text[]; BEGIN
 IF (SELECT array_agg(id) FROM api.search_entries('A OR B','query',1,0,ARRAY['3','4']))
    IS DISTINCT FROM ARRAY['9007199254740995'] THEN RAISE EXCEPTION 'source filter before pagination'; END IF;
 IF (SELECT count(*) FROM api.search_entries('A OR B',source_ids=>ARRAY['1','2']))<>2
    THEN RAISE EXCEPTION 'missing OCR or machine citations'; END IF;
 BEGIN
   PERFORM api.search_entries('A',source_ids=>ARRAY[]::text[]);
   RAISE EXCEPTION 'empty filter must fail';
 EXCEPTION WHEN invalid_parameter_value THEN NULL;
 END;
 IF (SELECT count(*) FROM api.search_entries('A B'))<>1 THEN RAISE EXCEPTION 'AND'; END IF;
 IF (SELECT count(*) FROM api.search_entries('A OR B'))<>3 THEN RAISE EXCEPTION 'OR'; END IF;
 IF (SELECT count(*) FROM api.search_entries('A -B'))<>1 THEN RAISE EXCEPTION 'NOT'; END IF;
 IF (SELECT count(*) FROM api.search_entries('"A B"'))<>1 THEN RAISE EXCEPTION 'phrase'; END IF;
 IF (SELECT count(*) FROM api.search_entries('(A OR B) 筆道'))<>1 THEN RAISE EXCEPTION 'parentheses'; END IF;
 IF (SELECT count(*) FROM api.search_entries('A OR B','literal'))<>0 THEN RAISE EXCEPTION 'literal operators'; END IF;
 IF (SELECT array_agg(id ORDER BY id) FROM api.search_entries('筆道')) IS DISTINCT FROM
    (SELECT array_agg(id ORDER BY id) FROM api.search_entries('笔衟')) THEN RAISE EXCEPTION 'variants'; END IF;
 IF (SELECT count(*) FROM api.search_entries('ゐ'))<>1 OR
    (SELECT count(*) FROM api.search_entries('い'))<>1 THEN RAISE EXCEPTION 'kana conflation'; END IF;
 IF (SELECT count(*) FROM api.search_entries('が'))<>1 THEN RAISE EXCEPTION 'combining mark'; END IF;
 IF (SELECT count(*) FROM api.search_entries('𠮷'))<>1 THEN RAISE EXCEPTION 'supplementary character'; END IF;
 IF (SELECT headword FROM api.search_entries('葛')) IS DISTINCT FROM '葛󠄀' THEN RAISE EXCEPTION 'IVS original lost'; END IF;
 IF (SELECT count(*) FROM api.search_entries('葛󠄀'))<>1 THEN RAISE EXCEPTION 'IVS query'; END IF;
 IF (SELECT count(*) FROM api.search_entries('𛀁'))<>1 THEN RAISE EXCEPTION 'supplementary kana'; END IF;
 PERFORM set_config('enable_seqscan','off',true);
 SELECT array_agg(id ORDER BY id) INTO indexed FROM api.search_entries('笔衟');
 PERFORM set_config('enable_seqscan','on',true);
 PERFORM set_config('enable_indexscan','off',true);
 PERFORM set_config('enable_bitmapscan','off',true);
 SELECT array_agg(id ORDER BY id) INTO sequential FROM api.search_entries('笔衟');
 IF indexed IS DISTINCT FROM ARRAY['9007199254740993']::text[] THEN RAISE EXCEPTION 'forced index missed known variant: %',indexed; END IF;
 IF sequential IS DISTINCT FROM ARRAY['9007199254740993']::text[] THEN RAISE EXCEPTION 'forced seq missed known variant: %',sequential; END IF;
 IF indexed IS DISTINCT FROM sequential THEN RAISE EXCEPTION 'index/seq differ'; END IF;
END $$;
EXPLAIN (ANALYZE,BUFFERS) SELECT * FROM published.entry_documents
 WHERE search_text &@~ pgroonga_condition('笔衟',schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx');
SET LOCAL ROLE kokusho_anon;
DO $$ BEGIN
 ASSERT published.match_positions('𠮷 畎 ケン タミソ','たみそ','literal','')='[[7,3]]'::jsonb;
 ASSERT published.match_positions('畎 ケン タミソ','タミソ','literal','')='[[5,3]]'::jsonb;
 ASSERT (SELECT array_agg(id) FROM api.search_entries('ヰ','literal'))=ARRAY['9007199254740996'];
 ASSERT (SELECT headword_highlights FROM api.search_entries('アハレ'))='[[0,3]]'::jsonb;
 ASSERT (SELECT count(*) FROM api.search_entries('アハレ OR ヰ','literal'))=0;
 IF has_schema_privilege('ingest','USAGE') OR has_schema_privilege('dict','USAGE') THEN RAISE EXCEPTION 'private schema visible'; END IF;
 IF EXISTS (
   SELECT FROM pg_class WHERE relnamespace IN ('api'::regnamespace, 'published'::regnamespace,
     'dict'::regnamespace, 'ingest'::regnamespace, 'public'::regnamespace)
   AND relkind IN ('r','p','v','m','f') AND (
     has_table_privilege(oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES')
     OR has_any_column_privilege(oid,'INSERT,UPDATE,REFERENCES'))
 ) THEN RAISE EXCEPTION 'anon writable'; END IF;
 IF has_function_privilege('public.pgroonga_command(text)','EXECUTE') THEN RAISE EXCEPTION 'command exposed'; END IF;
 IF pg_has_role('kokusho_etl','MEMBER') THEN RAISE EXCEPTION 'role escalation'; END IF;
END $$;
SELECT id,headword FROM api.search_entries('笔衟');
RESET ROLE;
INSERT INTO published.entry_documents VALUES
 (101,'よろし',NULL,NULL,'{}','よろし','よろし','01',1),
 (102,'ヨロシ',NULL,NULL,'{}','ヨロシ','ヨロシ','02',1),
 (103,'yoroshi',NULL,NULL,'{}','yoroshi','yoroshi','03',1),
 (104,'宜','よろし',NULL,'{}','𠮷 ヨロシ','宜 よろし','04',1),
 (105,'よろしく',NULL,NULL,'{}','よろしく','よろしく','05',1);
INSERT INTO published.example_documents VALUES (101,101,'ヨロシ','ヨロシ','{}');
SET LOCAL ROLE kokusho_anon;
DO $$ DECLARE term text; BEGIN
 FOREACH term IN ARRAY ARRAY['yoroshi','よろし','ヨロシ','YOROSHI','ｙｏｒｏｓｈｉ','ﾖﾛｼ','yorosi'] LOOP
   ASSERT (SELECT array_agg(headword ORDER BY id) FROM api.search_entries(term,'literal'))
          = ARRAY['よろし','ヨロシ','yoroshi','宜','よろしく'], term;
   ASSERT (SELECT count(*) FROM api.search_entries(term,'query'))=5, term;
   ASSERT (SELECT quote FROM api.search_examples(term))='ヨロシ', term;
 END LOOP;
 FOREACH term IN ARRAY ARRAY['yoroshi','よろし','ヨロシ'] LOOP
   ASSERT (SELECT headword FROM api.search_entries(term) LIMIT 1)=term;
   ASSERT published.match_positions('𠮷 よろし ヨロシ yoroshi ﾖﾛｼ',term,'literal','')
          ='[[2,3],[6,3],[10,7],[18,3]]'::jsonb;
 END LOOP;
 ASSERT (SELECT reading_highlights='[[0,3]]' AND summary_highlights='[[2,3]]'
         FROM api.search_entries('yoroshi') WHERE id='104');
 ASSERT (SELECT count(*) FROM api.search_entries('yoroshi OR ヨロシ'))=2;
 ASSERT (SELECT count(*) FROM api.search_entries('yoroshi OR ヨロシ','literal'))=0;
 ASSERT published.match_positions('ｶﾞ が が','ga','literal','')='[[0,2],[3,2],[6,1]]'::jsonb;
 ASSERT 'きょう'=ANY(published.search_variants('kyou'));
 ASSERT 'がっこう'=ANY(published.search_variants('gakkou'));
 ASSERT 'しんぶん'=ANY(published.search_variants('shimbun'));
 ASSERT 'ふじ'=ANY(published.search_variants('fuji'));
 ASSERT published.search_variants('xyz')='{}';
 ASSERT published.search_variants('F00001')='{}';
END $$;
ROLLBACK;

-- Synthetic data in the disposable integration DB only.
BEGIN;
SET LOCAL ROLE kokusho_publisher;
INSERT INTO published.entry_documents VALUES
 (701,'名殘','なごり',NULL,'{}','余韻','名殘 なごり 余韻 別れ','1',1),
 (702,'思出','おもひで',NULL,'{}','思い出','思出 おもひで','2',1),
 (703,'寂しい','さびしい',NULL,'{}','分類語彙表 · 苦悩・悲哀','寂しい','3',1),
 (704,'心細い','こころぼそい',NULL,'{}','分類語彙表 · 苦悩・悲哀','心細い','4',1),
 (705,'寂しい','さびしい',NULL,'{}','分類語彙表 · 貧富','寂しい','5',1),
 (706,'浦寂','うらさびし',NULL,'{}','寂しさ','浦寂','6',1);
INSERT INTO published.entry_details VALUES
 (701,'{"senses":[
   {"id":"11","definition_modern":"余韻。","definition_original":"餘韻","citations":[{"source_id":"1"}]},
   {"id":"12","definition_modern":"別れたあとに心が残る。","definition_original":"心ノ殘ル","modernization_status":"ai_draft","citations":[{"source_id":"2"}]}]}'),
 (702,'{"senses":[{"id":"5","definition_modern":"思い出して自分を慰める。","citations":[{"source_id":"2"}]}]}'),
 (703,'{"headword":"寂しい","source_transcription":{"dataset":"wlsp","classification_code":"3.3014","fields":[{"label":"分類項目","value":"苦悩・悲哀"}],"citations":[{"source_id":"9000000001"}]}}'),
 (704,'{"headword":"心細い","source_transcription":{"dataset":"wlsp","classification_code":"3.3014","fields":[{"label":"分類項目","value":"苦悩・悲哀"}],"citations":[{"source_id":"9000000001"}]}}'),
 (705,'{"headword":"寂しい","source_transcription":{"dataset":"wlsp","classification_code":"3.3790","fields":[{"label":"分類項目","value":"貧富"}],"citations":[{"source_id":"9000000001"}]}}'),
 (706,'{"senses":[{"id":"1","definition_modern":"心の中で寂しく感じる。","citations":[{"source_id":"1"}]}]}');
SET LOCAL ROLE kokusho_anon;
DO $$ BEGIN
 ASSERT (SELECT match_kind FROM api.search_fuzzy('うらさびし') WHERE id='706')='exact';
 ASSERT (SELECT match_kind FROM api.search_fuzzy('ウラサビシ') WHERE id='706')='variant';
 ASSERT (SELECT match_kind FROM api.search_fuzzy('うらさひし') WHERE id='706')='voicing';
 ASSERT (SELECT match_kind FROM api.search_fuzzy('おもひぬ') WHERE id='702')='fuzzy';
 ASSERT NOT EXISTS(SELECT FROM api.search_fuzzy('おもひぬ',source_ids=>ARRAY['1']) WHERE id='702');
 ASSERT NOT EXISTS(SELECT FROM api.search_senses('余韻 別れ'));
 ASSERT NOT EXISTS(SELECT FROM api.search_senses('別れ',source_ids=>ARRAY['1']));
 ASSERT EXISTS(SELECT FROM api.search_senses('別れ　心 残る') WHERE id='701' AND sense_id='12'
   AND sense_number=2 AND sense_status='ai_draft' AND summary LIKE '別れ%' AND jsonb_array_length(summary_highlights)=3);
 ASSERT EXISTS(SELECT FROM api.search_senses('心ノ殘ル') WHERE id='701' AND summary LIKE '%心ノ殘ル');
 ASSERT (SELECT count(DISTINCT id) FROM api.search_senses('会えない人を思い出すと心が温まる',true) WHERE id IN ('701','702'))=2;
 ASSERT EXISTS(SELECT FROM api.search_senses('寂しい',true) WHERE id='706' AND match_kind='emotion');
 ASSERT (SELECT array_agg(id ORDER BY id) FROM api.search_senses('寂しい',true,source_ids=>ARRAY['9000000001']))
    = ARRAY['703','704'];
 ASSERT (SELECT count(*) FROM api.search_senses('苦悩・悲哀',true,1,0,ARRAY['9000000001']))=2;
 ASSERT (SELECT count(*) FROM api.search_senses('苦悩・悲哀',true,1,1,ARRAY['9000000001']))=1;
 ASSERT NOT EXISTS(SELECT FROM api.search_senses('別れ OR 余韻'));
 BEGIN PERFORM api.search_fuzzy('a b'); RAISE EXCEPTION 'multiple words accepted'; EXCEPTION WHEN invalid_parameter_value THEN NULL; END;
 BEGIN PERFORM api.search_senses(repeat('語 ',17)); RAISE EXCEPTION 'too many terms'; EXCEPTION WHEN invalid_parameter_value THEN NULL; END;
 BEGIN PERFORM api.search_senses('心',source_ids=>ARRAY[]::text[]); RAISE EXCEPTION 'empty sources'; EXCEPTION WHEN invalid_parameter_value THEN NULL; END;
END $$;
SET LOCAL ROLE kokusho_publisher;
UPDATE published.entry_details SET detail='{"senses":[{"id":"1","definition_original":"惜別"}]}' WHERE lexeme_id=701;
DELETE FROM published.entry_documents WHERE lexeme_id=704;
SET LOCAL ROLE kokusho_anon;
DO $$ BEGIN
 ASSERT NOT EXISTS(SELECT FROM api.search_senses('余韻'));
 ASSERT EXISTS(SELECT FROM api.search_senses('惜別') WHERE id='701');
 ASSERT NOT EXISTS(SELECT FROM published.emotion_words WHERE lexeme_id=704);
END $$;
ROLLBACK;
