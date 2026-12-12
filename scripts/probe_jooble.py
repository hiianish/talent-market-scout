import argparse
import json
import os
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "fixtures" / "raw"
DEFAULT_BASE_URL = "https://in.jooble.org/api"
TIMEOUT_SECONDS = 30
PAUSE_SECONDS = 1.0
STOP_STATUSES = (401, 403, 429)
HEADER_HINTS = ("rate", "retry", "limit", "date", "content-type")

PROBES = [
    {
        "name": "baseline_bangalore",
        "payload": {"keywords": "Data Analyst", "location": "Bangalore"},
    },
    {
        "name": "page1_size100_bangalore",
        "payload": {"keywords": "Data Analyst", "location": "Bangalore", "ResultOnPage": 100, "page": 1},
    },
    {
        "name": "page2_size100_bangalore",
        "payload": {"keywords": "Data Analyst", "location": "Bangalore", "ResultOnPage": 100, "page": 2},
    },
    {
        "name": "page1_size100_bengaluru",
        "payload": {"keywords": "Data Analyst", "location": "Bengaluru", "ResultOnPage": 100, "page": 1},
    },
    {
        "name": "state_level_karnataka",
        "payload": {"keywords": "Engineer", "location": "Karnataka", "ResultOnPage": 100, "page": 1},
    },
    {
        "name": "niche_mysore",
        "payload": {"keywords": "Quantum Computing Engineer", "location": "Mysore", "ResultOnPage": 100, "page": 1},
    },
    {
        "name": "country_level_india",
        "payload": {"keywords": "Software Engineer", "location": "India", "ResultOnPage": 100, "page": 1},
    },
]


def load_settings():
    load_dotenv(ROOT / ".env")
    key = os.getenv("JOOBLE_API_KEY_IN", "").strip()
    base_url = os.getenv("JOOBLE_BASE_URL_IN", DEFAULT_BASE_URL).strip()
    if not key:
        sys.exit("JOOBLE_API_KEY_IN is missing")
    return key, base_url


def redact(text, key):
    return text.replace(key, "***")


def select_headers(headers):
    return {
        name: value
        for name, value in headers.items()
        if any(hint in name.lower() for hint in HEADER_HINTS)
    }


def run_probe(session, base_url, key, probe):
    url = f"{base_url.rstrip('/')}/{key}"
    record = {
        "name": probe["name"],
        "payload": probe["payload"],
        "status": None,
        "elapsed_seconds": None,
        "headers": {},
        "body": None,
        "error": None,
    }
    started = time.perf_counter()
    try:
        response = session.post(url, json=probe["payload"], timeout=TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        record["elapsed_seconds"] = round(time.perf_counter() - started, 2)
        record["error"] = redact(f"{type(exc).__name__}: {exc}", key)
        return record
    record["elapsed_seconds"] = round(time.perf_counter() - started, 2)
    record["status"] = response.status_code
    record["headers"] = select_headers(response.headers)
    try:
        record["body"] = response.json()
    except ValueError:
        record["body"] = response.text[:5000]
    return record


def save_record(record):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"{record['name']}.json"
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")


def jobs_of(record):
    body = record.get("body")
    if not isinstance(body, dict):
        return []
    jobs = body.get("jobs")
    if not isinstance(jobs, list):
        return []
    return [job for job in jobs if isinstance(job, dict)]


def summarize(record):
    jobs = jobs_of(record)
    body = record.get("body")
    salaries = [str(job.get("salary") or "").strip() for job in jobs]
    salaries = [value for value in salaries if value]
    lengths = [len(str(job.get("snippet") or "")) for job in jobs]
    updated = sorted(str(job["updated"]) for job in jobs if job.get("updated"))
    return {
        "status": record["status"],
        "error": record["error"],
        "seconds": record["elapsed_seconds"],
        "totalCount": body.get("totalCount") if isinstance(body, dict) else None,
        "jobs_returned": len(jobs),
        "with_salary": len(salaries),
        "salary_samples": [value for value, _ in Counter(salaries).most_common(6)],
        "snippet_chars_min_mean_max": (
            [min(lengths), round(statistics.mean(lengths)), max(lengths)] if lengths else None
        ),
        "snippets_with_html": sum(1 for job in jobs if "<" in str(job.get("snippet") or "")),
        "updated_oldest_newest": [updated[0], updated[-1]] if updated else None,
        "top_sources": Counter(str(job.get("source") or "") for job in jobs).most_common(3),
        "types": Counter(str(job.get("type") or "") for job in jobs).most_common(4),
        "fields_seen": sorted({field for job in jobs for field in job}),
    }


def print_summary(name, summary):
    print(f"\n[{name}]")
    for field, value in summary.items():
        print(f"  {field}: {value}")


def id_set(record):
    return {str(job["id"]) for job in jobs_of(record) if job.get("id") is not None}


def print_overlap(records, first, second):
    if first in records and second in records:
        left, right = id_set(records[first]), id_set(records[second])
        print(f"  {first} vs {second}: {len(left & right)} shared ids ({len(left)} and {len(right)} total)")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    key, base_url = load_settings()
    probes = PROBES[: args.limit] if args.limit else PROBES
    records = {}
    sent = 0
    with requests.Session() as session:
        for index, probe in enumerate(probes):
            if index:
                time.sleep(PAUSE_SECONDS)
            record = run_probe(session, base_url, key, probe)
            sent += 1
            save_record(record)
            records[probe["name"]] = record
            print_summary(probe["name"], summarize(record))
            if record["status"] in STOP_STATUSES or record["error"]:
                print("\nStopping early after a failed request.")
                break
    print("\n[overlaps]")
    print_overlap(records, "page1_size100_bangalore", "page2_size100_bangalore")
    print_overlap(records, "page1_size100_bangalore", "page1_size100_bengaluru")
    print_overlap(records, "baseline_bangalore", "page1_size100_bangalore")
    print(f"\nRequests sent by this run: {sent}")
    print(f"Raw responses saved in {RAW_DIR}")


if __name__ == "__main__":
    main()
