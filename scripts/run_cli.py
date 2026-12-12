import json
import uuid

from langgraph.types import Command

from src.graph.builder import build_graph
from src.llm import get_chat_model


def ask_questions(questions):
    return [input(f"{question}\n> ").strip() for question in questions]


def main():
    graph = build_graph(get_chat_model())
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    request = input("Hiring request: ").strip()
    result = graph.invoke({"raw_request": request}, config)
    while "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        print(f"\nThe agent needs a few details (round {payload['round']}):")
        result = graph.invoke(Command(resume=ask_questions(payload["questions"])), config)
    print(f"\nstatus: {result['status']}")
    print(f"message: {result['message']}")
    if "intake" in result:
        print(json.dumps(result["intake"].model_dump(), indent=2, ensure_ascii=False))
    print("clarifications:", json.dumps(result.get("clarifications", []), indent=2, ensure_ascii=False))
    print("run notes:")
    for note in result.get("run_notes", []):
        print(f"  - {note}")


if __name__ == "__main__":
    main()
