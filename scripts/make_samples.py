import uuid
from datetime import date

from langgraph.types import Command

from src.brief.render import render_markdown
from src.config import MAX_PARALLEL_BATCHES, RECURSION_LIMIT, ROOT
from src.graph.builder import build_graph
from src.guards.grounding_judge import build_grounding_judge
from src.llm import get_resilient_model

SAMPLES_DIR = ROOT / "samples"
CASES = [
    ("clear_data_analyst_bangalore", "Data Analyst, Bangalore", False),
    ("ambiguous_engineer_jaipur", "Engineer, jaipur", True),
]
ROLE_WORDS = ("kind", "type", "discipline", "field", "role", "engineer")
PLACE_WORDS = ("city", "place", "location", "where", "region", "town")


def answer_for(question):
    lowered = question.lower()
    wants_role = any(word in lowered for word in ROLE_WORDS)
    wants_place = any(word in lowered for word in PLACE_WORDS)
    if wants_role and wants_place:
        return "ai engineer in jaipur"
    if wants_place:
        return "jaipur"
    return "ai engineer"


def run_case(graph, request):
    config = {
        "configurable": {"thread_id": str(uuid.uuid4())},
        "recursion_limit": RECURSION_LIMIT,
        "max_concurrency": MAX_PARALLEL_BATCHES,
    }
    result = graph.invoke({"raw_request": request}, config)
    exchanges, plan = [], None
    while "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        if payload["type"] == "approve_plan":
            plan = payload["plan"]
            resume = {"action": "approve"}
        else:
            resume = [answer_for(question) for question in payload["questions"]]
            exchanges += [
                {"round": payload["round"], "question": question, "answer": answer}
                for question, answer in zip(payload["questions"], resume)
            ]
        result = graph.invoke(Command(resume=resume), config)
    return result, exchanges, plan


def render_summary(request, exchanges, plan, result):
    lines = [
        f"# Sample run: {request}",
        "",
        f"- Request: {request}",
        f"- Date: {date.today().isoformat()}",
        f"- Jooble requests used: {result.get('requests_used', 0)}",
        "",
        "## Clarifying questions",
    ]
    if exchanges:
        lines += [
            f"- Round {item['round']}: {item['question']} Answer: {item['answer']}"
            for item in exchanges
        ]
        lines.append("")
        lines.append("The answers were supplied by scripts/make_samples.py.")
    else:
        lines.append("None. The request was clear, so the agent did not pause to ask anything.")
    lines += ["", "## Search plan shown for approval (approved as proposed)"]
    if plan:
        lines += [
            f"- Titles: {', '.join(plan['title_variants'])}",
            f"- Location: {plan['location']}",
            f"- Only jobs updated in the last {plan['max_age_days']} days",
            f"- Why: {plan['rationale']}",
        ]
    return "\n".join(lines) + "\n"


def write_sample(name, request, result, exchanges, plan):
    brief = result.get("brief")
    if brief is None:
        raise SystemExit(f"No brief was produced for '{request}': {result['message']}")
    folder = SAMPLES_DIR / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "brief.json").write_text(brief.model_dump_json(indent=2), encoding="utf-8")
    (folder / "brief.md").write_text(render_markdown(brief), encoding="utf-8")
    (folder / "run_summary.md").write_text(
        render_summary(request, exchanges, plan, result), encoding="utf-8"
    )
    return folder


def main():
    graph = build_graph(get_resilient_model(), guard_judge=build_grounding_judge())
    for name, request, expects_questions in CASES:
        print(f"Running: {request}")
        result, exchanges, plan = run_case(graph, request)
        folder = write_sample(name, request, result, exchanges, plan)
        print(f"  saved {folder}")
        if bool(exchanges) != expects_questions:
            expected = "asked questions" if expects_questions else "gone straight through"
            print(f"  note: this run was expected to have {expected}; run the script again.")


if __name__ == "__main__":
    main()
