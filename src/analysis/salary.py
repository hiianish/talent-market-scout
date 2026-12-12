import re
from statistics import median, quantiles

from src.config import SALARY_MAX_ANNUAL, SALARY_MIN_ANNUAL, SALARY_MIN_FOR_BAND

AMOUNT_PATTERN = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(lakhs?|lacs?|lpa|crores?|cr\b|k\b)?")
OTHER_CURRENCY_PATTERN = re.compile(r"\$|£|€|\b(usd|gbp|eur|aed|sgd)\b")
RUPEE_PATTERN = re.compile(r"₹|\brs\b|\binr\b|lakh|\blac|lpa|crore")
PERIODS = [
    (re.compile(r"\bp\.?\s?a\b|per\s+(annum|year)|yearly|annual|lpa"), 1),
    (re.compile(r"per\s+month|monthly|\bp\.?\s?m\b"), 12),
    (re.compile(r"per\s+week|weekly"), 52),
    (re.compile(r"per\s+day|daily"), 260),
    (re.compile(r"per\s+hour|hourly"), 2080),
]
UNIT_VALUES = {"lakh": 100_000, "lac": 100_000, "lpa": 100_000, "crore": 10_000_000, "cr": 10_000_000, "k": 1_000}


def unit_value(unit):
    return UNIT_VALUES.get(unit.rstrip("s"), 1) if unit else 1


def parse_salary(text):
    lowered = str(text or "").lower()
    if OTHER_CURRENCY_PATTERN.search(lowered):
        return {"status": "other_currency"}
    matches = AMOUNT_PATTERN.findall(lowered)[:2]
    if not matches or not RUPEE_PATTERN.search(lowered):
        return {"status": "unreadable"}
    shared_unit = matches[-1][1]
    amounts = []
    for number, unit in matches:
        value = float(number.replace(",", ""))
        if not unit and value < 1000:
            unit = shared_unit
        amounts.append(value * unit_value(unit))
    amount = sum(amounts) / len(amounts)
    factor = next((factor for pattern, factor in PERIODS if pattern.search(lowered)), None)
    assumed = factor is None
    if assumed:
        if amount >= 100_000:
            factor = 1
        elif amount >= 5_000:
            factor = 12
        else:
            return {"status": "unreadable"}
    annual = amount * factor
    if not SALARY_MIN_ANNUAL <= annual <= SALARY_MAX_ANNUAL:
        return {"status": "implausible"}
    return {"status": "used", "annual": annual, "assumed_period": assumed, "converted": factor != 1}


def lakhs(value):
    return f"{value / 100_000:.1f}".removesuffix(".0")


def summarise_salaries(postings):
    parsed = [parse_salary(item["salary_text"]) for item in postings if item["salary_text"]]
    used = [item for item in parsed if item["status"] == "used"]
    values = sorted(item["annual"] for item in used)
    summary = {
        "stated": len(parsed),
        "used": len(used),
        "other_currency": sum(1 for item in parsed if item["status"] == "other_currency"),
        "unreadable": sum(1 for item in parsed if item["status"] == "unreadable"),
        "implausible": sum(1 for item in parsed if item["status"] == "implausible"),
        "assumed_period": sum(1 for item in used if item["assumed_period"]),
        "converted": sum(1 for item in used if item["converted"]),
        "band": None,
    }
    if len(values) >= SALARY_MIN_FOR_BAND:
        if len(values) >= 4:
            low, _, high = quantiles(values, n=4, method="inclusive")
        else:
            low, high = values[0], values[-1]
        summary["band"] = (
            f"Rs {lakhs(low)} - {lakhs(high)} lakhs p.a. "
            f"(median {lakhs(median(values))}, from {len(values)} postings)"
        )
    return summary
