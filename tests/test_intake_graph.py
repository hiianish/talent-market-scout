import uuid

import pytest
from langgraph.types import Command

from src.config import MAX_CLARIFY_ROUNDS, RECURSION_LIMIT
from src.graph.builder import build_graph as build_full_graph
from tests.fakes import FakeClient, FakeLLM, intake, jobs, use_client


@pytest.fixture(autouse=True)
def fake_jobs(monkeypatch):
    use_client(monkeypatch, FakeClient([jobs(40)]))


def build_graph(llm):
    return build_full_graph(llm, require_plan_approval=False)


def unclear(questions):
    return intake(role=None, location=None, is_clear=False, questions=questions)


def new_config():
    return {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": RECURSION_LIMIT}


def test_clear_request_skips_the_pause():
    graph = build_graph(FakeLLM([intake()]))
    result = graph.invoke({"raw_request": "Data Analyst, Bangalore"}, new_config())
    assert "__interrupt__" not in result
    assert result["status"] == "complete"
    assert result.get("clarify_rounds", 0) == 0


def test_ambiguous_request_pauses_and_resumes_on_the_same_thread():
    llm = FakeLLM([unclear(["Which kind of engineer?", "Which city?"]), intake(role="Civil Engineer")])
    graph = build_graph(llm)
    config = new_config()
    paused = graph.invoke({"raw_request": "Engineer, Karnataka"}, config)
    assert paused["__interrupt__"][0].value["questions"] == ["Which kind of engineer?", "Which city?"]
    result = graph.invoke(Command(resume=["Civil", "Mysore"]), config)
    assert "__interrupt__" not in result
    assert result["clarify_rounds"] == 1
    assert [item["answer"] for item in result["clarifications"]] == ["Civil", "Mysore"]


def test_vague_answers_stop_after_the_round_limit_and_record_assumptions():
    results = [unclear(["Which kind of engineer?"]) for _ in range(MAX_CLARIFY_ROUNDS)]
    results.append(intake(role="Software Engineer", assumptions=["Assumed software engineering"]))
    llm = FakeLLM(results)
    graph = build_graph(llm)
    config = new_config()
    state = graph.invoke({"raw_request": "Engineer, Bangalore"}, config)
    for _ in range(MAX_CLARIFY_ROUNDS):
        assert "__interrupt__" in state
        state = graph.invoke(Command(resume=["not sure"]), config)
    assert "__interrupt__" not in state
    assert state["clarify_rounds"] == MAX_CLARIFY_ROUNDS
    assert "No more questions are allowed" in llm.calls[MAX_CLARIFY_ROUNDS][-1].content
    assert any("Assumption" in note for note in state["run_notes"])


def test_location_outside_india_stops_without_a_pause():
    graph = build_graph(FakeLLM([intake(location="Texas", country="United States")]))
    result = graph.invoke({"raw_request": "Engineer, Texas"}, new_config())
    assert "__interrupt__" not in result
    assert result["status"] == "unsupported"


def test_message_that_is_not_a_hiring_request_is_rejected():
    graph = build_graph(FakeLLM([intake(is_hiring_request=False, role=None, location=None, country=None)]))
    result = graph.invoke({"raw_request": "write me a poem"}, new_config())
    assert result["status"] == "rejected"


def test_unclear_result_without_questions_proceeds_instead_of_looping():
    graph = build_graph(FakeLLM([intake(is_clear=False, questions=[])]))
    result = graph.invoke({"raw_request": "Data Analyst, Bangalore"}, new_config())
    assert result["status"] == "complete"
