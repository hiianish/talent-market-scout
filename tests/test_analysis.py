import uuid

from langchain_core.runnables import RunnableLambda

from src.analysis.salary import parse_salary, summarise_salaries
from src.analysis.skills import count_skills
from src.config import RECURSION_LIMIT, SKILL_BATCH_SIZE
from src.graph.builder import build_graph
from src.llm import ResilientModel
from tests.fakes import FakeClient, FakeLLM, intake, jobs, use_client


def test_salary_formats_become_yearly_rupees():
    assert parse_salary("Rs 15 - 20 lakhs p.a.")["annual"] == 1_750_000
    assert parse_salary("Rs 30000 - Rs 45000 per month")["annual"] == 450_000
    assert parse_salary("Rs 232 per day")["annual"] == 60_320
    assert parse_salary("Rs 8 - 10.5 lakhs p.a.")["annual"] == 925_000


def test_unusable_salaries_are_excluded():
    assert parse_salary("$ 5000 p.a.")["status"] == "other_currency"
    assert parse_salary("Rs 3200 per month")["status"] == "implausible"
    assert parse_salary("Competitive")["status"] == "unreadable"


def test_band_needs_enough_salaries():
    one = summarise_salaries([{"salary_text": "Rs 5 lakhs p.a."}])
    assert one["used"] == 1 and one["band"] is None


def test_skills_are_merged_and_counted_once_per_posting():
    result = count_skills(
        [
            {"posting_id": "1", "skill": "ML"},
            {"posting_id": "1", "skill": "Machine Learning"},
            {"posting_id": "2", "skill": "machine learning"},
        ]
    )
    assert result["top"] == [{"name": "Machine Learning", "postings": 2}]


def test_batches_run_in_parallel_and_drop_invented_skills(monkeypatch):
    count = SKILL_BATCH_SIZE * 2 + 5
    use_client(monkeypatch, FakeClient([jobs(count)]))
    config = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": RECURSION_LIMIT}
    graph = build_graph(FakeLLM([intake()]), require_plan_approval=False)
    result = graph.invoke({"raw_request": "x"}, config)
    assert result["status"] == "complete"
    assert result["brief"].recommendations.top_skills == ["Analyst"]
    assert result["skills"]["postings_with_skills"] == 3


class BrokenModel:
    def with_structured_output(self, schema, **kwargs):
        def fail(messages):
            raise ValueError("bad output")

        return RunnableLambda(fail)


class WorkingModel:
    def with_structured_output(self, schema, **kwargs):
        return RunnableLambda(lambda messages: "from fallback")


def test_fallback_model_answers_when_the_primary_fails():
    model = ResilientModel(BrokenModel(), WorkingModel())
    assert model.with_structured_output(None).invoke("hi") == "from fallback"
