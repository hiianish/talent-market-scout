from typing import Optional, TypedDict


class Posting(TypedDict):
    id: str
    title: str
    company: str
    location: str
    snippet: str
    salary_text: str
    updated: str
    job_type: str
    source: str
    link: str


class NameCount(TypedDict):
    name: str
    postings: int


class MarketStats(TypedDict):
    unique_postings_fetched: int
    relevant_postings: int
    distinct_employers: int
    top_employers: list[NameCount]
    top_titles: list[NameCount]
    updated_within_7_days: int
    updated_within_30_days: int
    median_age_days: Optional[int]
    with_salary_text: int
