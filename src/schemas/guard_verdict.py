from pydantic import BaseModel, Field


class GroundingVerdict(BaseModel):
    supported: bool = Field(
        description="False only when the text makes a claim that the facts do not support"
    )
    problems: list[str] = Field(
        description="Up to 3 short problems when supported is false, otherwise empty"
    )
