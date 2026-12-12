from langgraph.types import Send

from src.analysis.stats import relevant_postings
from src.config import (
    MAX_BROADEN_RETRIES,
    MAX_CLARIFY_ROUNDS,
    MAX_REQUESTS_PER_ROUND,
    MAX_REQUESTS_PER_RUN,
    MIN_RELEVANT_POSTINGS,
    SKILL_BATCH_SIZE,
    SUPPORTED_COUNTRY,
)


def route_after_intake(state):
    intake = state["intake"]
    if not intake.is_hiring_request:
        return "reject"
    country = (intake.country or "").strip().lower()
    if country and country != SUPPORTED_COUNTRY.lower():
        return "unsupported"
    if intake.is_clear or not intake.questions:
        return "proceed"
    if state.get("clarify_rounds", 0) >= MAX_CLARIFY_ROUNDS:
        return "proceed"
    return "clarify"


def route_after_plan_approval(state):
    if state.get("plan_edit_error"):
        return "approve_plan"
    return "fetch_agent"


def route_after_fetch_agent(state):
    if getattr(state["messages"][-1], "tool_calls", None):
        return "execute_tools"
    return "evaluate"


def route_after_tools(state):
    if (
        state.get("api_blocked", False)
        or state.get("round_requests", 0) >= MAX_REQUESTS_PER_ROUND
        or state.get("requests_used", 0) >= MAX_REQUESTS_PER_RUN
    ):
        return "evaluate"
    return "fetch_agent"


def route_after_evaluate(state):
    relevant = state.get("relevant_count", 0)
    can_broaden = (
        state.get("broaden_retries", 0) < MAX_BROADEN_RETRIES
        and not state.get("api_blocked", False)
        and state.get("requests_used", 0) < MAX_REQUESTS_PER_RUN
    )
    if relevant < MIN_RELEVANT_POSTINGS and can_broaden:
        return "broaden"
    return "analyse" if relevant else "no_postings"


def route_to_skill_batches(state):
    relevant = relevant_postings(state.get("postings", []), state.get("variants_used", []))
    return [
        Send("extract_skills", {"batch": relevant[start : start + SKILL_BATCH_SIZE]})
        for start in range(0, len(relevant), SKILL_BATCH_SIZE)
    ]
