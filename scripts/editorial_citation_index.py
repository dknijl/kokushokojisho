"""Optional candidate index. Older installations keep the page-only lookup."""

AVAILABLE = """EXISTS (
    SELECT 1 FROM pg_index WHERE indexrelid=to_regclass('published.entry_citation_keys_gin')
    AND indisvalid AND indrelid='published.entry_details'::regclass
    AND has_function_privilege(to_regprocedure('published.editorial_citation_keys(jsonb)'), 'EXECUTE')
)"""
