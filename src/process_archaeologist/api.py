"""HTTP API. If the web app has been built, it is served from the same address."""

import io
import os
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from . import analysis, policy, synthetic
from .db import CONNECTION_OPTIONS, create_schema, database_url
from .importer import Columns, InvalidLog, read_csv, store

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
DEMO_NAME = "Demo procurement log"


class PolicyRequest(BaseModel):
    policy: str = Field(max_length=20_000)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    with ConnectionPool(
        database_url(), min_size=1, max_size=10, kwargs=CONNECTION_OPTIONS, open=True
    ) as pool:
        pool.wait(timeout=30)
        with pool.connection() as conn:
            create_schema(conn)
            empty = conn.execute("SELECT 1 FROM logs LIMIT 1").fetchone() is None
            if empty and os.getenv("LOAD_DEMO") == "1":
                store(conn, DEMO_NAME, synthetic.generate()[0])
        app.state.pool = pool
        yield


app = FastAPI(title="Process Archaeologist", version="0.1.0", lifespan=lifespan)


def get_connection(request: Request) -> Iterator[psycopg.Connection]:
    with request.app.state.pool.connection() as conn:
        yield conn


Db = Annotated[psycopg.Connection, Depends(get_connection)]


def existing_log(log_id: int, conn: Db) -> int:
    if not analysis.log_exists(conn, log_id):
        raise HTTPException(404, "Log not found")
    return log_id


LogId = Annotated[int, Depends(existing_log)]


@app.exception_handler(InvalidLog)
@app.exception_handler(policy.InvalidPolicy)
def bad_input(_: Request, error: ValueError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=422)


@app.get("/api/health")
def health(conn: Db) -> dict[str, str]:
    conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/logs")
def list_logs(conn: Db) -> list[dict]:
    return conn.execute("SELECT id, name, imported_at FROM logs ORDER BY id DESC").fetchall()


@app.post("/api/logs", status_code=201)
def upload_log(
    conn: Db,
    file: Annotated[UploadFile, File()],
    case_column: Annotated[str, Form()] = "case_id",
    activity_column: Annotated[str, Form()] = "activity",
    time_column: Annotated[str, Form()] = "timestamp",
    actor_column: Annotated[str, Form()] = "actor",
) -> dict[str, int]:
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The file is larger than 20 MB")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InvalidLog("The file is not UTF-8 text") from None
    if "\x00" in text:
        raise InvalidLog("The file contains binary data")
    columns = Columns(case_column, activity_column, time_column, actor_column)
    name = Path(file.filename or "Uploaded log").name[:200]
    return {"id": store(conn, name, read_csv(io.StringIO(text, newline=""), columns))}


@app.get("/api/logs/{log_id}/overview")
def overview(log_id: LogId, conn: Db) -> dict:
    return {
        "summary": analysis.summary(conn, log_id),
        "activities": analysis.activities(conn, log_id),
        "edges": analysis.edges(conn, log_id),
        "variants": analysis.variants(conn, log_id),
    }


@app.get("/api/logs/{log_id}/cases/{case_id:path}")
def case(log_id: LogId, case_id: str, conn: Db) -> list[dict]:
    history = analysis.case_history(conn, log_id, case_id)
    if not history:
        raise HTTPException(404, "Case not found")
    return history


@app.post("/api/logs/{log_id}/check")
def check(log_id: LogId, body: PolicyRequest, conn: Db) -> list[dict]:
    return policy.check(conn, log_id, policy.parse(body.policy))


_web = Path(os.getenv("WEB_DIR", "web/dist"))
if _web.is_dir():
    app.mount("/", StaticFiles(directory=_web, html=True), name="web")
