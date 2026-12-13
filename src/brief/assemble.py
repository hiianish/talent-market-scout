from src.analysis.stats import build_insights
from src.brief.notes import user_notes
from src.schemas.brief import MarketBrief, QuestionAnswer, Recommendations, RunNotes


def searched_location(state):
    requested = state["intake"].location or ""
    plan = state.get("plan")
    if plan and state.get("broaden_retries", 0) and plan.location.lower() != requested.lower():
        return plan.location
    return requested


def assemble_brief(state, draft, summary_replaced=False):
    intake = state["intake"]
    stats = state["stats"]
    salary = state.get("salary")
    skills = state.get("skills") or {"top": [], "postings_with_skills": 0}
    clarifications = [
        QuestionAnswer(question=item["question"], answer=item["answer"])
        for item in state.get("clarifications", [])
    ]
    location = intake.location or ""
    searched = searched_location(state)
    notes = user_notes(state, searched, summary_replaced)
    if searched != location:
        location = f"{location} (search widened to {searched})"
    return MarketBrief(
        role=intake.role or "",
        location=location,
        summary=draft.summary,
        insights=build_insights(stats, salary, skills),
        recommendations=Recommendations(
            suggested_title=draft.suggested_title,
            salary_band=salary["band"] if salary else None,
            top_skills=[item["name"] for item in skills["top"]],
        ),
        hiring_outlook=draft.hiring_outlook,
        outlook_reason=draft.outlook_reason,
        run_notes=RunNotes(
            clarifications=clarifications,
            postings_analysed=stats["relevant_postings"],
            assumptions=list(intake.assumptions),
            notes=notes,
        ),
    )
