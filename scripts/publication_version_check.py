"""Check every pre-existing publication row during a legacy merge."""
from psycopg import sql


def check_versions(conn, table, retired, updated):
    # LIMIT 1 favours a nested loop even though a successful publication
    # always inspects the entire snapshot. Aggregate to allow a hash join.
    query = sql.SQL("""
        SELECT 1 FROM {} b LEFT JOIN published.entry_details d USING (lexeme_id)
        WHERE b.lexeme_id <> ALL(%s::bigint[])
          AND (d.lexeme_id IS NULL OR (b.lexeme_id <> ALL(%s::bigint[]) AND
              (b.rel<>d.tableoid OR b.pos<>d.ctid OR b.version<>d.xmin)))
        HAVING count(*) > 0
    """).format(sql.Identifier('pg_temp', table))
    previous = conn.execute("SELECT current_setting('work_mem') AS memory").fetchone()['memory']
    conn.execute("SET LOCAL work_mem='80MB'")
    changed = conn.execute(query, (list(retired), list(updated))).fetchone()
    conn.execute("SELECT set_config('work_mem', %s, true)", (previous,))
    if changed:
        raise ValueError('Unrelated published entry changed or disappeared')
