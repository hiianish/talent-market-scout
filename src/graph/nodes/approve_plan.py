from langgraph.types import interrupt

from src.config import MAX_PLAN_EDIT_ATTEMPTS, TARGET_POSTINGS
from src.graph.nodes.search_message import build_search_message
from src.guards.plan_edit import PlanEditError, apply_plan_edit


def approved_plan_update(plan, note):
    return {
        "plan": plan,
        "variants_used": plan.title_variants,
        "messages": [build_search_message(plan)],
        "round_requests": 0,
        "plan_edit_error": None,
        "status": "searching",
        "run_notes": [note],
    }


def approve_plan_node(state):
    plan = state["plan"]
    attempts = state.get("plan_approval_attempts", 0)
    decision = interrupt(
        {
            "type": "approve_plan",
            "plan": plan.model_dump(),
            "target_postings": TARGET_POSTINGS,
            "error": state.get("plan_edit_error"),
        }
    )
    try:
        final_plan, note = apply_plan_edit(plan, decision)
    except PlanEditError as error:
        if attempts + 1 < MAX_PLAN_EDIT_ATTEMPTS:
            return {"plan_edit_error": str(error), "plan_approval_attempts": attempts + 1}
        return approved_plan_update(
            plan, f"The plan edit was rejected ({error}); the original plan was used"
        )
    return approved_plan_update(final_plan, note)


def auto_approve_plan_node(state):
    return approved_plan_update(state["plan"], "Search plan approved automatically")
