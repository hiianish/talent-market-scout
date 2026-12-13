from statistics import median

from src.analysis.postings import is_relevant, normalize_text
from src.analysis.salary import lakhs, parse_salary
from src.analysis.skills import ALIASES
from src.eval.common import limited, load_jobs, replay_graph, report, row, run_case

CASES = ["Data Analyst, Bangalore", "Data Analyst, Karnataka", "Data Analyst, India"]
FIXTURE_NAMES = [
    "page1_size100_bangalore",
    "page2_size100_bangalore",
    "state_level_karnataka",
    "country_level_india",
    "niche_mysore",
]


def mentioned(skill, posting):
    text = f" {normalize_text(posting['title'] + ' ' + posting['snippet'])} "
    forms = {skill} | {alias for alias, name in ALIASES.items() if name == skill}
    return any(f" {normalize_text(form)} " in text for form in forms)


def check_case(request, result, fixture_ids):
    brief = result.get("brief")
    if brief is None:
        return [row(request, "brief produced", False, reason=result.get("message", "paused"))]
    relevant = [p for p in result["postings"] if is_relevant(p, result["variants_used"])]
    employers = {p["company"] for p in relevant if p["company"]}
    stated = [p for p in relevant if p["salary_text"]]
    statements = [item.statement for item in brief.insights]
    parsed = [parse_salary(p["salary_text"]) for p in stated]
    values = [item["annual"] for item in parsed if item["status"] == "used"]
    band = brief.recommendations.salary_band
    checks = {
        "postings analysed": brief.run_notes.postings_analysed == len(relevant),
        "employer count": f"{len(employers)} distinct employers" in statements[0],
        "pay count": any(s.startswith(f"{len(stated)} of {len(relevant)} ") for s in statements),
        "salary median": band is None or f"median {lakhs(median(values))}," in band,
        "insight counts": all(i.postings_count <= len(relevant) for i in brief.insights),
        "skills in postings": all(
            any(mentioned(skill, p) for p in relevant) for skill in brief.recommendations.top_skills
        ),
        "postings from fixtures": all(p["id"] in fixture_ids for p in result["postings"]),
    }
    return [row(request, name, passed) for name, passed in checks.items()]


def main():
    cases = limited(CASES)
    fixture_ids = {str(job.get("id")) for name in FIXTURE_NAMES for job in load_jobs(name)}
    graph = replay_graph()
    rows = []
    for request in cases:
        rows += check_case(request, run_case(graph, request), fixture_ids)
    report("traceability", rows)


if __name__ == "__main__":
    main()
