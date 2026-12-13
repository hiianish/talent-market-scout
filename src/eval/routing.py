from src.config import MAX_BROADEN_RETRIES
from src.eval.common import limited, replay_graph, report, row, run_case

CASES = [
    ("Data Analyst, Bangalore", "approve_plan"),
    ("Engineer, Karnataka", "clarify"),
    ("Analyst", "clarify"),
    ("write me a poem", "rejected"),
    ("Engineer, Texas", "unsupported"),
    ("Data Analyst, London", "unsupported"),
    ("data analyst benglore", "approve_plan"),
    ("Quantum Computing Engineer, Mysore", "approve_plan"),
]


def outcome(result):
    if "__interrupt__" in result:
        return result["__interrupt__"][0].value["type"]
    return result["status"]


def main():
    cases = limited(CASES)
    graph = replay_graph(require_plan_approval=True)
    rows = []
    for request, expected in cases:
        got = outcome(run_case(graph, request))
        rows.append(row(request, "route", got == expected, reason=f"expected {expected}, got {got}"))
    request = "Quantum Computing Engineer, Mysore"
    result = run_case(replay_graph(), request)
    retries = result.get("broaden_retries", 0)
    rows.append(
        row(
            request,
            "broaden limit",
            "__interrupt__" not in result and 0 < retries <= MAX_BROADEN_RETRIES,
            reason=f"broadened {retries} times, ended as {outcome(result)}",
        )
    )
    report("routing", rows)


if __name__ == "__main__":
    main()
