import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.analysis.postings import clamp_age_days, unique_in_order
from src.config import DEFAULT_MAX_AGE_DAYS, MAX_PLAN_VARIANTS
from src.prompts.search_prompts import PLAN_SYSTEM_PROMPT
from src.schemas.search_plan import SearchPlan


def make_plan_node(llm):
    structured = llm.with_structured_output(SearchPlan, method="json_schema", strict=True)

    def plan_node(state):
        intake = state["intake"]
        request = {
            "role": intake.role,
            "location": intake.location,
            "seniority": intake.seniority,
            "work_mode": intake.work_mode,
            "details": intake.details,
        }
        plan = structured.invoke(
            [
                SystemMessage(content=PLAN_SYSTEM_PROMPT.format(default_days=DEFAULT_MAX_AGE_DAYS)),
                HumanMessage(content=json.dumps(request, ensure_ascii=False)),
            ]
        )
        variants = unique_in_order(plan.title_variants)[:MAX_PLAN_VARIANTS]
        plan = plan.model_copy(
            update={"title_variants": variants, "max_age_days": clamp_age_days(plan.max_age_days)}
        )
        return {
            "plan": plan,
            "run_notes": [f"Search plan: {', '.join(variants)} in {plan.location}"],
        }

    return plan_node
