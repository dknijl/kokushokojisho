"""Batch the paired metadata edits for already locked citation owners."""
from psycopg.types.json import Jsonb


def write_reassigned_owners(conn, revised):
    changes = []
    for key, row in revised.items():
        if str(row['detail']['id']) != str(key) or int(row['document']['lexeme_id']) != int(key):
            raise ValueError('Reassigned citation owner differs from its document')
        changes.append(dict(id=int(key), detail=row['detail'], summary=row['document']['summary'],
                            search_text=row['document']['search_text']))
    if len({row['id'] for row in changes}) != len(changes):
        raise ValueError('Duplicate citation owner')
    if not changes:
        return
    counts = conn.execute("""
        WITH edits AS MATERIALIZED (
          SELECT * FROM jsonb_to_recordset(%s::jsonb)
            AS c(id bigint,detail jsonb,summary text,search_text text)
        ), changed AS (
          UPDATE published.entry_details d SET detail=c.detail
            FROM edits c WHERE d.lexeme_id=c.id RETURNING d.lexeme_id
        ), indexed AS (
          UPDATE published.entry_documents doc SET summary=c.summary,search_text=c.search_text
            FROM edits c JOIN changed d ON d.lexeme_id=c.id
            WHERE doc.lexeme_id=c.id RETURNING doc.lexeme_id
        )
        SELECT (SELECT count(*) FROM changed) AS details, count(*) AS documents FROM indexed
        """, (Jsonb(changes),)).fetchone()
    if counts['details'] != len(changes) or counts['documents'] != len(changes):
        raise ValueError('Incomplete citation owner update')
