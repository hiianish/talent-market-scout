import uuid
from datetime import date, timedelta

import pytest
from langchain_core.messages import AIMessage

from src.analysis.postings import clamp_age_days, is_recent, normalize_job
from src.brief.notes import user_notes
from src.config import DEFAULT_MAX_AGE_DAYS, MAX_AGE_LIMIT_DAYS, RECURSION_LIMIT
from src.graph.builder import build_graph
from src.graph.nodes import execute_tools as execute_tools_module
from src.graph.nodes.execute_tools import execute_tools_node
from src.guards.plan_edit import PlanEditError, apply_plan_edit
from tests.fakes import FakeClient, FakeLLM, intake, jobs, search_plan, use_client


def plan(max_age_days=60):
    return search_plan(max_age_days=max_age_days)


def test_clamp_age_days_falls_back_and_bounds():
    assert clamp_age_days("45") == 45
    assert clamp_age_days(None) == DEFAULT_MAX_AGE_DAYS
    assert clamp_age_days("abc") == DEFAULT_MAX_AGE_DAYS
    assert clamp_age_days(0) == 1
    assert clamp_age_days(MAX_AGE_LIMIT_DAYS + 1) == MAX_AGE_LIMIT_DAYS


def test_is_recent_uses_the_last_update_date():
    today = date(2026, 12, 13)
    fresh = normalize_job({"updated": (today - timedelta(days=60)).isoformat() + "T19:56:30"})
    stale = normalize_job({"updated": (today - timedelta(days=61)).isoformat() + "T19:56:30"})
    assert is_recent(fresh, 60, today=today)
    assert not is_recent(stale, 60, today=today)


def test_postings_without_a_date_are_kept():
    assert is_recent(normalize_job({"title": "Data Analyst"}), 1)


def test_plan_edit_accepts_a_new_date_range():
    edited, note = apply_plan_edit(plan(), {"action": "edit", "max_age_days": "30"})
    assert edited.max_age_days == 30
    assert "date range: last 30 days" in note


def test_plan_edit_keeps_the_date_range_when_untouched():
    edited, _ = apply_plan_edit(plan(max_age_days=45), {"action": "edit", "location": "Pune"})
    assert edited.max_age_days == 45


@pytest.mark.parametrize("value", ["0", str(MAX_AGE_LIMIT_DAYS + 1), "abc", "30.5"])
def test_plan_edit_rejects_a_bad_date_range(value):
    with pytest.raises(PlanEditError):
        apply_plan_edit(plan(), {"action": "edit", "max_age_days": value})


def test_notes_explain_currency_and_date_range():
    notes = user_notes(
        {
            "intake": intake(currency="USD"),
            "plan": plan(max_age_days=45),
            "skipped_old": 7,
            "run_notes": [],
        }
    )
    assert any("USD" in note and "INR" in note for note in notes)
    assert any("45" in note and "7" in note for note in notes)


def test_notes_stay_quiet_when_pay_is_already_in_rupees():
    notes = user_notes({"intake": intake(currency="INR"), "plan": plan(), "run_notes": []})
    assert not any("INR" in note for note in notes)


class FakeTool:
    name = "search_jobs"

    def __init__(self, postings):
        self.postings = postings

    def invoke(self, args):
        return {"postings": self.postings, "requests": 1, "page": 1, "page_size": 100}


def test_execute_tools_drops_old_postings_and_counts_them_once(monkeypatch):
    today = date.today()
    old = [
        {
            "id": f"old-{number}",
            "title": "Data Analyst",
            "company": f"Old {number}",
            "location": "Bangalore",
            "updated": (today - timedelta(days=90)).isoformat(),
        }
        for number in (1, 2)
    ]
    fresh = {
        "id": "new-1",
        "title": "Data Analyst",
        "company": "New",
        "location": "Bangalore",
        "updated": (today - timedelta(days=3)).isoformat(),
    }
    monkeypatch.setattr(execute_tools_module, "search_jobs", FakeTool(old + [fresh]))

    message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "search_jobs",
                "args": {"keywords": "Data Analyst", "location": "Bangalore", "page": 1},
                "id": "call_1",
            }
        ],
    )
    state = {
        "messages": [message],
        "plan": plan(max_age_days=60),
        "variants_used": ["Data Analyst"],
        "requests_used": 0,
        "round_requests": 0,
    }

    first = execute_tools_node(state)
    assert [posting["id"] for posting in first["postings"]] == ["new-1"]
    assert first["skipped_old"] == 2
    assert first["skipped_ids"] == ["old-1", "old-2"]

    # The same old postings may come back on a later page; they are counted once.
    second = execute_tools_node(
        {
            **state,
            "postings": first["postings"],
            "skipped_ids": first["skipped_ids"],
            "requests_used": first["requests_used"],
        }
    )
    assert second["skipped_old"] == 2


def test_graph_reports_old_postings_and_currency(monkeypatch):
    today = date.today()
    batch = jobs(40)
    for job in batch[:10]:
        job["updated"] = (today - timedelta(days=90)).isoformat()
    for job in batch[10:]:
        job["updated"] = (today - timedelta(days=2)).isoformat()
    use_client(monkeypatch, FakeClient([batch]))
    config = {
        "configurable": {"thread_id": str(uuid.uuid4())},
        "recursion_limit": RECURSION_LIMIT,
    }
    graph = build_graph(FakeLLM([intake(currency="USD")]), require_plan_approval=False)
    result = graph.invoke({"raw_request": "Data Analyst, Bangalore"}, config)

    assert result["status"] == "complete"
    assert result["skipped_old"] == 10
    assert result["brief"].run_notes.postings_analysed == 30
    notes = result["brief"].run_notes.notes
    assert any("10" in note and "60" in note for note in notes)
    assert any("USD" in note and "INR" in note for note in notes)
