SET ROLE kokusho_owner;
-- Preserve original vendor mappings in migration 002. Resolve the three
-- observed chains so both endpoints share the same search key.
UPDATE public.synonyms a SET normalized=b.normalized FROM public.synonyms b WHERE a.normalized=b.target;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM public.synonyms a JOIN public.synonyms b ON a.normalized=b.target) THEN
 RAISE EXCEPTION 'Variant mapping has an unresolved chain or cycle'; END IF;
END $$;
UPDATE published.lookup_normalization SET
 targets=(SELECT string_agg(target,'' ORDER BY target COLLATE "C") FROM public.synonyms),
 replacements=(SELECT string_agg(normalized,'' ORDER BY target COLLATE "C") FROM public.synonyms);
UPDATE published.lookup_forms SET match_key=published.word_key(surface) WHERE surface ~ '[亝斊檱]';
REINDEX INDEX published.entry_documents_pgroonga_idx;
REINDEX INDEX published.example_documents_pgroonga_idx;
REINDEX INDEX published.ocr_pages_pgroonga_idx;
RESET ROLE;
