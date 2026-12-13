from operator import add
from typing import Annotated, Literal, Optional, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from src.analysis.postings import merge_postings, unique_in_order
from src.schemas.brief import MarketBrief
from src.schemas.intake_result import IntakeResult
from src.schemas.posting import MarketStats, Posting
from src.schemas.search_plan import SearchPlan


def merge_variants(existing, incoming):
    return unique_in_order(list(existing or []) + list(incoming or []))


class ClarificationExchange(TypedDict):
    round: int
    question: str
    answer: str


class ScoutState(TypedDict, total=False):
    raw_request: str
    intake: IntakeResult
    clarifications: Annotated[list[ClarificationExchange], add]
    clarify_rounds: int
    plan: SearchPlan
    plan_approval_attempts: int
    plan_edit_error: Optional[str]
    variants_used: Annotated[list[str], merge_variants]
    messages: Annotated[list[AnyMessage], add_messages]
    postings: Annotated[list[Posting], merge_postings]
    requests_used: int
    round_requests: int
    broaden_retries: int
    api_blocked: bool
    skipped_old: int
    skipped_ids: list[str]
    fetched_count: int
    relevant_count: int
    stats: MarketStats
    salary: dict
    skill_mentions: Annotated[list[dict], add]
    failed_batches: Annotated[int, add]
    skills: dict
    brief: MarketBrief
    status: Literal[
        "intake",
        "ready_for_search",
        "searching",
        "complete",
        "rejected",
        "unsupported",
        "no_postings",
    ]
    message: str
    run_notes: Annotated[list[str], add]
