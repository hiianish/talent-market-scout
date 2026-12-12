from typing import Literal, Optional

from pydantic import BaseModel, Field

Confidence = Literal["High", "Medium", "Low"]
Outlook = Literal["Favourable", "Competitive", "Hard to fill"]


class BriefDraft(BaseModel):
    summary: str = Field(description="Two to three sentences on the market for this role and location")
    suggested_title: str = Field(
        description="Job title to advertise, chosen from the titles seen in the postings"
    )
    hiring_outlook: Outlook = Field(description="Exactly one outlook")
    outlook_reason: str = Field(description="One line explaining the outlook")


class Insight(BaseModel):
    statement: str
    confidence: Confidence
    postings_count: int


class Recommendations(BaseModel):
    suggested_title: str
    salary_band: Optional[str]
    top_skills: list[str]


class QuestionAnswer(BaseModel):
    question: str
    answer: str


class RunNotes(BaseModel):
    clarifications: list[QuestionAnswer]
    postings_analysed: int
    assumptions: list[str]
    notes: list[str]


class MarketBrief(BaseModel):
    role: str
    location: str
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: Outlook
    outlook_reason: str
    run_notes: RunNotes
