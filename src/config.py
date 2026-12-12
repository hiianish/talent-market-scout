import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]

MAX_CLARIFY_ROUNDS = 2
MAX_QUESTIONS_PER_ROUND = 3
SUPPORTED_COUNTRY = "India"


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    primary_model: str


def get_settings():
    load_dotenv(ROOT / ".env")
    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        primary_model=os.getenv("OPENAI_MODEL_PRIMARY", "gpt-5.4-mini").strip(),
    )
