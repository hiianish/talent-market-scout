from src.analysis.postings import is_relevant


def evaluate_node(state):
    postings = state.get("postings", [])
    variants = state.get("variants_used", [])
    relevant = sum(1 for posting in postings if is_relevant(posting, variants))
    round_number = state.get("broaden_retries", 0) + 1
    note = (
        f"Search round {round_number}: {len(postings)} unique postings fetched, "
        f"{relevant} relevant, {state.get('requests_used', 0)} Jooble requests used so far"
    )
    return {"fetched_count": len(postings), "relevant_count": relevant, "run_notes": [note]}
