import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.brief.assemble import assemble_brief, searched_location
from src.prompts.brief_prompt import BRIEF_SYSTEM_PROMPT
from src.schemas.brief import BriefDraft


def make_write_brief_node(llm):
    structured = llm.with_structured_output(BriefDraft, method="json_schema", strict=True)

    def write_brief_node(state):
        intake = state["intake"]
        facts = {
            "role": intake.role,
            "requested_location": intake.location,
            "searched_location": searched_location(state),
            "seniority": intake.seniority,
            "title_variants": state.get("variants_used", []),
            "broaden_retries": state.get("broaden_retries", 0),
            "assumptions": intake.assumptions,
            "stats": state["stats"],
            "salary": state.get("salary"),
            "top_skills": (state.get("skills") or {}).get("top", []),
        }
        draft = structured.invoke(
            [
                SystemMessage(content=BRIEF_SYSTEM_PROMPT),
                HumanMessage(content=json.dumps(facts, ensure_ascii=False)),
            ]
        )
        return {
            "brief": assemble_brief(state, draft),
            "status": "complete",
            "message": "Market brief ready.",
        }

    return write_brief_node
