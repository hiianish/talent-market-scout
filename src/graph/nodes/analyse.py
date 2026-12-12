from src.analysis.salary import summarise_salaries
from src.analysis.stats import compute_stats, relevant_postings


def analyse_node(state):
    postings = state.get("postings", [])
    variants = state.get("variants_used", [])
    return {
        "stats": compute_stats(postings, variants),
        "salary": summarise_salaries(relevant_postings(postings, variants)),
    }
