import argparse
import csv
import json
import os
import uuid

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from src.config import MAX_PARALLEL_BATCHES, RECURSION_LIMIT, ROOT, get_settings
from src.graph.builder import build_graph
from src.guards.grounding_judge import build_grounding_judge
from src.llm import get_resilient_model
from src.tools import jooble_tool

FIXTURES = ROOT / "fixtures" / "raw"
RESULTS = ROOT / "eval_results"
get_settings()
JUDGE_MODEL = os.getenv("OPENAI_MODEL_JUDGE", "gpt-4o-mini")


def load_jobs(name):
    path = FIXTURES / f"{name}.json"
    if not path.exists():
        raise SystemExit(f"Missing {path}. Run scripts/probe_jooble.py first.")
    return json.loads(path.read_text(encoding="utf-8"))["body"]["jobs"]


class ReplayClient:
    def search(self, keywords, location, page):
        place = location.lower()
        name = None
        if "mysore" in place or "mysuru" in place:
            name = "niche_mysore" if page == 1 else None
        elif "karnataka" in place:
            name = "state_level_karnataka" if page == 1 else None
        elif "bangalore" in place or "bengaluru" in place:
            name = {1: "page1_size100_bangalore", 2: "page2_size100_bangalore"}.get(page)
        elif "india" in place:
            name = "country_level_india" if page == 1 else None
        return {"jobs": load_jobs(name) if name else [], "attempts": 1}


def replay_graph(require_plan_approval=False):
    jooble_tool.get_client = lambda: ReplayClient()
    return build_graph(
        get_resilient_model(),
        require_plan_approval=require_plan_approval,
        guard_judge=build_grounding_judge(),
    )


def run_case(graph, request):
    config = {
        "configurable": {"thread_id": str(uuid.uuid4())},
        "recursion_limit": RECURSION_LIMIT,
        "max_concurrency": MAX_PARALLEL_BATCHES,
    }
    return graph.invoke({"raw_request": request}, config)


def limited(cases):
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=len(cases))
    return cases[: parser.parse_args().limit]


def report(name, rows):
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"eval_{name}.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["case", "check", "passed", "score", "reason"])
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(f"{'PASS' if row['passed'] else 'FAIL'}  {row['case']}  {row['check']}  {row['score']}")
        if row["reason"]:
            print(f"      {row['reason']}")
    print(f"{sum(row['passed'] for row in rows)}/{len(rows)} passed. Saved {path}")


def row(case, check, passed, score="", reason=""):
    return {"case": case, "check": check, "passed": bool(passed), "score": score, "reason": reason}
