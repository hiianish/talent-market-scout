from src.analysis.stats import compute_stats


def analyse_node(state):
    stats = compute_stats(state.get("postings", []), state.get("variants_used", []))
    return {"stats": stats}
