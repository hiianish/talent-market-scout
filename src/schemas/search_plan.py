from pydantic import BaseModel, Field


class SearchPlan(BaseModel):
    title_variants: list[str] = Field(
        description="3 to 6 distinct job titles employers use for this role, the user's own wording first"
    )
    location: str = Field(
        description="Location to search, in the common English spelling used in job listings"
    )
    rationale: str = Field(
        description="One sentence explaining the plan, or what changed from the previous plan"
    )
