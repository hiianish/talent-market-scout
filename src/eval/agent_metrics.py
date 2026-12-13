from deepeval.metrics import (
    ArgumentCorrectnessMetric,
    TaskCompletionMetric,
    ToolCorrectnessMetric,
)
from deepeval.test_case import LLMTestCase, ToolCall

from src.brief.render import render_markdown
from src.eval.common import JUDGE_MODEL, limited, replay_graph, report, row, run_case

CASES = ["Data Analyst, Bangalore", "Data Analyst, Karnataka", "Data Analyst, India"]


def to_test_case(request, result):
    brief = result.get("brief")
    calls = [
        ToolCall(name=call["name"], input_parameters=call["args"])
        for message in result.get("messages", [])
        for call in getattr(message, "tool_calls", None) or []
    ]
    return LLMTestCase(
        input=f"Build a job market brief for this hiring request: {request}",
        actual_output=render_markdown(brief) if brief else result.get("message", ""),
        tools_called=calls,
        expected_tools=[ToolCall(name="search_jobs")],
    )


def build_metrics():
    options = {"model": JUDGE_MODEL, "async_mode": False, "threshold": 0.7}
    return [
        TaskCompletionMetric(**options),
        ToolCorrectnessMetric(**options),
        ArgumentCorrectnessMetric(**options),
    ]


def main():
    cases = limited(CASES)
    graph = replay_graph()
    rows = []
    for request in cases:
        test_case = to_test_case(request, run_case(graph, request))
        for metric in build_metrics():
            metric.measure(test_case)
            rows.append(
                row(
                    request,
                    type(metric).__name__,
                    metric.is_successful(),
                    round(metric.score, 2),
                    metric.reason,
                )
            )
    report("agent", rows)


if __name__ == "__main__":
    main()
