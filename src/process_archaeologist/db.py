"""Database connection and schema."""

import os
from importlib.resources import files

import psycopg
from psycopg.rows import dict_row

DEFAULT_URL = "postgresql://postgres:postgres@localhost:5432/archaeologist"


# Shared by every connection: rows as dicts, and times always in UTC.
CONNECTION_OPTIONS = {"row_factory": dict_row, "options": "-c timezone=UTC"}


def database_url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_URL)


def connect(url: str | None = None) -> psycopg.Connection:
    return psycopg.connect(url or database_url(), **CONNECTION_OPTIONS)


def create_schema(conn: psycopg.Connection) -> None:
    conn.execute(files(__package__).joinpath("schema.sql").read_text(encoding="utf-8"))
