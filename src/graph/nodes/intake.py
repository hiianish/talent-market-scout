from datetime import date

from langchain_core.messages import HumanMessage, SystemMessage

from src.config import MAX_CLARIFY_ROUNDS, MAX_QUESTIONS_PER_ROUND, SUPPORTED_COUNTRY
from src.prompts.intake_prompt import INTAKE_SYSTEM_PROMPT
from src.schemas.intake_result import IntakeResult


def build_user_message(state):
    parts = [f"Hiring request: {state['raw_request']}"]
    for exchange in state.get("clarifications", []):
        parts.append(f"Question: {exchange['question']}\nAnswer: {exchange['answer']}")
    if state.get("clarify_rounds", 0) >= MAX_CLARIFY_ROUNDS:
        parts.append(
            "No more questions are allowed. Choose the best value for anything missing, "
            "list each choice in assumptions, and set is_clear to true."
        )
    return "\n\n".join(parts)


def make_intake_node(llm):
    structured = llm.with_structured_output(IntakeResult, method="json_schema", strict=True)

    def intake_node(state):
        messages = [
            SystemMessage(
                content=INTAKE_SYSTEM_PROMPT.format(
                    today=date.today().isoformat(), country=SUPPORTED_COUNTRY
                )
            ),
            HumanMessage(content=build_user_message(state)),
        ]
        result = structured.invoke(messages)
        result = result.model_copy(
            update={"questions": result.questions[:MAX_QUESTIONS_PER_ROUND]}
        )
        return {"intake": result, "status": "intake"}

    return intake_node
