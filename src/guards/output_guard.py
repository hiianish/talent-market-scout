import json
from dataclasses import dataclass

from guardrails import Guard, OnFailAction

from src.guards.guardrails_setup import disable_guardrails_telemetry
from src.guards.validators import (
    GroundedInFacts,
    NoContactDetails,
    NoSecretsOrPromptLeak,
    NumbersTraceable,
    extract_numbers,
)

ALWAYS_ALLOWED_NUMBERS = frozenset({1.0, 2.0, 3.0, 4.0, 5.0, 7.0, 30.0})
LAKH = 100_000


@dataclass(frozen=True)
class GuardResult:
    passed: bool
    reasons: list


def allowed_numbers(facts_json):
    allowed = set(ALWAYS_ALLOWED_NUMBERS)
    for number in extract_numbers(facts_json):
        allowed.add(number)
        if number >= 10_000:
            lakhs = number / LAKH
            allowed.update({round(lakhs, 1), round(lakhs, 2), float(round(lakhs))})
    return sorted(allowed)


def build_guard():
    guard = Guard().use(
        NoContactDetails(on_fail=OnFailAction.NOOP),
        NoSecretsOrPromptLeak(on_fail=OnFailAction.NOOP),
        NumbersTraceable(on_fail=OnFailAction.NOOP),
        GroundedInFacts(on_fail=OnFailAction.NOOP),
        on="output",
    )
    disable_guardrails_telemetry(guard)
    return guard


def run_output_guard(draft, facts, judge=None):
    facts_json = json.dumps(facts, ensure_ascii=False, default=str)
    text = "\n".join([draft.summary, draft.suggested_title, draft.outlook_reason])
    metadata = {
        "allowed_numbers": allowed_numbers(facts_json),
        "facts_json": facts_json,
        "judge": judge,
    }
    try:
        outcome = build_guard().validate(text, metadata=metadata)
    except Exception as error:
        detail = f"{type(error).__name__}: {str(error)[:120]}"
        return GuardResult(False, [f"The output guard could not run ({detail})"])
    reasons = [
        summary.failure_reason or "a check failed"
        for summary in (outcome.validation_summaries or [])
        if summary.validator_status == "fail"
    ]
    return GuardResult(bool(outcome.validation_passed), reasons)
