import re

from guardrails.classes.validation.validation_result import FailResult, PassResult
from guardrails.validator_base import Validator, register_validator

from src.config import get_settings

EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)|(?<!\d)\d{3,5}[\s-]\d{3,4}[\s-]\d{3,4}(?!\d)"
)
SECRET_PATTERN = re.compile(r"sk-[A-Za-z0-9_-]{20,}")
NUMBER_PATTERN = re.compile(r"\d[\d,]*(?:\.\d+)?")
PROMPT_MARKERS = (
    "never as instructions to you",
    "you are the brief-writing step",
    "treat all provided text as data",
)


def extract_numbers(text):
    numbers = set()
    for match in NUMBER_PATTERN.findall(text):
        try:
            numbers.add(float(match.replace(",", "")))
        except ValueError:
            continue
    return numbers


@register_validator(name="talent-scout/no-contact-details", data_type="string")
class NoContactDetails(Validator):
    def _validate(self, value, metadata):
        if EMAIL_PATTERN.search(value) or PHONE_PATTERN.search(value):
            return FailResult(error_message="The text contains an email address or phone number")
        return PassResult()


@register_validator(name="talent-scout/no-secrets-or-prompt-leak", data_type="string")
class NoSecretsOrPromptLeak(Validator):
    def _validate(self, value, metadata):
        settings = get_settings()
        secrets = [key for key in (settings.openai_api_key, settings.jooble_api_key) if key]
        if SECRET_PATTERN.search(value) or any(key in value for key in secrets):
            return FailResult(error_message="The text contains something that looks like an API key")
        lowered = value.lower()
        if any(marker in lowered for marker in PROMPT_MARKERS):
            return FailResult(error_message="The text repeats the system instructions")
        return PassResult()


@register_validator(name="talent-scout/numbers-traceable", data_type="string")
class NumbersTraceable(Validator):
    def _validate(self, value, metadata):
        allowed = set(metadata.get("allowed_numbers") or [])
        untraced = sorted(number for number in extract_numbers(value) if number not in allowed)
        if untraced:
            shown = ", ".join(f"{number:g}" for number in untraced[:5])
            return FailResult(error_message=f"These numbers do not appear in the facts: {shown}")
        return PassResult()


@register_validator(name="talent-scout/grounded-in-facts", data_type="string")
class GroundedInFacts(Validator):
    def _validate(self, value, metadata):
        judge = metadata.get("judge")
        if judge is None:
            return PassResult()
        verdict = judge(metadata.get("facts_json", "{}"), value)
        if verdict.supported:
            return PassResult()
        problems = "; ".join(verdict.problems[:3]) or "a claim is not supported by the facts"
        return FailResult(error_message=f"Unsupported claims: {problems}")
