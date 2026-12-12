import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.analysis.skills import appears_in
from src.prompts.skills_prompt import SKILLS_SYSTEM_PROMPT
from src.schemas.skills import SkillBatch


def make_extract_skills_node(llm):
    structured = llm.with_structured_output(SkillBatch, method="json_schema", strict=True)

    def extract_skills_node(payload):
        batch = payload["batch"]
        listing = [
            {"ref": ref, "title": item["title"], "snippet": item["snippet"]}
            for ref, item in enumerate(batch)
        ]
        try:
            result = structured.invoke(
                [
                    SystemMessage(content=SKILLS_SYSTEM_PROMPT),
                    HumanMessage(content=json.dumps(listing, ensure_ascii=False)),
                ]
            )
        except Exception as error:
            return {
                "failed_batches": 1,
                "run_notes": [f"Skill extraction failed for a batch ({type(error).__name__})"],
            }
        mentions = []
        for entry in result.postings:
            if not 0 <= entry.ref < len(batch):
                continue
            posting = batch[entry.ref]
            text = f"{posting['title']} {posting['snippet']}"
            mentions += [
                {"posting_id": posting["id"], "skill": skill}
                for skill in entry.skills
                if appears_in(skill, text)
            ]
        return {"skill_mentions": mentions}

    return extract_skills_node
