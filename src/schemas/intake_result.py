from typing import Literal, Optional

from pydantic import BaseModel, Field


class IntakeResult(BaseModel):
    is_hiring_request: bool = Field(
        description="False when the message is not a request to analyse hiring for a role"
    )
    role: Optional[str] = Field(description="Specific job title being hired for")
    location: Optional[str] = Field(description="City or state to search, as the user stated it")
    country: Optional[str] = Field(
        description="English name of the country of the location, null if it cannot be determined"
    )
    seniority: Optional[str] = Field(description="Seniority, only if the user stated it")
    work_mode: Optional[Literal["remote", "hybrid", "on-site"]] = Field(
        description="Work mode, only if the user stated it"
    )
    currency: Optional[str] = Field(
        description="Three-letter code of the currency the user wants pay shown in, only if stated"
    )
    details: Optional[str] = Field(description="Any other stated requirement worth keeping")
    is_clear: bool = Field(description="True when role and location are specific enough to search")
    questions: list[str] = Field(
        description="One to three targeted questions when is_clear is false, otherwise empty"
    )
    assumptions: list[str] = Field(
        description="Every choice made for a missing value, empty if none"
    )
    reasoning: str = Field(description="One sentence explaining the decision")
