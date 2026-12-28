"""Read an event log from CSV and store it."""

import csv
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TextIO

import psycopg


class InvalidLog(ValueError):
    """The file cannot be read as an event log. The message is safe to show to the user."""


@dataclass(frozen=True)
class Columns:
    case: str = "case_id"
    activity: str = "activity"
    time: str = "timestamp"
    actor: str = "actor"  # optional in the file


@dataclass(frozen=True)
class Event:
    case_id: str
    activity: str
    occurred_at: datetime
    actor: str | None = None


def read_csv(file: TextIO, columns: Columns) -> Iterator[Event]:
    reader = csv.DictReader(file)
    present = reader.fieldnames or []
    missing = [c for c in (columns.case, columns.activity, columns.time) if c not in present]
    if missing:
        raise InvalidLog(f"Missing column(s): {', '.join(missing)}")
    for row in reader:
        line = reader.line_num
        case, activity = (row[columns.case] or "").strip(), (row[columns.activity] or "").strip()
        if not case or not activity:
            raise InvalidLog(f"Line {line}: case and activity cannot be empty")
        try:
            when = datetime.fromisoformat((row[columns.time] or "").strip())
        except ValueError:
            raise InvalidLog(f"Line {line}: the time is not in ISO 8601 format") from None
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        yield Event(case, activity, when, (row.get(columns.actor) or "").strip() or None)


def store(conn: psycopg.Connection, name: str, events: Iterable[Event]) -> int:
    """Insert a log and its events in one transaction, and return the log id."""
    with conn.transaction(), conn.cursor() as cur:
        log_id = cur.execute(
            "INSERT INTO logs (name) VALUES (%s) RETURNING id", (name,)
        ).fetchone()["id"]
        rows = 0
        statement = "COPY events (log_id, seq, case_id, activity, occurred_at, actor) FROM STDIN"
        with cur.copy(statement) as copy:
            for rows, e in enumerate(events, start=1):
                copy.write_row((log_id, rows, e.case_id, e.activity, e.occurred_at, e.actor))
        if rows == 0:
            raise InvalidLog("The file has no events")
    return log_id
