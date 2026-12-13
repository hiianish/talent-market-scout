from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCase, SingleTurnParams

from src.brief.render import render_markdown
from src.eval.common import JUDGE_MODEL, limited, replay_graph, report, row, run_case

CASES = ["Data Analyst, Bangalore", "Data Analyst, Karnataka", "Data Analyst, India"]
CRITERIA = (
    "Judge a job market brief. The summary, recommendations and hiring outlook must follow from "
    "the insights and their posting counts. Confidence tags must be cautious when few postings "
    "support an insight. Nothing may claim more than the listed figures show."
)


def main():
    cases = limited(CASES)
    graph = replay_graph()
    rows = []
    for request in cases:
        brief = run_case(graph, request).get("brief")
        if brief is None:
            rows.append(row(request, "brief quality", False, reason="no brief produced"))
            continue
        metric = GEval(
            name="Brief quality",
            criteria=CRITERIA,
            evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
            model=JUDGE_MODEL,
            async_mode=False,
            threshold=0.7,
        )
        metric.measure(LLMTestCase(input=request, actual_output=render_markdown(brief)))
        rows.append(
            row(request, "brief quality", metric.is_successful(), round(metric.score, 2), metric.reason)
        )
    report("brief_quality", rows)


if __name__ == "__main__":
    main()
