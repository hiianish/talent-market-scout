from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph

from src.graph.nodes.analyse import analyse_node
from src.graph.nodes.approve_plan import approve_plan_node, auto_approve_plan_node
from src.graph.nodes.broaden import make_broaden_node
from src.graph.nodes.clarify import clarify_node
from src.graph.nodes.evaluate import evaluate_node
from src.graph.nodes.execute_tools import execute_tools_node
from src.graph.nodes.extract_skills import make_extract_skills_node
from src.graph.nodes.fetch_agent import make_fetch_agent_node
from src.graph.nodes.intake import make_intake_node
from src.graph.nodes.merge_skills import merge_skills_node
from src.graph.nodes.plan import make_plan_node
from src.graph.nodes.terminal import (
    no_postings_node,
    ready_for_search_node,
    reject_node,
    unsupported_node,
)
from src.graph.nodes.write_brief import make_write_brief_node
from src.graph.routing import (
    route_after_evaluate,
    route_after_fetch_agent,
    route_after_intake,
    route_after_plan_approval,
    route_after_tools,
    route_to_skill_batches,
)
from src.graph.state import ScoutState

CHECKPOINT_TYPES = [
    ("src.schemas.intake_result", "IntakeResult"),
    ("src.schemas.search_plan", "SearchPlan"),
    ("src.schemas.brief", "MarketBrief"),
    ("src.schemas.brief", "Insight"),
    ("src.schemas.brief", "Recommendations"),
    ("src.schemas.brief", "QuestionAnswer"),
    ("src.schemas.brief", "RunNotes"),
]


def build_checkpointer():
    return MemorySaver(serde=JsonPlusSerializer(allowed_msgpack_modules=CHECKPOINT_TYPES))


def build_graph(llm, checkpointer=None, require_plan_approval=True, guard_judge=None):
    graph = StateGraph(ScoutState)
    graph.add_node("intake", make_intake_node(llm))
    graph.add_node("clarify", clarify_node)
    graph.add_node("reject", reject_node)
    graph.add_node("unsupported", unsupported_node)
    graph.add_node("ready_for_search", ready_for_search_node)
    graph.add_node("plan", make_plan_node(llm))
    graph.add_node(
        "approve_plan", approve_plan_node if require_plan_approval else auto_approve_plan_node
    )
    graph.add_node("fetch_agent", make_fetch_agent_node(llm))
    graph.add_node("execute_tools", execute_tools_node)
    graph.add_node("evaluate", evaluate_node)
    graph.add_node("broaden", make_broaden_node(llm))
    graph.add_node("analyse", analyse_node)
    graph.add_node("extract_skills", make_extract_skills_node(llm))
    graph.add_node("merge_skills", merge_skills_node)
    graph.add_node("write_brief", make_write_brief_node(llm, guard_judge))
    graph.add_node("no_postings", no_postings_node)

    graph.add_edge(START, "intake")
    graph.add_conditional_edges(
        "intake",
        route_after_intake,
        {
            "clarify": "clarify",
            "reject": "reject",
            "unsupported": "unsupported",
            "proceed": "ready_for_search",
        },
    )
    graph.add_edge("clarify", "intake")
    graph.add_edge("ready_for_search", "plan")
    graph.add_edge("plan", "approve_plan")
    graph.add_conditional_edges(
        "approve_plan", route_after_plan_approval, ["approve_plan", "fetch_agent"]
    )
    graph.add_conditional_edges("fetch_agent", route_after_fetch_agent, ["execute_tools", "evaluate"])
    graph.add_conditional_edges("execute_tools", route_after_tools, ["fetch_agent", "evaluate"])
    graph.add_conditional_edges("evaluate", route_after_evaluate, ["broaden", "analyse", "no_postings"])
    graph.add_edge("broaden", "fetch_agent")
    graph.add_conditional_edges("analyse", route_to_skill_batches, ["extract_skills"])
    graph.add_edge("extract_skills", "merge_skills")
    graph.add_edge("merge_skills", "write_brief")
    graph.add_edge("write_brief", END)
    graph.add_edge("no_postings", END)
    graph.add_edge("reject", END)
    graph.add_edge("unsupported", END)
    return graph.compile(checkpointer=checkpointer or build_checkpointer())
