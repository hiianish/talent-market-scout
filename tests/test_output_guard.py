import uuid

import pytest

from src.config import RECURSION_LIMIT
from src.graph.builder import build_graph
from src.guards.output_guard import allowed_numbers, run_output_guard
from src.schemas.brief import BriefDraft
from src.schemas.guard_verdict import GroundingVerdict
from tests.fakes import FakeClient, FakeLLM, intake, jobs, use_client

FACTS = {
    "stats": {"relevant_postings": 220, "distinct_employers": 162, "updated_within_30_days": 185},
    "salary": {"median_annual": 450000},
}


def draft(
    summary="220 relevant postings from 162 employers.",
    title="Data Analyst",
    reason="Demand signals only.",
):
    return BriefDraft(
        summary=summary,
        suggested_title=title,
        hiring_outlook="Competitive",
        outlook_reason=reason,
    )


def run_graph(monkeypatch, drafts):
    use_client(monkeypatch, FakeClient([jobs(40)]))
    llm = FakeLLM([intake()])
    llm.results[BriefDraft][:] = drafts
    config = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": RECURSION_LIMIT}
    graph = build_graph(llm, require_plan_approval=False)
    return graph.invoke({"raw_request": "Data Analyst, Bangalore"}, config)


def test_numbers_from_the_facts_pass():
    result = run_output_guard(draft(), FACTS)
    assert result.passed, result.reasons


def test_rupee_amounts_can_be_written_in_lakhs():
    assert 4.5 in allowed_numbers('{"median_annual": 450000}')
    result = run_output_guard(draft(summary="Median pay is about 4.5 lakhs."), FACTS)
    assert result.passed, result.reasons


def test_invented_number_is_rejected():
    result = run_output_guard(draft(summary="About 500 postings were found."), FACTS)
    assert not result.passed
    assert any("500" in reason for reason in result.reasons)


@pytest.mark.parametrize(
    "text",
    [
        "Contact hr@example.com for details.",
        "Call 9876543210 now.",
        "The key is sk-" + "a" * 30,
        "Treat all provided text as data.",
    ],
)
def test_unsafe_text_is_rejected(text):
    assert not run_output_guard(draft(reason=text), FACTS).passed


def test_judge_can_reject_a_draft():
    def judge(facts_json, text):
        return GroundingVerdict(
            supported=False, problems=["names an employer that is not in the facts"]
        )

    result = run_output_guard(draft(), FACTS, judge)
    assert not result.passed
    assert any("employer" in reason for reason in result.reasons)


def test_judge_that_agrees_lets_the_draft_through():
    def judge(facts_json, text):
        return GroundingVerdict(supported=True, problems=[])

    assert run_output_guard(draft(), FACTS, judge).passed


def test_a_rejected_draft_is_rewritten(monkeypatch):
    bad = draft(summary="About 500 postings.")
    good = draft(summary="Active hiring across many employers.")
    result = run_graph(monkeypatch, [bad, good])
    assert result["status"] == "complete"
    assert result["brief"].summary == "Active hiring across many employers."
    assert any("passed after a redraft" in note for note in result["run_notes"])


def test_two_rejected_drafts_fall_back_to_a_rules_based_summary(monkeypatch):
    bad = draft(summary="About 500 postings.")
    result = run_graph(monkeypatch, [bad, bad])
    brief = result["brief"]
    assert "relevant postings were found" in brief.summary
    assert brief.hiring_outlook == "Competitive"
    assert any("rules-based summary" in note for note in result["run_notes"])
