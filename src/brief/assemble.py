from src.analysis.stats import build_insights
from src.config import MIN_RELEVANT_POSTINGS
from src.schemas.brief import MarketBrief, QuestionAnswer, Recommendations, RunNotes


def searched_location(state):
    requested = state["intake"].location or ""
    plan = state.get("plan")
    if plan and state.get("broaden_retries", 0) and plan.location.lower() != requested.lower():
        return plan.location
    return requested


def assemble_brief(state, draft):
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
    notes = list(state.get("run_notes", []))
    if searched != location:
        notes.append(
            f"The search was widened from {location} to {searched}, "
            "so the figures include postings from the wider area."
        )
        location = f"{location} (search widened to {searched})"
    if stats["relevant_postings"] < MIN_RELEVANT_POSTINGS:
        notes.append(
            f"Only {stats['relevant_postings']} relevant postings were found "
            f"(minimum wanted: {MIN_RELEVANT_POSTINGS}) after "
            f"{state.get('broaden_retries', 0)} broadening retries."
        )
    if salary and salary["stated"]:
        notes.append(
            f"Pay: {salary['stated']} postings stated pay, {salary['used']} were used. Excluded: "
            f"{salary['other_currency']} non-rupee, {salary['unreadable']} unreadable, "
            f"{salary['implausible']} implausible."
        )
    if salary and salary["converted"]:
        notes.append(
            f"Salaries converted to yearly pay: {salary['converted']} "
            "(12 months, 52 weeks, 260 days or 2080 hours)."
        )
    if salary and salary["assumed_period"]:
        notes.append(
            f"Salaries with no pay period, assumed from the amount: {salary['assumed_period']}."
        )
    notes.append("Skill counts come from short listing snippets, not full job descriptions.")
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
