import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _env_int(name, default):
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


SUPPORTED_COUNTRY = "India"

MAX_CLARIFY_ROUNDS = 2
MAX_QUESTIONS_PER_ROUND = 3

JOOBLE_PAGE_SIZE = 100
JOOBLE_MAX_PAGE = 5
JOOBLE_TIMEOUT_SECONDS = 30
JOOBLE_MAX_ATTEMPTS = 3
JOOBLE_BACKOFF_SECONDS = 2.0

TARGET_POSTINGS = 200
MIN_RELEVANT_POSTINGS = 30
MAX_BROADEN_RETRIES = 2
MAX_REQUESTS_PER_ROUND = 3
MAX_REQUESTS_PER_RUN = 8
MAX_PLAN_VARIANTS = 6
MAX_TOTAL_VARIANTS = 10
MAX_PLAN_EDIT_ATTEMPTS = 2
MAX_VARIANT_CHARS = 80
MAX_LOCATION_CHARS = 60
MAX_AGE_LIMIT_DAYS = 3650
DEFAULT_MAX_AGE_DAYS = max(
    1, min(_env_int("MAX_POSTING_AGE_DAYS", 60), MAX_AGE_LIMIT_DAYS)
)
DISPLAY_CURRENCY = "INR"
RECURSION_LIMIT = 80

CONFIDENCE_HIGH_MIN_POSTINGS = 50
CONFIDENCE_MEDIUM_MIN_POSTINGS = 20
SALARY_HIGH_MIN_POSTINGS = 20
SALARY_MEDIUM_MIN_POSTINGS = 8
SALARY_MIN_FOR_BAND = 3
SALARY_MIN_ANNUAL = 60_000
SALARY_MAX_ANNUAL = 20_000_000

SKILL_BATCH_SIZE = 40
MAX_PARALLEL_BATCHES = 4
TOP_SKILLS = 8
LLM_ATTEMPTS = 2
GUARD_MAX_REGENERATIONS = 1


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    primary_model: str
    fallback_model: str
    guard_model: str
    jooble_api_key: str
    jooble_base_url: str


def get_settings():
    load_dotenv(ROOT / ".env")
    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        primary_model=os.getenv("OPENAI_MODEL_PRIMARY", "gpt-5.4-mini").strip(),
        fallback_model=os.getenv("OPENAI_MODEL_FALLBACK", "gpt-5.4").strip(),
        guard_model=os.getenv("OPENAI_MODEL_GUARD", "gpt-4o-mini").strip(),
        jooble_api_key=os.getenv("JOOBLE_API_KEY_IN", "").strip(),
        jooble_base_url=os.getenv("JOOBLE_BASE_URL_IN", "https://in.jooble.org/api").strip(),
    )
