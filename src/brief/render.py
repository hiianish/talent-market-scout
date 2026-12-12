def render_markdown(brief):
    lines = [
        f"# Talent market brief: {brief.role}, {brief.location}",
        "",
        "## Summary",
        brief.summary,
        "",
        "## Insights",
    ]
    lines += [
        f"- [{item.confidence}] {item.statement} (postings: {item.postings_count})"
        for item in brief.insights
    ]
    lines += [
        "",
        "## Recommendations",
        f"- Suggested job title: {brief.recommendations.suggested_title}",
        f"- Salary band: {brief.recommendations.salary_band or 'not analysed yet'}",
        f"- Top skills: {', '.join(brief.recommendations.top_skills) or 'not analysed yet'}",
        "",
        "## Hiring outlook",
        f"**{brief.hiring_outlook}**: {brief.outlook_reason}",
        "",
        "## Run notes",
        f"- Relevant postings analysed: {brief.run_notes.postings_analysed}",
    ]
    lines += [f"- Asked: {item.question} Answer: {item.answer}" for item in brief.run_notes.clarifications]
    lines += [f"- Assumption: {item}" for item in brief.run_notes.assumptions]
    lines += [f"- {item}" for item in brief.run_notes.notes if not item.startswith("Assumption:")]
    lines += ["", "Source of job postings: Jooble."]
    return "\n".join(lines) + "\n"
