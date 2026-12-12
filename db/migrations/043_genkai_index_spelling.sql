-- Reconcile only the TSV spelling in five scan 139 bindings. The printed
-- heading, full extraction, source, senses and identity must otherwise match.
SET ROLE kokusho_owner;
SELECT pg_advisory_xact_lock(724019);
CREATE OR REPLACE FUNCTION published.preserve_index_extraction() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE
  m jsonb := OLD.detail->'machine_extraction';
  b jsonb := m->'index_binding';
  path constant text[] := '{machine_extraction,index_binding,index_spelling}';
BEGIN
 IF m ? 'index_binding'
    AND (NEW.detail->'machine_extraction' IS DISTINCT FROM m
      OR NEW.detail->'headword_index'->>'entry_id' IS DISTINCT FROM OLD.detail->'headword_index'->>'entry_id') THEN
   IF current_user='kokusho_owner'
      AND NEW.lexeme_id=OLD.lexeme_id
      AND m->>'run_id'='bfed89b1a1b1c7d60e0c302fc2baf78c21887ee699b1ab391415282c0440e229'
      AND b->>'policy'='reviewed_image_spelling_v1'
      AND b->>'entry_id'=OLD.detail#>>'{headword_index,entry_id}'
      AND b->>'index_spelling'=b->>'matched_headword'
      AND NEW.detail=jsonb_set(OLD.detail,path,NEW.detail#>path,false)
      AND (b->>'entry_id',b->>'matched_headword',NEW.detail#>>path) IN (
        ('GENKAI:005158','隱岐綠靑','隱岐緑青'),('GENKAI:005175','臆說','臆説'),
        ('GENKAI:005178','八分圈儀','八分圏儀'),('GENKAI:005203','送狀','送状'),
        ('GENKAI:005215','御黑戸','御黒戸')) THEN
     RETURN NEW;
   END IF;
   RAISE EXCEPTION 'Index-bound extraction must be reconciled before replacement'
     USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;

UPDATE published.entry_details AS d
SET detail=jsonb_set(detail,'{machine_extraction,index_binding,index_spelling}',to_jsonb(f.spelling),false)
FROM (VALUES
  (759397934372657783,'隱岐緑青'),(875152665534329983,'臆説'),
  (457085058214515219,'八分圏儀'),(211237431986620432,'送状'),
  (1147132034939609722,'御黒戸')) AS f(id,spelling)
WHERE d.lexeme_id=f.id
  AND detail#>>'{machine_extraction,run_id}'='bfed89b1a1b1c7d60e0c302fc2baf78c21887ee699b1ab391415282c0440e229'
  AND detail#>>'{machine_extraction,index_binding,index_spelling}' IS DISTINCT FROM f.spelling;

-- Restore the original rule before the transaction commits.
CREATE OR REPLACE FUNCTION published.preserve_index_extraction() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 IF OLD.detail->'machine_extraction' ? 'index_binding'
    AND (NEW.detail->'machine_extraction' IS DISTINCT FROM OLD.detail->'machine_extraction'
      OR NEW.detail->'headword_index'->>'entry_id' IS DISTINCT FROM OLD.detail->'headword_index'->>'entry_id') THEN
   RAISE EXCEPTION 'Index-bound extraction must be reconciled before replacement'
     USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
RESET ROLE;
