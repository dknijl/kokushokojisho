BEGIN ISOLATION LEVEL REPEATABLE READ;
SET LOCAL enable_seqscan = off;
SET LOCAL jit = off;
DO $$
BEGIN
    IF current_database() <> 'kojimaru_editorial_qa' OR NOT EXISTS (
        SELECT FROM published.provisional_releases
        WHERE source_id='ninjal:unidic' AND artifact_id='__PIN__'
    ) OR NOT EXISTS (
        SELECT FROM pg_index WHERE indexrelid='published.editorial_forms_pgroonga'::regclass AND indisvalid
    ) THEN RAISE EXCEPTION 'Expected QA with pinned UniDic and PGroonga forms index';
    END IF;
END $$;

CREATE TEMP TABLE wanted ON COMMIT DROP AS
SELECT word FROM jsonb_array_elements_text(convert_from(decode('__WORDS__','hex'),'UTF8')::jsonb) w(word);

-- Serialize concurrent fills for the same spelling via ON CONFLICT. On a
-- serialization failure the whole transaction can be retried.
WITH missing AS MATERIALIZED (
    SELECT word FROM wanted w WHERE NOT EXISTS (
        SELECT FROM editorial_lookup.unidic u WHERE u.artifact='__PIN__' AND u.spelling=w.word)
), hits AS MATERIALIZED (
    SELECT m.word,d.lexeme_id
    FROM missing m CROSS JOIN LATERAL (
        SELECT lexeme_id FROM published.entry_documents
        WHERE forms @> ARRAY[m.word] AND m.word=ANY(forms) OFFSET 0
    ) d JOIN published.entry_rank r USING (lexeme_id)
    WHERE r.sources ? '9000000002'
), matches AS (
    SELECT h.word, jsonb_agg(jsonb_build_array(u->>'lemma_id',e.detail->>'headword',
            e.detail->>'part_of_speech',v->>5,v->>0,v->>1,g->'editions')
        ORDER BY (u->>'lemma_id')::bigint % 64, (u->>'lemma_id') COLLATE "C",
            (e.detail->>'headword') COLLATE "C", coalesce(e.detail->>'reading','*') COLLATE "C",
            (e.detail->>'part_of_speech') COLLATE "C", gi, vi) AS variants
    FROM hits h JOIN published.entry_details e USING (lexeme_id)
    CROSS JOIN LATERAL (SELECT e.detail->'unidic' AS u) ud
    CROSS JOIN LATERAL jsonb_array_elements(u->'groups') WITH ORDINALITY gs(g,gi)
    CROSS JOIN LATERAL jsonb_array_elements(g->'variants') WITH ORDINALITY vs(v,vi)
    WHERE v->>4=h.word AND e.detail->>'artifact_id'='__PIN__'
    GROUP BY h.word
)
INSERT INTO editorial_lookup.unidic
SELECT '__PIN__',word,coalesce(variants,'[]'::jsonb) FROM missing LEFT JOIN matches USING(word)
ON CONFLICT DO NOTHING;

SELECT json_build_array('u',word,variants) FROM wanted w JOIN editorial_lookup.unidic u
ON u.artifact='__PIN__' AND u.spelling=w.word;

-- Other dictionaries change with each registration. Always use live rows.
SELECT json_build_array('d',d.lexeme_id::text,r.sources,d.headword,d.reading)
FROM wanted w JOIN published.entry_documents d ON d.headword=w.word
JOIN published.entry_rank r USING(lexeme_id)
WHERE d.reading <> '' AND NOT r.sources ? '9000000002';
COMMIT;
