from src.analysis.skills import count_skills


def merge_skills_node(state):
    return {"skills": count_skills(state.get("skill_mentions", []))}
