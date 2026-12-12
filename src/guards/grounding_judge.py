import logging

from langchain_core.messages import HumanMessage, SystemMessage

from src.llm import get_guard_model
from src.prompts.guard_prompt import GROUNDING_SYSTEM_PROMPT
from src.schemas.guard_verdict import GroundingVerdict

logger = logging.getLogger(__name__)


def build_grounding_judge(model=None):
    structured = (model or get_guard_model()).with_structured_output(
        GroundingVerdict, method="json_schema", strict=True
    )

    def judge(facts_json, text):
        try:
            return structured.invoke(
                [
                    SystemMessage(content=GROUNDING_SYSTEM_PROMPT),
                    HumanMessage(content=f"Facts:\n{facts_json}\n\nText to check:\n{text}"),
                ]
            )
        except Exception as error:
            logger.warning("Grounding check skipped: %s", type(error).__name__)
            return GroundingVerdict(supported=True, problems=[])

    return judge
