"""Defer fetching OCR bodies until a published heading can match."""
from collections import Counter

SOURCE = '863016'


def candidates(conn, by_anchor=None):
    if by_anchor is None:
        rows = conn.execute("""
            WITH heads AS MATERIALIZED (
                SELECT DISTINCT p.headword FROM published.entry_documents p
                JOIN published.entry_rank r USING(lexeme_id) WHERE r.sources ? %s
            )
            SELECT e.extraction_id, e.machine_headword, e.machine_reading,
                   e.citations, m.citations body_citations
            FROM ocr_candidate.entry e JOIN heads h ON h.headword=e.machine_headword
            LEFT JOIN ocr_candidate.machine_body m USING(source_id,extraction_id)
            WHERE e.source_id=%s AND e.promoted_entry_id IS NULL ORDER BY e.extraction_id
        """, (SOURCE,SOURCE)).fetchall()
        total = conn.execute("""SELECT count(*) n FROM ocr_candidate.entry
            WHERE source_id=%s AND promoted_entry_id IS NULL""", (SOURCE,)).fetchone()['n']
        skipped = Counter(headword_absent=total-len(rows))
    else:
        skipped = Counter()
        keys = []
        for row in conn.execute("""SELECT extraction_id,citations->0 first_ref
                FROM ocr_candidate.entry WHERE source_id=%s AND promoted_entry_id IS NULL""",(SOURCE,)):
            ref = row['first_ref']
            if not ref:
                skipped['empty'] += 1
            elif len(by_anchor.get((ref['page'],ref['start'],ref['end'],ref['quote']), ())) == 1:
                keys.append(row['extraction_id'])
            else:
                skipped['no_unique_headword_anchor'] += 1
        rows = conn.execute("""SELECT e.extraction_id,e.machine_headword,e.machine_reading,
                    e.citations,m.citations body_citations
                FROM ocr_candidate.entry e LEFT JOIN ocr_candidate.machine_body m USING(source_id,extraction_id)
                WHERE e.source_id=%s AND e.promoted_entry_id IS NULL
                  AND e.extraction_id=ANY(%s::text[]) ORDER BY e.extraction_id""", (SOURCE,keys)).fetchall()
        total = len(keys)+sum(skipped.values())
    return rows, +skipped, total


def locked_collection(conn, collect):
    # READ COMMITTED gives us a fresh snapshot after taking the writer lock.
    # If a transaction began or completed during classification, re-evaluate
    # under the lock, including uniqueness and the complete citation checks.
    conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
    conn.execute("SET LOCAL statement_timeout='60s'; SET LOCAL lock_timeout='5s'")
    def snapshot():
        return conn.execute("SELECT pg_current_snapshot()::text AS stamp").fetchone()['stamp']
    before = snapshot()
    result = collect(conn)
    conn.execute("SELECT pg_advisory_xact_lock(724019)")
    if snapshot() != before:
        return collect(conn)
    return result
