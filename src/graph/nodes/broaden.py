import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.analysis.postings import unique_in_order
from src.config import MAX_TOTAL_VARIANTS, MIN_RELEVANT_POSTINGS
from src.graph.nodes.search_message import build_search_message
from src.prompts.search_prompts import BROADEN_SYSTEM_PROMPT
from src.schemas.search_plan import SearchPlan


def make_broaden_node(llm):
    structured = llm.with_structured_output(SearchPlan, method="json_schema", strict=True)

    def broaden_node(state):
        retry_number = state.get("broaden_retries", 0) + 1
        previous = state["plan"]
        context = {
            "previous_plan": previous.model_dump(),
            "relevant_postings_found": state.get("relevant_count", 0),
            "minimum_needed": MIN_RELEVANT_POSTINGS,
            "retry_number": retry_number,
        }
        revised = structured.invoke(
            [
                SystemMessage(content=BROADEN_SYSTEM_PROMPT),
                HumanMessage(content=json.dumps(context, ensure_ascii=False)),
            ]
        )
        variants = unique_in_order(list(previous.title_variants) + list(revised.title_variants))
        revised = revised.model_copy(
            update={
                "title_variants": variants[:MAX_TOTAL_VARIANTS],
                "max_age_days": previous.max_age_days,
            }
        )
        return {
            "plan": revised,
            "variants_used": revised.title_variants,
            "broaden_retries": retry_number,
            "round_requests": 0,
            "messages": [build_search_message(revised, retry_number)],
            "run_notes": [f"Broadened the search (retry {retry_number}): {revised.rationale}"],
        }

    return broaden_node
