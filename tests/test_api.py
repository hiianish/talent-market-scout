from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.limits import RunLimits
from src.graph.builder import build_graph
from tests.fakes import FakeClient, FakeLLM, intake, jobs, use_client


def make_client(monkeypatch, **limits):
    use_client(monkeypatch, FakeClient([jobs(40)]))
    return TestClient(create_app(build_graph(FakeLLM([intake()])), RunLimits(**limits)))


def test_start_pauses_for_the_plan_then_returns_a_brief(monkeypatch):
    client = make_client(monkeypatch)
    paused = client.post("/api/start", json={"request": "Data Analyst, Bangalore"}).json()
    assert paused["kind"] == "approve_plan"
    done = client.post(
        "/api/resume", json={"thread_id": paused["thread_id"], "decision": {"action": "approve"}}
    ).json()
    assert done["status"] == "complete"
    assert done["markdown"].startswith("# Talent market brief")


def test_a_date_range_can_be_edited_from_the_api(monkeypatch):
    client = make_client(monkeypatch)
    paused = client.post("/api/start", json={"request": "Data Analyst, Bangalore"}).json()
    done = client.post(
        "/api/resume",
        json={
            "thread_id": paused["thread_id"],
            "decision": {"action": "edit", "max_age_days": 30},
        },
    ).json()
    assert done["status"] == "complete"
    assert "date range: last 30 days" in done["markdown"]


def test_an_out_of_range_date_is_refused(monkeypatch):
    client = make_client(monkeypatch)
    paused = client.post("/api/start", json={"request": "Data Analyst, Bangalore"}).json()
    response = client.post(
        "/api/resume",
        json={
            "thread_id": paused["thread_id"],
            "decision": {"action": "edit", "max_age_days": 0},
        },
    )
    assert response.status_code == 422


def test_unknown_thread_is_reported_as_expired(monkeypatch):
    client = make_client(monkeypatch)
    response = client.post("/api/resume", json={"thread_id": "gone", "answers": ["x"]})
    assert response.status_code == 404
    assert response.json()["detail"] == "session_expired"


def test_daily_cap_blocks_further_runs(monkeypatch):
    client = make_client(monkeypatch, daily=1)
    client.post("/api/start", json={"request": "Data Analyst, Bangalore"})
    assert client.post("/api/start", json={"request": "again"}).status_code == 429


def test_long_request_is_refused(monkeypatch):
    client = make_client(monkeypatch)
    assert client.post("/api/start", json={"request": "a" * 301}).status_code == 422
