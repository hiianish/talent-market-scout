import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.brief.assemble import assemble_brief, searched_location
from src.config import GUARD_MAX_REGENERATIONS
from src.guards.output_guard import run_output_guard
from src.prompts.brief_prompt import BRIEF_SYSTEM_PROMPT
from src.schemas.brief import BriefDraft

FALLBACK_REASON = "This rating is based on demand in the job listings only."


def fallback_draft(draft, state):
    stats = state["stats"]
    top_titles = stats.get("top_titles") or []
    title = top_titles[0]["name"] if top_titles else (state["intake"].role or "")
    summary = (
        f"{stats['relevant_postings']} relevant postings were found from "
        f"{stats['distinct_employers']} distinct employers, "
        f"{stats['updated_within_30_days']} of them updated in the last 30 days."
    )
    return BriefDraft(
        summary=summary,
        suggested_title=title,
        hiring_outlook=draft.hiring_outlook,
        outlook_reason=FALLBACK_REASON,
    )


def make_write_brief_node(llm, guard_judge=None):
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
            "max_age_days": state["plan"].max_age_days,
            "assumptions": intake.assumptions,
            "stats": state["stats"],
            "salary": state.get("salary"),
            "top_skills": (state.get("skills") or {}).get("top", []),
        }
        messages = [
            SystemMessage(content=BRIEF_SYSTEM_PROMPT),
            HumanMessage(content=json.dumps(facts, ensure_ascii=False)),
        ]
        draft = structured.invoke(messages)
        result = run_output_guard(draft, facts, guard_judge)
        notes = []
        redrafts = 0
        while not result.passed and redrafts < GUARD_MAX_REGENERATIONS:
            redrafts += 1
            problems = "; ".join(result.reasons)
            notes.append(f"Output guard rejected the draft: {problems}")
            feedback = f"The previous draft failed these checks: {problems}. Write it again and fix them."
            draft = structured.invoke(messages + [HumanMessage(content=feedback)])
            result = run_output_guard(draft, facts, guard_judge)
        summary_replaced = not result.passed
        if result.passed:
            notes.append("Output guard passed" + (" after a redraft" if redrafts else ""))
        else:
            notes.append(
                f"Output guard rejected the redraft: {'; '.join(result.reasons)}. "
                "A rules-based summary was used instead"
            )
            draft = fallback_draft(draft, state)
        run_notes = [*state.get("run_notes", []), *notes]
        brief = assemble_brief({**state, "run_notes": run_notes}, draft, summary_replaced)
        return {
            "brief": brief,
            "status": "complete",
            "message": "Market brief ready.",
            "run_notes": notes,
        }

    return write_brief_node
