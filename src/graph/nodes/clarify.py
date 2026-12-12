from langgraph.types import interrupt

from src.config import MAX_QUESTIONS_PER_ROUND

NO_ANSWER = "no answer given"


def normalize_answers(answers, question_count):
    if isinstance(answers, str):
        answers = [answers]
    if isinstance(answers, dict):
        answers = list(answers.values())
    cleaned = [str(answer).strip() or NO_ANSWER for answer in (answers or [])]
    cleaned = cleaned[:question_count]
    return cleaned + [NO_ANSWER] * (question_count - len(cleaned))


def clarify_node(state):
    questions = state["intake"].questions[:MAX_QUESTIONS_PER_ROUND]
    round_number = state.get("clarify_rounds", 0) + 1
    answers = interrupt({"type": "clarify", "round": round_number, "questions": questions})
    normalized = normalize_answers(answers, len(questions))
    exchanges = [
        {"round": round_number, "question": question, "answer": answer}
        for question, answer in zip(questions, normalized)
    ]
    return {
        "clarifications": exchanges,
        "clarify_rounds": round_number,
        "run_notes": [f"Asked {len(questions)} clarifying question(s) in round {round_number}"],
    }
