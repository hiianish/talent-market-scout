from langchain_core.messages import HumanMessage

from src.config import (
    JOOBLE_PAGE_SIZE,
    MAX_REQUESTS_PER_ROUND,
    MIN_RELEVANT_POSTINGS,
    TARGET_POSTINGS,
)


def build_search_message(plan, retry_number=0):
    if retry_number:
        header = (
            f"Revised search plan (retry {retry_number}). "
            "Earlier calls are already done; do not repeat them."
        )
    else:
        header = "Search plan."
    lines = [
        header,
        f"Title variants: {'; '.join(plan.title_variants)}",
        f"Location: {plan.location}",
        f"Date range: postings last updated within {plan.max_age_days} days are kept; "
        "older ones are dropped automatically.",
        f"Target: at least {TARGET_POSTINGS} unique relevant postings "
        f"(the minimum useful is {MIN_RELEVANT_POSTINGS}).",
        f"Page size: {JOOBLE_PAGE_SIZE}.",
        f"Call limit for this round: {MAX_REQUESTS_PER_ROUND} tool calls.",
    ]
    return HumanMessage(content="\n".join(lines))
