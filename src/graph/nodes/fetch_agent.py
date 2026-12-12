from langchain_core.messages import SystemMessage

from src.prompts.search_prompts import FETCH_SYSTEM_PROMPT
from src.tools.jooble_tool import search_jobs


def make_fetch_agent_node(llm):
    model = llm.bind_tools([search_jobs])

    def fetch_agent_node(state):
        reply = model.invoke([SystemMessage(content=FETCH_SYSTEM_PROMPT)] + state["messages"])
        return {"messages": [reply]}

    return fetch_agent_node
