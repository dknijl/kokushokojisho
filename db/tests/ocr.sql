BEGIN;
INSERT INTO published.ocr_sources VALUES ('123','{"id":"123","title":"SYNTHETIC OCR TEST","edition_label":"fixture"}',repeat('a',64),now());
INSERT INTO published.ocr_pages VALUES
 ('123_1','123',1,'筆道 A B','https://dl.ndl.go.jp/pid/123/1/1','https://dl.ndl.go.jp/api/iiif/123/canvas/1'),
 ('123_2','123',2,'A','https://dl.ndl.go.jp/pid/123/1/2','https://dl.ndl.go.jp/api/iiif/123/canvas/2'),
 ('123_3','123',3,'B','https://dl.ndl.go.jp/pid/123/1/3','https://dl.ndl.go.jp/api/iiif/123/canvas/3');
SET LOCAL ROLE kokusho_anon;
DO $$ BEGIN
  ASSERT (SELECT count(*) FROM api.search_ocr('A OR B','query'))=3;
  ASSERT (SELECT count(*) FROM api.search_ocr('A OR B','literal'))=0;
  ASSERT (SELECT count(*) FROM api.search_ocr('A -B','query'))=1;
  ASSERT (SELECT count(*) FROM api.search_ocr('笔衟'))=1;
  ASSERT (SELECT count(*) FROM api.search_ocr('A','literal',1))=2;
  ASSERT (SELECT count(*) FROM api.search_ocr('A','literal',50,0,'999'))=0;
  ASSERT api.get_ocr_page('123_1')->>'raw_text'='筆道 A B';
  ASSERT api.get_ocr_page('123_1')->>'ocr_status'='uncorrected';
  ASSERT api.get_ocr_page('missing') IS NULL;
  ASSERT NOT has_table_privilege(current_user,'published.ocr_pages','INSERT');
  ASSERT NOT has_table_privilege(current_user,'published.ocr_sources','UPDATE');
  ASSERT (api.get_release_info()->>'entry_count')::integer=0;
  ASSERT (api.get_release_info()->>'ocr_page_count')::integer=3;
END $$;
RESET ROLE;
INSERT INTO published.ocr_pages VALUES
 ('123_4','123',4,'原文 ヨロシ','https://dl.ndl.go.jp/pid/123/1/4','https://dl.ndl.go.jp/api/iiif/123/canvas/4');
SET LOCAL ROLE kokusho_anon;
DO $$ BEGIN
  ASSERT (SELECT highlights FROM api.search_ocr('yoroshi'))='[[3,3]]'::jsonb;
  ASSERT api.get_ocr_page('123_4','よろし')->'highlights'='[[3,3]]'::jsonb;
END $$;
ROLLBACK;
