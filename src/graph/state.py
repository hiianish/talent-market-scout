from operator import add
from typing import Annotated, Literal, TypedDict

from src.schemas.intake_result import IntakeResult


class ClarificationExchange(TypedDict):
    round: int
    question: str
    answer: str


class ScoutState(TypedDict, total=False):
    raw_request: str
    intake: IntakeResult
    clarifications: Annotated[list[ClarificationExchange], add]
    clarify_rounds: int
    status: Literal["intake", "ready_for_search", "rejected", "unsupported"]
    message: str
    run_notes: Annotated[list[str], add]
