import pytest
from fastapi.testclient import TestClient

from process_archaeologist.api import app

from .conftest import URL

CSV = (
    "case_id,activity,timestamp,actor\n"
    "c1,Ask,2026-01-01T08:00:00,Ann\n"
    "c1,Approve,2026-01-01T10:00:00,Ann\n"
)


@pytest.fixture
def client(conn, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.delenv("LOAD_DEMO", raising=False)
    with TestClient(app) as client:
        yield client


def upload(client, content, **columns):
    return client.post("/api/logs", files={"file": ("log.csv", content)}, data=columns)


def test_upload_then_explore_then_check(client):
    log = upload(client, CSV).json()["id"]
    body = client.get(f"/api/logs/{log}/overview").json()
    assert body["summary"] == {"events": 2, "cases": 1, "median_hours": 2.0, "p90_hours": 2.0}

    rules = "rules: [{name: r, type: different_people, first: Ask, second: Approve}]"
    [result] = client.post(f"/api/logs/{log}/check", json={"policy": rules}).json()
    assert result["violations"][0]["case_id"] == "c1"

    history = client.get(f"/api/logs/{log}/cases/c1").json()
    assert [step["activity"] for step in history] == ["Ask", "Approve"]
    assert history[0]["occurred_at"] in ("2026-01-01T08:00:00Z", "2026-01-01T08:00:00+00:00")


def test_other_column_names_can_be_mapped(client):
    content = "id,step,when\nc1,Ask,2026-01-01\n"
    columns = {"case_column": "id", "activity_column": "step", "time_column": "when"}
    assert upload(client, content, **columns).status_code == 201


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("a,b\n1,2\n", "Missing column"),
        ("case_id,activity,timestamp\nc1,Ask,yesterday\n", "Line 2"),
        ("case_id,activity,timestamp\n,Ask,2026-01-01\n", "Line 2"),
        ("case_id,activity,timestamp\n", "no events"),
        (b"\xff\xfe\x00", "UTF-8"),
    ],
)
def test_a_bad_file_is_explained_and_leaves_nothing_behind(client, content, message):
    response = upload(client, content)
    assert response.status_code == 422
    assert message in response.json()["detail"]
    assert client.get("/api/logs").json() == []


def test_unknown_logs_and_cases_are_404(client):
    assert client.get("/api/logs/999/overview").status_code == 404
    log = upload(client, CSV).json()["id"]
    assert client.get(f"/api/logs/{log}/cases/nope").status_code == 404


def test_a_bad_policy_is_422(client):
    log = upload(client, CSV).json()["id"]
    assert client.post(f"/api/logs/{log}/check", json={"policy": "rules: ["}).status_code == 422
