import json
import uuid
from datetime import datetime

from langgraph.types import Command

from src.brief.render import render_markdown
from src.config import RECURSION_LIMIT, ROOT
from src.graph.builder import build_graph
from src.llm import get_chat_model

RESULTS_DIR = ROOT / "results"


def ask_questions(questions):
    return [input(f"{question}\n> ").strip() for question in questions]


def save_brief(brief):
    RESULTS_DIR.mkdir(exist_ok=True)
    stem = datetime.now().strftime("brief_%Y%m%d_%H%M%S")
    markdown = render_markdown(brief)
    (RESULTS_DIR / f"{stem}.json").write_text(brief.model_dump_json(indent=2), encoding="utf-8")
    (RESULTS_DIR / f"{stem}.md").write_text(markdown, encoding="utf-8")
    return markdown, stem


def main():
    graph = build_graph(get_chat_model())
    config = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": RECURSION_LIMIT}
    request = input("Hiring request: ").strip()
    result = graph.invoke({"raw_request": request}, config)
    while "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        print(f"\nThe agent needs a few details (round {payload['round']}):")
        result = graph.invoke(Command(resume=ask_questions(payload["questions"])), config)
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
