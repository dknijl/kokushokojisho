"""Exact counts using the two partial indexes in index_editorial_counts.sql."""

_SOURCES = {
    'dain': ('1870620','1870644','1870670','1870700','1870727'),
    'jirin': ('863016',),
}


def sense_counts_sql(dictionary, *, hourly=False):
    sources = ','.join(f"'{pid}'" for pid in _SOURCES[dictionary])
    # entry_rank references entry_details. For entries with no indexed
    # senses, check the JSON explicitly: a missing field is not an empty list.
    flags = ''
    if hourly:
        flags = ',0,0'
        if dictionary == 'dain':
            flags = """,
        count(*) FILTER (WHERE blank AND pending),
        count(*) FILTER (WHERE blank AND NOT coalesce(pending,false))"""
    return f"""WITH defined AS (
        SELECT lexeme_id FROM published.entry_details WHERE jsonb_array_length(detail->'senses')=1
        UNION ALL
        SELECT lexeme_id FROM published.entry_details WHERE jsonb_array_length(detail->'senses')>1
    ), scope AS MATERIALIZED (
        SELECT r.lexeme_id, d.lexeme_id IS NOT NULL AS filled
        FROM published.entry_rank r LEFT JOIN defined d USING(lexeme_id)
        WHERE r.sources ?| ARRAY[{sources}]
    ), checked AS (
        SELECT v.detail->'senses'='[]'::jsonb AS blank,
               v.detail#>'{{machine_extraction,editorial_receipt,pending_fields}}' ? 'definition' AS pending
        FROM scope s CROSS JOIN LATERAL (
            SELECT detail FROM published.entry_details WHERE lexeme_id=s.lexeme_id OFFSET 0
        ) v WHERE NOT s.filled
    )
    SELECT '{dictionary}',(SELECT count(*) FROM scope),
        (SELECT count(*) FROM scope WHERE filled),count(*) FILTER (WHERE blank){flags}
    FROM checked;"""
