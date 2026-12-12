BEGIN;
INSERT INTO published.lookup_normalization SELECT true,'笔衟','筆道' ON CONFLICT(singleton) DO NOTHING;
INSERT INTO published.entry_documents VALUES (99991,'をかし','をかし','形容詞','{}','FIXTURE','FIXTURE','をかし',1),(99992,'筆道','ひつどう','名詞','{}','FIXTURE','FIXTURE','ひつどう',1);
INSERT INTO published.entry_details VALUES
(99991,'{"id":"99991","headword":"をかし","reading":"をかし","part_of_speech":"形容詞","senses":[{"id":"1","definition_modern":"FIXTURE ONLY","review_status":"fixture","citations":[{"title":"FIXTURE","page":1,"source_url":"https://dl.ndl.go.jp/pid/1/1/1","rights":{"label":"fixture"}}]}]}'),
(99992,'{"id":"99992","headword":"筆道","reading":"ひつどう","senses":[]}');
INSERT INTO published.lookup_forms(lexeme_id,surface,match_key,form_type) VALUES (99991,'をかしき',published.word_key('をかしき'),'inflected'),(99991,'をかし',published.word_key('をかし'),'headword'),(99992,'筆道',published.word_key('筆道'),'headword');
-- An untranslated exact headword must not hide an explained exact inflection.
INSERT INTO published.entry_documents VALUES (99993,'をかしき','をかしき',NULL,'{}','FIXTURE','FIXTURE','をかしき',1);
INSERT INTO published.entry_details SELECT 99993,jsonb_set(jsonb_set(detail,'{id}','"99993"'),'{senses,0,definition_modern}','""') FROM published.entry_details WHERE lexeme_id=99991;
INSERT INTO published.lookup_forms(lexeme_id,surface,match_key,form_type) VALUES (99993,'をかしき',published.word_key('をかしき'),'headword');
-- Image-derived reading outranks a raw OCR headword, below the modern gloss.
INSERT INTO published.entry_documents VALUES (99994,'をかしき','をかしき',NULL,'{}','FIXTURE','FIXTURE','をかしき',1);
INSERT INTO published.entry_details
 SELECT 99994,detail||'{"id":"99994","machine_extraction":{"definition_status":"extracted","citations":[{"evidence_kind":"image_transcription_unreviewed"}]}}'::jsonb
 FROM published.entry_details WHERE lexeme_id=99993;
INSERT INTO published.lookup_forms(lexeme_id,surface,match_key,form_type) VALUES (99994,'をかしき',published.word_key('をかしき'),'reading');
-- A kana-equivalent image gloss remains visible even with a literal OCR hit.
INSERT INTO published.lookup_forms(lexeme_id,surface,match_key,form_type) VALUES
 (99994,'タケ',published.word_key('タケ'),'reading'),
 (99993,'たけ',published.word_key('たけ'),'headword');
INSERT INTO published.entry_redirects VALUES (99887,99992,'{"id":"99887"}','{"lexeme_id":99887}','[]','{}');
SET LOCAL ROLE kokusho_anon;
DO $$ BEGIN
 ASSERT api.get_entry('99887')->>'id'='99992';
 ASSERT api.get_entry('99887')->>'previous_entry_id'='99887';
 ASSERT NOT (api.get_entry('99992')?'previous_entry_id');
 ASSERT NOT has_column_privilege(current_user,'published.entry_redirects','previous_detail','SELECT');
