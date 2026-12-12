import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]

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
RECURSION_LIMIT = 80

CONFIDENCE_HIGH_MIN_POSTINGS = 50
CONFIDENCE_MEDIUM_MIN_POSTINGS = 20


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    primary_model: str
    jooble_api_key: str
    jooble_base_url: str


def get_settings():
    load_dotenv(ROOT / ".env")
    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        primary_model=os.getenv("OPENAI_MODEL_PRIMARY", "gpt-5.4-mini").strip(),
        jooble_api_key=os.getenv("JOOBLE_API_KEY_IN", "").strip(),
        jooble_base_url=os.getenv("JOOBLE_BASE_URL_IN", "https://in.jooble.org/api").strip(),
    )
