import time

import requests

from src.config import (
    JOOBLE_BACKOFF_SECONDS,
    JOOBLE_MAX_ATTEMPTS,
    JOOBLE_PAGE_SIZE,
    JOOBLE_TIMEOUT_SECONDS,
    get_settings,
)

RETRY_STATUSES = frozenset({500, 502, 503, 504})
FATAL_STATUSES = frozenset({401, 403, 429})


class JoobleError(Exception):
    def __init__(self, message, attempts, fatal=False):
        super().__init__(message)
        self.attempts = attempts
        self.fatal = fatal


class JoobleClient:
    def __init__(self, api_key, base_url, session=None):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()

    def redact(self, text):
        return text.replace(self.api_key, "***")

    def search(self, keywords, location, page):
        url = f"{self.base_url}/{self.api_key}"
        payload = {
            "keywords": keywords,
            "location": location,
            "page": page,
            "ResultOnPage": JOOBLE_PAGE_SIZE,
        }
        last_error = "unknown error"
        for attempt in range(1, JOOBLE_MAX_ATTEMPTS + 1):
            try:
                response = self.session.post(url, json=payload, timeout=JOOBLE_TIMEOUT_SECONDS)
            except requests.RequestException as exc:
                last_error = self.redact(f"{type(exc).__name__}: {exc}")
            else:
                if response.status_code == 200:
                    return self.parse_jobs(response, attempt)
                if response.status_code in FATAL_STATUSES:
                    raise JoobleError(
                        f"Jooble refused the request (HTTP {response.status_code}), "
                        "likely the daily limit or the API key",
                        attempt,
                        fatal=True,
                    )
                if response.status_code not in RETRY_STATUSES:
                    raise JoobleError(f"Jooble returned HTTP {response.status_code}", attempt)
                last_error = f"HTTP {response.status_code}"
            if attempt < JOOBLE_MAX_ATTEMPTS:
                time.sleep(JOOBLE_BACKOFF_SECONDS * attempt)
        raise JoobleError(
            f"Jooble request failed after {JOOBLE_MAX_ATTEMPTS} attempts: {last_error}",
            JOOBLE_MAX_ATTEMPTS,
        )

    def parse_jobs(self, response, attempt):
        try:
            body = response.json()
        except ValueError:
            raise JoobleError("Jooble returned a response that is not JSON", attempt)
        jobs = body.get("jobs") if isinstance(body, dict) else None
        if not isinstance(jobs, list):
            raise JoobleError("Jooble returned an unexpected response shape", attempt)
        return {"jobs": [job for job in jobs if isinstance(job, dict)], "attempts": attempt}


_client = None


def get_client():
    global _client
    if _client is None:
        settings = get_settings()
        if not settings.jooble_api_key:
            raise JoobleError("JOOBLE_API_KEY_IN is missing in .env", 0, fatal=True)
        _client = JoobleClient(settings.jooble_api_key, settings.jooble_base_url)
    return _client
