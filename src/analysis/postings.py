import hashlib
import html
import re
from datetime import date

from src.config import DEFAULT_MAX_AGE_DAYS, MAX_AGE_LIMIT_DAYS
from src.schemas.posting import Posting

TAG_PATTERN = re.compile(r"<[^>]+>")
SPACE_PATTERN = re.compile(r"\s+")
TOKEN_PATTERN = re.compile(r"[a-z0-9+#]+")
STOPWORDS = frozenset({"a", "an", "and", "at", "for", "in", "of", "or", "the", "to", "with"})


def clean_snippet(text):
    text = html.unescape(str(text or ""))
    text = TAG_PATTERN.sub(" ", text)
    return SPACE_PATTERN.sub(" ", text).strip()


def normalize_job(job):
    title = str(job.get("title") or "").strip()
    company = str(job.get("company") or "").strip()
    location = str(job.get("location") or "").strip()
    raw_id = job.get("id")
    if raw_id is None:
        fingerprint = f"{title}|{company}|{location}|{job.get('link', '')}"
        raw_id = hashlib.sha1(fingerprint.encode("utf-8")).hexdigest()[:16]
    return Posting(
        id=str(raw_id),
        title=title,
        company=company,
        location=location,
        snippet=clean_snippet(job.get("snippet")),
        salary_text=str(job.get("salary") or "").strip(),
        updated=str(job.get("updated") or "")[:10],
        job_type=str(job.get("type") or "").strip(),
        source=str(job.get("source") or "").strip(),
        link=str(job.get("link") or "").strip(),
    )


def normalize_text(text):
    return " ".join(TOKEN_PATTERN.findall(str(text).lower()))


def content_key(posting):
    return (
        normalize_text(posting["title"]),
        normalize_text(posting["company"]),
        normalize_text(posting["location"]),
    )


def merge_postings(existing, incoming):
    merged = list(existing or [])
    seen_ids = {posting["id"] for posting in merged}
    seen_keys = {content_key(posting) for posting in merged}
    for posting in incoming or []:
        key = content_key(posting)
        if posting["id"] in seen_ids or key in seen_keys:
            continue
        seen_ids.add(posting["id"])
        seen_keys.add(key)
        merged.append(posting)
    return merged


def title_tokens(text):
    return {token for token in TOKEN_PATTERN.findall(str(text).lower()) if token not in STOPWORDS}


def is_relevant(posting, variants):
    posting_tokens = title_tokens(posting["title"])
    for variant in variants:
        variant_tokens = title_tokens(variant)
        if variant_tokens and variant_tokens <= posting_tokens:
            return True
    return False


def unique_in_order(items):
    seen = set()
    result = []
    for item in items or []:
        cleaned = str(item).strip()
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


def clamp_age_days(value):
    try:
        days = int(value)
    except (TypeError, ValueError):
        return DEFAULT_MAX_AGE_DAYS
    return max(1, min(days, MAX_AGE_LIMIT_DAYS))


def is_recent(posting, max_age_days, today=None):
    try:
        updated = date.fromisoformat(posting["updated"])
    except (TypeError, ValueError):
        return True
    return ((today or date.today()) - updated).days <= max_age_days
