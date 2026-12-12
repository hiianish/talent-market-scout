from src.config import MAX_CLARIFY_ROUNDS, SUPPORTED_COUNTRY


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
