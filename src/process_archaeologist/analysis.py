"""Questions about how the process really runs. The work is done in SQL, next to the data."""

import psycopg

SUMMARY = """
WITH cases AS (
    SELECT case_id, max(occurred_at) - min(occurred_at) AS duration
    FROM events WHERE log_id = %(log)s GROUP BY case_id
)
SELECT (SELECT count(*) FROM events WHERE log_id = %(log)s)::int AS events,
       count(*)::int AS cases,
       (extract(epoch FROM percentile_cont(0.5) WITHIN GROUP (ORDER BY duration)) / 3600)::float
           AS median_hours,
       (extract(epoch FROM percentile_cont(0.9) WITHIN GROUP (ORDER BY duration)) / 3600)::float
           AS p90_hours
FROM cases
"""

ACTIVITIES = """
SELECT activity, count(*)::int AS events, count(DISTINCT case_id)::int AS cases
FROM events WHERE log_id = %(log)s
GROUP BY activity ORDER BY events DESC, activity
"""

# "Directly follows": b comes straight after a in the same case.
EDGES = """
WITH steps AS (
    SELECT activity AS source,
           lead(activity) OVER w AS target,
           lead(occurred_at) OVER w - occurred_at AS wait
    FROM events WHERE log_id = %(log)s
    WINDOW w AS (PARTITION BY case_id ORDER BY occurred_at, seq)
)
SELECT source, target, count(*)::int AS count,
       (extract(epoch FROM percentile_cont(0.5) WITHIN GROUP (ORDER BY wait)) / 3600)::float
           AS median_wait_hours
FROM steps WHERE target IS NOT NULL
GROUP BY source, target ORDER BY count DESC, source, target
"""

# A variant is one distinct path from start to end.
VARIANTS = """
WITH paths AS (
    SELECT case_id, array_agg(activity ORDER BY occurred_at, seq) AS path
    FROM events WHERE log_id = %(log)s GROUP BY case_id
)
SELECT path, count(*)::int AS cases,
       (count(*) / sum(count(*)) OVER ())::float AS share,
       count(*) OVER ()::int AS total_variants
FROM paths GROUP BY path ORDER BY cases DESC, path LIMIT %(limit)s
"""

CASE = """
SELECT activity, occurred_at, actor
FROM events WHERE log_id = %(log)s AND case_id = %(case)s ORDER BY occurred_at, seq
"""


def log_exists(conn: psycopg.Connection, log_id: int) -> bool:
    return conn.execute("SELECT 1 FROM logs WHERE id = %s", (log_id,)).fetchone() is not None


def summary(conn: psycopg.Connection, log_id: int) -> dict:
    return conn.execute(SUMMARY, {"log": log_id}).fetchone()


def activities(conn: psycopg.Connection, log_id: int) -> list[dict]:
    return conn.execute(ACTIVITIES, {"log": log_id}).fetchall()


def edges(conn: psycopg.Connection, log_id: int) -> list[dict]:
    return conn.execute(EDGES, {"log": log_id}).fetchall()


def variants(conn: psycopg.Connection, log_id: int, limit: int = 10) -> list[dict]:
    return conn.execute(VARIANTS, {"log": log_id, "limit": limit}).fetchall()


def case_history(conn: psycopg.Connection, log_id: int, case_id: str) -> list[dict]:
    return conn.execute(CASE, {"log": log_id, "case": case_id}).fetchall()
