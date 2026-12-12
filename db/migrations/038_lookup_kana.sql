-- Keep published forms and quoted readings verbatim. Fold only the full-width
-- katakana with one-to-one hiragana counterparts, including historic kana.
SET ROLE kokusho_owner;
LOCK TABLE published.lookup_forms IN SHARE ROW EXCLUSIVE MODE;
WITH kana AS (
 SELECT string_agg(chr(n),'' ORDER BY n) katakana,
        string_agg(chr(n-96),'' ORDER BY n) hiragana
 FROM generate_series(ascii('ァ'),ascii('ヶ')) AS k(n)
)
UPDATE published.lookup_normalization
SET targets=targets||katakana||'ヽヾ', replacements=replacements||hiragana||'ゝゞ'
FROM kana WHERE singleton;
DO $$ BEGIN
 IF published.word_key('ヰヱヲハガヽヾ') IS DISTINCT FROM published.word_key('ゐゑをはがゝゞ')
 OR published.word_key('ヰ')=published.word_key('い') THEN
   RAISE EXCEPTION 'Historical kana lookup mapping conflict';
 END IF;
END $$;
UPDATE published.lookup_forms SET match_key=published.word_key(surface)
WHERE normalize(surface,NFC) COLLATE "C" ~ '[ァ-ヶヽヾ]' AND match_key<>published.word_key(surface);
RESET ROLE;
