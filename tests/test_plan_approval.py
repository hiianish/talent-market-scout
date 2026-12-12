import uuid

import pytest
from langgraph.types import Command

from src.config import MAX_PLAN_VARIANTS, RECURSION_LIMIT
from src.graph.builder import build_graph
from src.guards.plan_edit import PlanEditError, apply_plan_edit
from tests.fakes import FakeClient, FakeLLM, intake, jobs, search_plan, use_client

PLAN = search_plan()


@pytest.fixture(autouse=True)
def fake_jobs(monkeypatch):
    use_client(monkeypatch, FakeClient([jobs(40)]))


def new_config():
    return {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": RECURSION_LIMIT}


def paused_graph():
    graph = build_graph(FakeLLM([intake()]))
    config = new_config()
    paused = graph.invoke({"raw_request": "Data Analyst, Bangalore"}, config)
    return graph, config, paused


def test_plan_is_shown_before_any_search():
    _, _, paused = paused_graph()
    payload = paused["__interrupt__"][0].value
    assert payload["type"] == "approve_plan"
    assert payload["plan"]["title_variants"] == ["Data Analyst"]
    assert "brief" not in paused


def test_approving_the_plan_runs_the_search():
    graph, config, _ = paused_graph()
    result = graph.invoke(Command(resume={"action": "approve"}), config)
    assert result["status"] == "complete"
    assert any("approved by the user" in note for note in result["run_notes"])


def test_edited_plan_is_used_for_the_search():
    graph, config, _ = paused_graph()
    edit = {
        "action": "edit",
        "title_variants": ["Data Analyst", "Data Analytics Specialist"],
        "location": "Chennai",
    }
    result = graph.invoke(Command(resume=edit), config)
    assert result["status"] == "complete"
    assert result["plan"].location == "Chennai"
    assert result["variants_used"] == ["Data Analyst", "Data Analytics Specialist"]


def test_invalid_edit_pauses_again_with_the_reason():
    graph, config, _ = paused_graph()
    again = graph.invoke(Command(resume={"action": "edit", "title_variants": []}), config)
    payload = again["__interrupt__"][0].value
    assert payload["type"] == "approve_plan"
    assert "at least one job title" in payload["error"]
    result = graph.invoke(Command(resume={"action": "approve"}), config)
    assert result["status"] == "complete"


def test_repeated_invalid_edits_fall_back_to_the_original_plan():
    graph, config, _ = paused_graph()
    bad = {"action": "edit", "title_variants": []}
    state = graph.invoke(Command(resume=bad), config)
    assert "__interrupt__" in state
    result = graph.invoke(Command(resume=bad), config)
    assert "__interrupt__" not in result
    assert result["status"] == "complete"
    assert result["plan"].title_variants == ["Data Analyst"]
    assert any("original plan was used" in note for note in result["run_notes"])


def test_edit_keeps_untouched_fields():
    edited, note = apply_plan_edit(PLAN, {"action": "edit", "location": "Pune"})
    assert edited.location == "Pune"
    assert edited.title_variants == PLAN.title_variants
    assert "location: Pune" in note


def test_titles_can_be_sent_as_one_comma_separated_string():
    edited, _ = apply_plan_edit(
        PLAN, {"action": "edit", "title_variants": "Data Analyst, BI Analyst; Reporting Analyst"}
    )
    assert edited.title_variants == ["Data Analyst", "BI Analyst", "Reporting Analyst"]


def test_control_characters_are_removed():
    edited, _ = apply_plan_edit(PLAN, {"action": "edit", "location": "Pune\x00\n"})
    assert edited.location == "Pune"


@pytest.mark.parametrize(
    "decision",
    [
        "approve",
        None,
        {"action": "delete"},
        {"action": "edit", "title_variants": ["x"]},
        {
            "action": "edit",
            "title_variants": ["Valid Title"] + [f"Title {number}" for number in range(MAX_PLAN_VARIANTS)],
        },
        {"action": "edit", "location": "A"},
        {"action": "edit", "location": "x" * 100},
    ],
)
def test_bad_edits_are_rejected(decision):
    with pytest.raises(PlanEditError):
        apply_plan_edit(PLAN, decision)
