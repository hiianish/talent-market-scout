import uuid

from langgraph.types import Command

from src.config import MAX_CLARIFY_ROUNDS
from src.graph.builder import build_graph
from src.schemas.intake_result import IntakeResult


class FakeStructuredModel:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        return self.results.pop(0)


class FakeLLM:
    def __init__(self, results):
        self.structured = FakeStructuredModel(results)

    def with_structured_output(self, schema, **kwargs):
        return self.structured


def intake(**overrides):
    values = {
        "is_hiring_request": True,
        "role": "Data Analyst",
        "location": "Bangalore",
        "country": "India",
        "seniority": None,
        "work_mode": None,
        "details": None,
        "is_clear": True,
        "questions": [],
        "assumptions": [],
        "reasoning": "test",
    }
    values.update(overrides)
    return IntakeResult(**values)


def unclear(questions):
    return intake(role=None, location=None, is_clear=False, questions=questions)


def new_config():
    return {"configurable": {"thread_id": str(uuid.uuid4())}}


def test_clear_request_skips_the_pause():
    graph = build_graph(FakeLLM([intake()]))
    result = graph.invoke({"raw_request": "Data Analyst, Bangalore"}, new_config())
    assert "__interrupt__" not in result
    assert result["status"] == "ready_for_search"
    assert result.get("clarify_rounds", 0) == 0


def test_ambiguous_request_pauses_and_resumes_on_the_same_thread():
    llm = FakeLLM([unclear(["Which kind of engineer?", "Which city?"]), intake(role="Civil Engineer")])
    graph = build_graph(llm)
    config = new_config()
    paused = graph.invoke({"raw_request": "Engineer, Karnataka"}, config)
    assert paused["__interrupt__"][0].value["questions"] == ["Which kind of engineer?", "Which city?"]
    result = graph.invoke(Command(resume=["Civil", "Mysore"]), config)
    assert "__interrupt__" not in result
    assert result["status"] == "ready_for_search"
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
    assert state["status"] == "ready_for_search"
    assert state["clarify_rounds"] == MAX_CLARIFY_ROUNDS
    assert "No more questions are allowed" in llm.structured.calls[-1][-1].content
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
    assert result["status"] == "ready_for_search"
