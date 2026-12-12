-- The Ver.202510 index assigns 0634 twice. 23603–23646 are on the left
-- leaf of NDL 992954/396 (printed 0643). Preserve TSV cells and citation
-- offsets in full, updating only the public image destination and attribution.
SET ROLE kokusho_owner;
SELECT pg_advisory_xact_lock(724019);
CREATE FUNCTION published.genkai_printed_location() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE
  idx jsonb := NEW.detail->'headword_index';
  c jsonb := idx#>'{citations,0}';
  note text := ' 原画像との照合により底本所在とリンクを396コマ左頁に訂正（AI判読・未校正）。';
BEGIN
  IF idx->>'version'='202510' AND idx#>>'{fields,底本所在}' IN ('0634a','0634b','0634c')
     AND idx#>>'{fields,底本画像}'='https://dl.ndl.go.jp/pid/992954/1/392'
     AND c->>'source_id'='992954' AND c->>'page'='392'
     AND c->>'evidence_kind'='published_headword_index' THEN
    c:=c||jsonb_build_object('page',396,'source_url','https://dl.ndl.go.jp/pid/992954/1/396',
          'canvas_id','https://dl.ndl.go.jp/api/iiif/992954/canvas/396');
    c:=jsonb_set(c,'{attribution,changes}',to_jsonb((idx->>'changes')||note));
    idx:=jsonb_set(idx,'{citations,0}',c)||jsonb_build_object(
      'location','0643'||right(idx#>>'{fields,底本所在}',1),'changes',(idx->>'changes')||note,
      'location_review',jsonb_build_object('status','ai_unreviewed',
      'image_sha256','be2f865620a41a9a8bf931f04ca91d92c0cc030ce933248b9770c5871806e695',
      'index_image_sha256','b0ab600e7a0d80263252f8b9d35065ec5444674b3a13c2de16b5727cebe08e91'));
    NEW.detail:=jsonb_set(NEW.detail,'{headword_index}',idx);
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER genkai_printed_location BEFORE INSERT OR UPDATE OF detail ON published.entry_details
FOR EACH ROW WHEN (NEW.detail#>>'{headword_index,entry_id}' BETWEEN 'GENKAI:023603' AND 'GENKAI:023646')
EXECUTE FUNCTION published.genkai_printed_location();
REVOKE ALL ON FUNCTION published.genkai_printed_location() FROM PUBLIC;
UPDATE published.entry_details SET detail=detail
WHERE detail#>>'{headword_index,entry_id}' BETWEEN 'GENKAI:023603' AND 'GENKAI:023646';
RESET ROLE;
