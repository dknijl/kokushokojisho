-- Older index-only publishers must not erase subsequently attached OCR evidence.
SET ROLE kokusho_owner;
CREATE FUNCTION published.preserve_index_extraction() RETURNS trigger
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
CREATE TRIGGER preserve_index_extraction BEFORE UPDATE OF detail ON published.entry_details
FOR EACH ROW EXECUTE FUNCTION published.preserve_index_extraction();
REVOKE ALL ON FUNCTION published.preserve_index_extraction() FROM PUBLIC;
RESET ROLE;
