import json
import uuid
from datetime import datetime

from langgraph.types import Command

from src.brief.render import render_markdown
from src.config import MAX_PARALLEL_BATCHES, RECURSION_LIMIT, ROOT
from src.graph.builder import build_graph
from src.guards.grounding_judge import build_grounding_judge
from src.llm import get_resilient_model
from src.tracing import Tracer

RESULTS_DIR = ROOT / "results"


def ask_questions(questions):
    return [input(f"{question}\n> ").strip() for question in questions]


def ask_plan_decision(payload):
    plan = payload["plan"]
    print("\nProposed search plan:")
    print(f"  Titles: {', '.join(plan['title_variants'])}")
    print(f"  Location: {plan['location']}")
    print(f"  Only jobs updated in the last {plan['max_age_days']} days")
    print(f"  Why: {plan['rationale']}")
    if payload.get("error"):
        print(f"  Problem with your last edit: {payload['error']}")
    if input("Press Enter to approve, or type e to edit: ").strip().lower() != "e":
        return {"action": "approve"}
    decision = {"action": "edit"}
    titles = input("Job titles, comma separated (Enter keeps them): ").strip()
    location = input("Location (Enter keeps it): ").strip()
    days = input("Only jobs updated in the last how many days? (Enter keeps it): ").strip()
    if titles:
        decision["title_variants"] = [item.strip() for item in titles.split(",") if item.strip()]
    if location:
        decision["location"] = location
    if days:
        decision["max_age_days"] = days
    return decision


def save_brief(brief):
    RESULTS_DIR.mkdir(exist_ok=True)
    stem = datetime.now().strftime("brief_%Y%m%d_%H%M%S")
    markdown = render_markdown(brief)
    (RESULTS_DIR / f"{stem}.json").write_text(brief.model_dump_json(indent=2), encoding="utf-8")
    (RESULTS_DIR / f"{stem}.md").write_text(markdown, encoding="utf-8")
    return markdown, stem


def main():
    graph = build_graph(get_resilient_model(), guard_judge=build_grounding_judge())
    config = {
        "configurable": {"thread_id": str(uuid.uuid4())},
        "recursion_limit": RECURSION_LIMIT,
        "max_concurrency": MAX_PARALLEL_BATCHES,
    }
    request = input("Hiring request: ").strip()
    tracer = Tracer()
    result = tracer.invoke(graph, {"raw_request": request}, config)
    while "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        if payload["type"] == "approve_plan":
            resume = ask_plan_decision(payload)
        else:
            print(f"\nThe agent needs a few details (round {payload['round']}):")
            resume = ask_questions(payload["questions"])
        result = tracer.invoke(graph, Command(resume=resume), config)
    print(f"\nstatus: {result['status']}")
    print(f"message: {result['message']}")
    if "brief" in result:
        markdown, stem = save_brief(result["brief"])
        print(f"\n{markdown}")
        print(f"Saved results/{stem}.json and results/{stem}.md")
    else:
        print("run notes:")
        for note in result.get("run_notes", []):
            print(f"  - {note}")
    if "requests_used" in result:
        print(f"Jooble requests used: {result['requests_used']}")


if __name__ == "__main__":
    main()
