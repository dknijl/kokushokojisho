-- A replay of the original TSV import must not silently drop attached evidence.
SET ROLE kokusho_owner;
CREATE FUNCTION published.preserve_genkai_header() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 IF OLD.detail->'headword_index' ? 'header_binding'
    AND (NEW.detail->'headword_index' IS DISTINCT FROM OLD.detail->'headword_index'
         OR NEW.detail->'senses' IS DISTINCT FROM OLD.detail->'senses') THEN
   RAISE EXCEPTION 'Reconcile Genkai OCR header evidence before replacement'
     USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER preserve_genkai_header BEFORE UPDATE OF detail ON published.entry_details
FOR EACH ROW EXECUTE FUNCTION published.preserve_genkai_header();
REVOKE ALL ON FUNCTION published.preserve_genkai_header() FROM PUBLIC;
RESET ROLE;
