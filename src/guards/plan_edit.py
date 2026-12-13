import re

from src.analysis.postings import unique_in_order
from src.config import MAX_AGE_LIMIT_DAYS, MAX_LOCATION_CHARS, MAX_PLAN_VARIANTS, MAX_VARIANT_CHARS
from src.schemas.search_plan import SearchPlan

CONTROL_PATTERN = re.compile(r"[\x00-\x1f\x7f]")
LIST_SPLIT_PATTERN = re.compile(r"[,;\n]")


class PlanEditError(ValueError):
    pass


def clean_text(value):
    return " ".join(CONTROL_PATTERN.sub(" ", str(value)).split())


def parse_variants(value):
    if isinstance(value, str):
        value = LIST_SPLIT_PATTERN.split(value)
    if not isinstance(value, (list, tuple)):
        raise PlanEditError("title_variants must be a list of job titles")
    variants = unique_in_order([clean_text(item) for item in value])
    if not variants:
        raise PlanEditError("Add at least one job title")
    if len(variants) > MAX_PLAN_VARIANTS:
        raise PlanEditError(f"Use at most {MAX_PLAN_VARIANTS} job titles")
    for variant in variants:
        if not 2 <= len(variant) <= MAX_VARIANT_CHARS:
            raise PlanEditError(f"Each job title must be 2 to {MAX_VARIANT_CHARS} characters")
    return variants


def parse_location(value):
    location = clean_text(value)
    if not 2 <= len(location) <= MAX_LOCATION_CHARS:
        raise PlanEditError(f"The location must be 2 to {MAX_LOCATION_CHARS} characters")
    return location


def parse_age_days(value):
    try:
        days = int(str(value).strip())
    except ValueError:
        raise PlanEditError("The date range must be a whole number of days")
    if not 1 <= days <= MAX_AGE_LIMIT_DAYS:
        raise PlanEditError(f"The date range must be 1 to {MAX_AGE_LIMIT_DAYS} days")
    return days


def apply_plan_edit(plan, decision):
    if not isinstance(decision, dict):
        raise PlanEditError("The reply was not understood. Approve the plan or send an edit.")
    action = str(decision.get("action", "")).strip().lower()
    if action == "approve":
        return plan, "Search plan approved by the user"
    if action != "edit":
        raise PlanEditError("The action must be approve or edit")
    raw_variants = decision.get("title_variants")
    raw_location = decision.get("location")
    raw_days = decision.get("max_age_days")
    variants = parse_variants(raw_variants) if raw_variants is not None else list(plan.title_variants)
    location = parse_location(raw_location) if raw_location is not None else plan.location
    days = parse_age_days(raw_days) if raw_days is not None else plan.max_age_days
    edited = SearchPlan(
        title_variants=variants,
        location=location,
        max_age_days=days,
        rationale="Edited by the user.",
    )
    changes = []
    if variants != list(plan.title_variants):
        changes.append(f"titles: {', '.join(variants)}")
    if location != plan.location:
        changes.append(f"location: {location}")
    if days != plan.max_age_days:
        changes.append(f"date range: last {days} days")
    summary = "; ".join(changes) if changes else "no changes"
    return edited, f"Search plan edited by the user ({summary})"
