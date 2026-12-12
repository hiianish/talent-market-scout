import uuid

import pytest
from langgraph.types import Command

from src.config import (
    MAX_BROADEN_RETRIES,
    MAX_REQUESTS_PER_RUN,
    RECURSION_LIMIT,
)
from src.graph.builder import build_graph as build_full_graph
from src.schemas.brief import MarketBrief
from src.schemas.search_plan import SearchPlan
from tests.fakes import FakeClient, FakeLLM, intake, jobs, quota_error, use_client


def build_graph(llm):
    return build_full_graph(llm, require_plan_approval=False)


def new_config():
    return {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": RECURSION_LIMIT}


def run(llm):
    graph = build_graph(llm)
    config = new_config()
    result = graph.invoke({"raw_request": "Data Analyst, Bangalore"}, config)
    return graph, config, result


def test_enough_postings_writes_a_brief_without_broadening(monkeypatch):
    client = use_client(monkeypatch, FakeClient([jobs(40)]))
    graph, config, result = run(FakeLLM([intake()]))
    assert result["status"] == "complete"
    assert result.get("broaden_retries", 0) == 0
    assert len(client.calls) == 1
    assert result["brief"].run_notes.postings_analysed == 40
    saved = graph.get_state(config).values
    assert isinstance(saved["brief"], MarketBrief)
    assert isinstance(saved["plan"], SearchPlan)


def test_too_few_postings_broadens_at_most_twice_and_says_so(monkeypatch):
    client = use_client(monkeypatch, FakeClient([jobs(5), jobs(5, 5), jobs(5, 10)]))
    _, _, result = run(FakeLLM([intake()]))
    assert result["status"] == "complete"
    assert result["broaden_retries"] == MAX_BROADEN_RETRIES
    assert len(client.calls) == MAX_BROADEN_RETRIES + 1
    assert result["brief"].location == "Bangalore (search widened to India)"
    assert any("Only 15 relevant postings" in note for note in result["brief"].run_notes.notes)


def test_no_postings_ends_without_a_brief(monkeypatch):
    use_client(monkeypatch, FakeClient())
    _, _, result = run(FakeLLM([intake()]))
    assert result["status"] == "no_postings"
    assert "brief" not in result


@pytest.mark.parametrize("batches", [[], [jobs(3)]])
def test_model_that_keeps_calling_tools_is_stopped(monkeypatch, batches):
    client = use_client(monkeypatch, FakeClient(batches))
    _, _, result = run(FakeLLM([intake()], always_call=True))
    assert len(client.calls) <= MAX_REQUESTS_PER_RUN
    assert result["status"] in ("complete", "no_postings")


def test_quota_error_stops_without_broadening(monkeypatch):
    client = use_client(monkeypatch, FakeClient(error=quota_error()))
    _, _, result = run(FakeLLM([intake()]))
    assert result["status"] == "no_postings"
    assert result.get("broaden_retries", 0) == 0
    assert len(client.calls) == 1
    assert "refused" in result["message"]


def test_clarify_pause_then_full_brief(monkeypatch):
    use_client(monkeypatch, FakeClient([jobs(40)]))
    unclear = intake(role=None, is_clear=False, questions=["Which kind of engineer?"])
    graph = build_graph(FakeLLM([unclear, intake()]))
    config = new_config()
    paused = graph.invoke({"raw_request": "Engineer, Bangalore"}, config)
    assert "__interrupt__" in paused
    result = graph.invoke(Command(resume=["Data"]), config)
    assert result["status"] == "complete"
    assert result["brief"].run_notes.clarifications[0].answer == "Data"
