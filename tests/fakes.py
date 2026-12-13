from langchain_core.messages import AIMessage

from src.schemas.brief import BriefDraft
from src.schemas.intake_result import IntakeResult
from src.schemas.search_plan import SearchPlan
from src.schemas.skills import PostingSkills, SkillBatch
from src.tools import jooble_tool
from src.tools.jooble_client import JoobleError


def intake(**overrides):
    values = {
        "is_hiring_request": True,
        "role": "Data Analyst",
        "location": "Bangalore",
        "country": "India",
        "seniority": None,
        "work_mode": None,
        "currency": None,
        "details": None,
        "is_clear": True,
        "questions": [],
        "assumptions": [],
        "reasoning": "test",
    }
    values.update(overrides)
    return IntakeResult(**values)


def search_plan(location="Bangalore", max_age_days=60):
    return SearchPlan(
        title_variants=["Data Analyst"],
        location=location,
        max_age_days=max_age_days,
        rationale="test",
    )


def jobs(count, start=0):
    return [
        {"id": number, "title": "Data Analyst", "company": f"Company {number}", "location": "Bangalore"}
        for number in range(start, start + count)
    ]


class FakeStructured:
    def __init__(self, results, calls):
        self.results = results
        self.calls = calls

    def invoke(self, messages):
        self.calls.append(messages)
        return self.results.pop(0)


class FakeToolModel:
    def __init__(self, always_call=False):
        self.always_call = always_call
        self.page = 0

    def invoke(self, messages):
        if messages[-1].type == "tool" and not self.always_call:
            return AIMessage(content="done")
        self.page += 1
        call = {
            "name": "search_jobs",
            "args": {"keywords": "Data Analyst", "location": "Bangalore", "page": (self.page - 1) % 5 + 1},
            "id": f"call_{self.page}",
        }
        return AIMessage(content="", tool_calls=[call])


class FakeLLM:
    def __init__(self, intakes, locations=("Bangalore", "Karnataka", "India"), always_call=False):
        self.calls = []
        draft = BriefDraft(
            summary="Test summary.",
            suggested_title="Data Analyst",
            hiring_outlook="Competitive",
            outlook_reason="Demand signals only.",
        )
        self.results = {
            IntakeResult: list(intakes),
            SearchPlan: [search_plan(location) for location in locations],
            BriefDraft: [draft],
            SkillBatch: [SkillBatch(postings=[PostingSkills(ref=0, skills=["Analyst", "Cobol"])])] * 20,
        }
        self.tool_model = FakeToolModel(always_call)

    def with_structured_output(self, schema, **kwargs):
        return FakeStructured(self.results[schema], self.calls)

    def bind_tools(self, tools):
        return self.tool_model


class FakeClient:
    def __init__(self, batches=None, error=None):
        self.batches = list(batches or [])
        self.error = error
        self.calls = []

    def search(self, keywords, location, page):
        self.calls.append((keywords, location, page))
        if self.error:
            raise self.error
        return {"jobs": self.batches.pop(0) if self.batches else [], "attempts": 1}


def use_client(monkeypatch, client):
    monkeypatch.setattr(jooble_tool, "get_client", lambda: client)
    return client


def quota_error():
    return JoobleError("HTTP 429", 1, fatal=True)
