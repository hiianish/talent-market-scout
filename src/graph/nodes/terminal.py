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