END $$;
DO $$ DECLARE result jsonb; BEGIN
 ASSERT api.lookup_word('ヲカシキ')#>>'{candidates,0,entry_id}'='99991';
 ASSERT api.lookup_word('ヲカシキ')#>>'{candidates,0,match_type}'='normalized';
 ASSERT api.lookup_word('たけ',1)#>>'{candidates,0,entry_id}'='99994';
 ASSERT api.lookup_word('たけ',1)#>>'{candidates,0,match_type}'='normalized';
 ASSERT api.lookup_text('たけ',1)#>>'{matches,0,candidates,0,entry_id}'='99994';
 ASSERT published.word_key('タミソ')=published.word_key('たみそ');
 ASSERT published.word_key('タミソ')<>published.word_key('たみぞ');
 ASSERT published.word_key('ヱ')<>published.word_key('え');
 result:=api.lookup_at('𠮷いとをかしきもの',4);
 ASSERT result->>'offset_unit'='unicode_codepoint';
 ASSERT result->'candidates'->0->>'surface'='をかしき';
 ASSERT result->'candidates'->0->>'start'='3';
 ASSERT result->'candidates'->0->>'end'='7';
 ASSERT api.lookup_word('をかしき')->'candidates'->0->>'headword'='をかし';
 ASSERT api.lookup_word('をかしき')->'candidates'->0->>'entry_id'='99991';
 ASSERT api.lookup_word('をかしき',2)#>>'{candidates,1,entry_id}'='99994';
 ASSERT api.lookup_text('をかしき',2)#>>'{matches,0,candidates,1,entry_id}'='99994';
 ASSERT jsonb_array_length(api.lookup_word('A OR B')->'candidates')=0;
 ASSERT jsonb_array_length(api.lookup_word('笔衟')->'candidates')=1;
 ASSERT jsonb_array_length(api.lookup_text(E'をか\nしき')->'matches')=0;
 ASSERT jsonb_array_length(api.lookup_text('をかしき')->'matches')=2;
 -- A long inflection near the end must survive both group and byte limits.
 result:=api.lookup_text(repeat('筆道',300)||'をかしき',5);
 ASSERT (result->>'truncated')::boolean AND octet_length(result::text)<=250000;
 ASSERT jsonb_array_length(result->'matches')<=256;
 ASSERT result#>>'{matches,-2,surface}'='をかしき';
 ASSERT result#>>'{matches,-1,surface}'='をかし';
 ASSERT result#>>'{matches,-1,start}'='600';
 ASSERT result#>>'{matches,0,start}'='0';
 result:=api.lookup_text(repeat('をかしき',120),5);
 ASSERT (result->>'truncated')::boolean AND octet_length(result::text)<=250000;
 ASSERT result#>>'{matches,0,surface}'='をかしき';
 ASSERT jsonb_array_length(result->'matches')=240;
 ASSERT result#>>'{matches,-1,surface}'='をかし';
 ASSERT NOT EXISTS(SELECT 1 FROM jsonb_array_elements(result->'matches') AS m
                   WHERE jsonb_array_length(m->'candidates')<1);
 result:=api.lookup_batch('[{"key":"b","q":"をかしき"},{"key":"a","q":"none"}]');
 ASSERT result->'results'->0->>'key'='b';
 ASSERT result->'results'->1->>'key'='a';
 BEGIN PERFORM api.lookup_at('あ',1);RAISE EXCEPTION 'accepted invalid position';EXCEPTION WHEN invalid_parameter_value THEN NULL;END;
 BEGIN PERFORM api.lookup_text(repeat('あ',1025));RAISE EXCEPTION 'accepted long text';EXCEPTION WHEN invalid_parameter_value THEN NULL;END;
 BEGIN PERFORM api.lookup_batch('[{"key":"a","q":"x"},{"key":"a","q":"y"}]');RAISE EXCEPTION 'accepted duplicate';EXCEPTION WHEN invalid_parameter_value THEN NULL;END;
 ASSERT NOT has_table_privilege(current_user,'published.lookup_forms','INSERT');
 ASSERT NOT has_schema_privilege(current_user,'ingest','USAGE');
 ASSERT published.match_positions('𠮷やんごとなき 筆道','やんごとなき OR 笔衟 -川','query','published.ocr_pages_pgroonga_idx')='[[1,6],[8,2]]'::jsonb;
 ASSERT published.match_positions('','山','literal','published.ocr_pages_pgroonga_idx')='[]'::jsonb;
 ASSERT published.match_positions('山','川','literal','published.ocr_pages_pgroonga_idx')='[]'::jsonb;
 ASSERT published.match_positions('𠮷㋿','令和','literal','published.ocr_pages_pgroonga_idx')='[[1,1]]'::jsonb;
 ASSERT NOT EXISTS(SELECT 1 FROM public.synonyms WHERE published.match_positions(target,normalized,'literal','published.ocr_pages_pgroonga_idx')<>'[[0,1]]'::jsonb);
END $$;
ROLLBACK;
