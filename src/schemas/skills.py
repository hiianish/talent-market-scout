from pydantic import BaseModel, Field


class PostingSkills(BaseModel):
    ref: int = Field(description="The ref number of the posting")
    skills: list[str] = Field(description="Skills copied exactly as written in that posting")


class SkillBatch(BaseModel):
    postings: list[PostingSkills]
