from langchain_core.tools import tool
from pydantic import BaseModel, Field

from src.analysis.postings import normalize_job
from src.config import JOOBLE_MAX_PAGE, JOOBLE_PAGE_SIZE
from src.tools.jooble_client import get_client


class SearchJobsArgs(BaseModel):
    keywords: str = Field(
        min_length=2,
        max_length=80,
        description="Job title or role to search for, for example 'Data Analyst'",
    )
    location: str = Field(
        min_length=2,
        max_length=60,
        description="City or state in India, for example 'Bengaluru'",
    )
    page: int = Field(
        default=1,
        ge=1,
        le=JOOBLE_MAX_PAGE,
        description=f"Result page; each page holds up to {JOOBLE_PAGE_SIZE} postings",
    )


@tool(args_schema=SearchJobsArgs)
def search_jobs(keywords: str, location: str, page: int = 1) -> dict:
    """Search live job postings in India by job title and location. Returns one page of up to 100 postings; request the next page to see more of the same search."""
    result = get_client().search(keywords.strip(), location.strip(), page)
    postings = [normalize_job(job) for job in result["jobs"]]
    return {
        "postings": postings,
        "requests": result["attempts"],
        "page": page,
        "page_size": JOOBLE_PAGE_SIZE,
    }
