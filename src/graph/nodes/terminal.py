from src.config import SUPPORTED_COUNTRY


def reject_node(state):
    return {
        "status": "rejected",
        "message": "This agent builds job-market briefs from a hiring request. "
        "Describe a role and a location to get started.",
        "run_notes": ["Request rejected: not a hiring request"],
    }


def unsupported_node(state):
    country = state["intake"].country
    return {
        "status": "unsupported",
        "message": f"This agent currently covers {SUPPORTED_COUNTRY} only, "
        f"and the location appears to be in {country}.",
        "run_notes": [f"Request stopped: location is outside {SUPPORTED_COUNTRY} ({country})"],
    }


def ready_for_search_node(state):
    intake = state["intake"]
    notes = [f"Intake resolved: role={intake.role}, location={intake.location}"]
    notes += [f"Assumption: {assumption}" for assumption in intake.assumptions]
    return {
        "status": "ready_for_search",
        "message": "Request understood and ready for the search stage.",
        "run_notes": notes,
    }


def no_postings_node(state):
    if state.get("api_blocked", False):
        message = "The jobs API refused the request, so no brief could be written. See the run notes."
    else:
        message = (
            "No relevant postings were found, so no brief was written. "
            "Try a broader job title or a larger location, and check the run notes for API errors."
        )
    return {
        "status": "no_postings",
        "message": message,
        "run_notes": ["Stopped without a brief: no relevant postings"],
    }
