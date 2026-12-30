-- Editorial citation and image changes often leave the searchable projection
-- unchanged. Keep those rows and their full-text index entries in place.
SET ROLE kokusho_owner;

CREATE OR REPLACE FUNCTION published.refresh_entry_rank() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
  INSERT INTO published.entry_rank AS current_rank(lexeme_id,sources,has_modern)
  VALUES (
    NEW.lexeme_id, published.entry_source_ids(NEW.detail),
    coalesce(NEW.detail->'senses'->0->>'definition_modern','')<>'')
  ON CONFLICT (lexeme_id) DO UPDATE
  SET sources=excluded.sources,has_modern=excluded.has_modern
  WHERE (current_rank.sources,current_rank.has_modern)
     IS DISTINCT FROM (excluded.sources,excluded.has_modern);
  RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION published.refresh_discovery() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
  IF TG_OP='INSERT'
     OR NEW.lexeme_id IS DISTINCT FROM OLD.lexeme_id
     OR (NEW.detail->'senses' IS DISTINCT FROM OLD.detail->'senses' AND EXISTS (
       SELECT 1
       FROM published.sense_rows(OLD.lexeme_id,OLD.detail) old_sense
       FULL JOIN published.sense_rows(NEW.lexeme_id,NEW.detail) new_sense USING(ordinal)
       WHERE old_sense IS DISTINCT FROM new_sense
     )) THEN
    WITH next_senses AS MATERIALIZED (
      SELECT * FROM published.sense_rows(NEW.lexeme_id,NEW.detail)
    ), removed AS (
      DELETE FROM published.sense_documents s
      WHERE s.lexeme_id=OLD.lexeme_id AND NOT EXISTS (
        SELECT 1 FROM next_senses n WHERE (n.lexeme_id,n.ordinal)=(s.lexeme_id,s.ordinal))
    )
    INSERT INTO published.sense_documents(lexeme_id,ordinal,sense_id,modern,original,status,sources)
    SELECT n.* FROM next_senses n
    WHERE NOT EXISTS (
      SELECT 1 FROM published.sense_documents s
      WHERE (s.lexeme_id,s.ordinal)=(n.lexeme_id,n.ordinal)
        AND (s.sense_id,s.modern,s.original,s.status,s.sources)
          IS NOT DISTINCT FROM (n.sense_id,n.modern,n.original,n.status,n.sources))
    ON CONFLICT (lexeme_id,ordinal) DO UPDATE
    SET sense_id=excluded.sense_id,modern=excluded.modern,original=excluded.original,
        status=excluded.status,sources=excluded.sources;
  END IF;

  IF NEW.detail#>>'{source_transcription,dataset}'='wlsp'
     OR (TG_OP='UPDATE' AND OLD.detail#>>'{source_transcription,dataset}'='wlsp') THEN
    WITH next_word AS MATERIALIZED (
      SELECT * FROM published.emotion_row(NEW.lexeme_id,NEW.detail)
    ), removed AS (
      DELETE FROM published.emotion_words e
      WHERE e.lexeme_id=OLD.lexeme_id AND NOT EXISTS (
        SELECT 1 FROM next_word n WHERE n.lexeme_id=e.lexeme_id)
    )
    INSERT INTO published.emotion_words AS current_word(lexeme_id,word,code,category)
    SELECT * FROM next_word
    ON CONFLICT (lexeme_id) DO UPDATE
    SET word=excluded.word,code=excluded.code,category=excluded.category
    WHERE (current_word.word,current_word.code,current_word.category)
       IS DISTINCT FROM (excluded.word,excluded.code,excluded.category);
  END IF;
  RETURN NEW;
END $$;

RESET ROLE;
