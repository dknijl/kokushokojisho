-- Match the identity checks and first-citation scope used by the importers.
-- Page and interval overlap must still be checked on the individual citations.
CREATE INDEX entry_extraction_id ON published.entry_details ((detail->>'extraction_id'))
    WHERE detail->>'extraction_id' IS NOT NULL;
CREATE INDEX entry_artifact_id ON published.entry_details ((detail->>'artifact_id'))
    WHERE detail->>'artifact_id' IS NOT NULL;
CREATE INDEX entry_coordinate_source ON published.entry_details
    ((coalesce(detail#>>'{senses,0,citations,0,source_id}',
               detail#>>'{machine_extraction,citations,0,source_id}')));
CREATE INDEX entry_transcription_version ON published.entry_details
    ((detail->'transcription'->>'version')) WHERE detail->'transcription'->>'version' IS NOT NULL;
