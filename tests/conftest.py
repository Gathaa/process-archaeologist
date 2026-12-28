"""Tests use a real PostgreSQL database, because the logic lives in SQL.

Set TEST_DATABASE_URL to an empty database. Its tables are cleared before each test.
"""

import os
from datetime import UTC, datetime, timedelta

import pytest

from process_archaeologist.db import connect, create_schema
from process_archaeologist.importer import Event, store

URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/archaeologist_test"
)


@pytest.fixture
def conn():
    with connect(URL) as connection:
        create_schema(connection)
        connection.execute("TRUNCATE logs RESTART IDENTITY CASCADE")
        connection.commit()
        yield connection


@pytest.fixture
def make_log(conn):
    """make_log({"c1": [("A", "Ann", 0), ("B", "Bob", 5)]}) -> log id. Times are in hours."""

    def build(cases: dict[str, list[tuple[str, str | None, float]]]) -> int:
        start = datetime(2026, 1, 1, tzinfo=UTC)
        events = [
            Event(case, activity, start + timedelta(hours=hour), actor)
            for case, steps in cases.items()
            for activity, actor, hour in steps
        ]
        return store(conn, "test", events)

    return build
