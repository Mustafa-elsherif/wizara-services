"""Turn every request into a waiting time and whether it had ended.

A closed request waited from creation to closing. An open one had waited until the file
was taken, and its true wait is longer: it is censored, not missing. Leaving open requests
out, as a naive average does, keeps only the quick ones and makes every agency look faster
than it is.

Faults handled here: 2,047 requests closed before they were opened (three of them in
1900) cannot be timed and are set aside; 4,646 closed in the same second they were opened
are kept as instant closures. Every housing request (HPD) and half of the health ones
carry a date without a time, so their waits are known only to the day.
"""

from __future__ import annotations

import duckdb

QUERY = """
CREATE OR REPLACE TABLE requests AS
WITH taken AS (SELECT max(greatest(created, coalesce(closed, created))) AS at FROM raw)
SELECT r.id, r.created, r.agency, r.kind, coalesce(r.detail, '') AS detail,
       coalesce(r.place, '') AS place, r.borough,
       strftime(r.created, '%H:%M:%S') = '00:00:00' AS date_only,
       epoch(r.due - r.created) / 86400 AS due_days,
       r.closed IS NOT NULL AS ended,
       epoch(coalesce(r.closed, t.at) - r.created) / 86400 AS days,
       CASE WHEN r.closed < r.created THEN 'closed before opened'
            WHEN r.closed = r.created THEN 'closed instantly'
            ELSE 'ok' END AS flag
FROM raw r, taken t
"""


def build(db: duckdb.DuckDBPyConnection) -> dict:
    db.execute(QUERY)
    taken = db.execute(
        "SELECT max(greatest(created, coalesce(closed, created))) FROM raw"
    ).fetchone()[0]
    flags = dict(db.execute("SELECT flag, count(*) FROM requests GROUP BY 1").fetchall())
    usable = db.execute("""SELECT count(*), count(*) FILTER (WHERE ended),
                                  count(*) FILTER (WHERE date_only)
                           FROM requests WHERE flag <> 'closed before opened'""").fetchone()
    return {
        "file_taken": str(taken),
        "flags": flags,
        "usable": usable[0],
        "closed": usable[1],
        "still_open": usable[0] - usable[1],
        "date_without_time": usable[2],
    }


def timed(db: duckdb.DuckDBPyConnection, where: str = "TRUE", params=()) -> list[tuple]:
    """(days, ended) for every request that can be timed, filtered by `where`."""
    return db.execute(
        f"""SELECT days, ended FROM requests
                          WHERE flag <> 'closed before opened' AND ({where})""",  # noqa: S608
        list(params),
    ).fetchall()


def closed_by_week(db: duckdb.DuckDBPyConnection, agency: str) -> list[dict]:
    """Share of one agency's requests closed in the file, by the week they were made.

    Older requests have had longer to close, so in an honest record this share can only
    fall from the first week to the last. When it rises instead, closures of older
    requests are missing from the file, and its waits for that agency are too long."""
    rows = db.execute(
        """SELECT date_trunc('week', created)::DATE AS week, count(*), avg(ended::INT)
           FROM requests WHERE flag <> 'closed before opened' AND agency = ?
           GROUP BY 1 ORDER BY 1""",
        [agency],
    ).fetchall()
    return [{"week": str(w), "requests": n, "closed": round(s, 4)} for w, n, s in rows]
