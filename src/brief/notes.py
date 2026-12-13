from src.config import MIN_RELEVANT_POSTINGS

PLAN_NOTE_PREFIXES = ("Search plan edited by the user", "The plan edit was rejected")


def user_notes(state, searched=None, summary_replaced=False):
    intake = state.get("intake")
    stats = state.get("stats")
    salary = state.get("salary")
    run_notes = state.get("run_notes", [])
    notes = [note for note in run_notes if note.startswith(PLAN_NOTE_PREFIXES)]
    if state.get("broaden_retries", 0):
        notes.append("Too few matching jobs were found at first, so the search was widened.")
    if intake and searched and searched != intake.location:
        notes.append(f"The figures include jobs from {searched}, not only {intake.location}.")
    if any(note.startswith("Jooble call failed") for note in run_notes):
        notes.append("Some job searches failed, so the results may be incomplete.")
    if stats and stats["relevant_postings"] < MIN_RELEVANT_POSTINGS:
        notes.append(
            f"Only {stats['relevant_postings']} relevant postings were found, "
            "so treat the figures with caution."
        )
    if salary and salary["stated"]:
        line = f"Pay figures use {salary['used']} of {salary['stated']} listings that stated pay."
        if salary["converted"]:
            line += " Monthly, weekly, daily and hourly pay was converted to yearly."
        if salary["assumed_period"]:
            line += " Where no pay period was given, it was estimated from the amount."
        notes.append(line)
    if state.get("failed_batches", 0):
        notes.append("Some listings could not be checked for skills.")
    if stats:
        notes.append("Skill counts come from short listing previews, not full job descriptions.")
    if summary_replaced:
        notes.append(
            "The written summary did not pass our accuracy check, "
            "so it was replaced with one built directly from the figures."
        )
    return notes
