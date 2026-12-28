"""Policy rules written in YAML and checked in SQL.

Each query returns one row per violating case, with the times that prove it.
"""

from typing import Annotated, Literal

import psycopg
import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class InvalidPolicy(ValueError):
    """The policy cannot be used. The message is safe to show to the user."""


class _Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1)

    def params(self) -> dict:
        return self.model_dump(exclude={"name", "type"})

    def activities(self) -> set[str]:
        return {v for v in self.params().values() if isinstance(v, str)}


class Precedes(_Rule):
    """`second` may only happen if `first` happened earlier in the case."""

    type: Literal["precedes"]
    first: str
    second: str


class NotAfter(_Rule):
    """`activity` may not happen once `after` has happened."""

    type: Literal["not_after"]
    activity: str
    after: str


class AtMostOnce(_Rule):
    type: Literal["at_most_once"]
    activity: str


class DifferentPeople(_Rule):
    """Separation of duties: nobody does both activities in the same case."""

    type: Literal["different_people"]
    first: str
    second: str


class WithinHours(_Rule):
    """After the first `start`, the next `end` must come within `hours`.

    A case where `end` never comes is not reported, because it may still be running.
    """

    type: Literal["within_hours"]
    start: str
    end: str
    hours: float = Field(gt=0)


Rule = Annotated[
    Precedes | NotAfter | AtMostOnce | DifferentPeople | WithinHours, Field(discriminator="type")
]


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rules: list[Rule] = Field(min_length=1, max_length=50)


_FIRSTS = """
WITH ordered AS (
    SELECT case_id, activity, occurred_at, actor,
           row_number() OVER (PARTITION BY case_id ORDER BY occurred_at, seq) AS position
    FROM events WHERE log_id = %(log)s
)
"""

QUERIES = {
    "precedes": _FIRSTS
    + """
SELECT b.case_id,
       %(second)s || ' at ' || to_char(min(b.occurred_at) AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI')
           || ' without an earlier ' || %(first)s AS evidence
FROM ordered b
WHERE b.activity = %(second)s
  AND NOT EXISTS (SELECT 1 FROM ordered a WHERE a.case_id = b.case_id
                  AND a.activity = %(first)s AND a.position < b.position)
GROUP BY b.case_id ORDER BY b.case_id
""",
    "not_after": _FIRSTS
    + """
SELECT x.case_id,
       %(activity)s || ' at ' || to_char(min(x.occurred_at) AT TIME ZONE 'UTC',
           'YYYY-MM-DD HH24:MI') || ', after ' || %(after)s AS evidence
FROM ordered x
WHERE x.activity = %(activity)s
  AND EXISTS (SELECT 1 FROM ordered y WHERE y.case_id = x.case_id
              AND y.activity = %(after)s AND y.position < x.position)
GROUP BY x.case_id ORDER BY x.case_id
""",
    "at_most_once": """
SELECT case_id, %(activity)s || ' happened ' || count(*) || ' times' AS evidence
FROM events WHERE log_id = %(log)s AND activity = %(activity)s
GROUP BY case_id HAVING count(*) > 1 ORDER BY case_id
""",
    "different_people": """
SELECT a.case_id,
       string_agg(DISTINCT a.actor, ', ') || ' did both ' || %(first)s || ' and ' || %(second)s
           AS evidence
FROM events a JOIN events b USING (log_id, case_id, actor)
WHERE a.log_id = %(log)s AND a.activity = %(first)s AND b.activity = %(second)s
GROUP BY a.case_id ORDER BY a.case_id
""",
    "within_hours": _FIRSTS
    + """
, starts AS (
    SELECT DISTINCT ON (case_id) case_id, position, occurred_at
    FROM ordered WHERE activity = %(start)s ORDER BY case_id, position
), pairs AS (
    SELECT DISTINCT ON (s.case_id) s.case_id, e.occurred_at - s.occurred_at AS wait
    FROM starts s JOIN ordered e ON e.case_id = s.case_id
     AND e.activity = %(end)s AND e.position > s.position
    ORDER BY s.case_id, e.position
)
SELECT case_id, round((extract(epoch FROM wait) / 3600)::numeric, 1) || ' hours from '
           || %(start)s || ' to ' || %(end)s AS evidence
FROM pairs WHERE extract(epoch FROM wait) > %(hours)s * 3600 ORDER BY case_id
""",
}


def parse(text: str) -> Policy:
    try:
        return Policy.model_validate(yaml.safe_load(text))
    except yaml.YAMLError:
        raise InvalidPolicy("The policy is not valid YAML") from None
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"])
        raise InvalidPolicy(f"{where or 'policy'}: {first['msg']}") from None


def check(conn: psycopg.Connection, log_id: int, policy: Policy) -> list[dict]:
    known = {
        row["activity"]
        for row in conn.execute("SELECT DISTINCT activity FROM events WHERE log_id = %s", (log_id,))
    }
    results = []
    for rule in policy.rules:
        # A misspelt activity would otherwise look like a perfect pass.
        unknown = sorted(rule.activities() - known)
        violations = conn.execute(QUERIES[rule.type], {"log": log_id, **rule.params()}).fetchall()
        status = "violated" if violations else "not_checked" if unknown else "passed"
        results.append(
            {
                "rule": rule.name,
                "type": rule.type,
                "status": status,
                "unknown_activities": unknown,
                "violations": violations,
            }
        )
    return results
