from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from src.graph.nodes.clarify import clarify_node
from src.graph.nodes.intake import make_intake_node
from src.graph.nodes.terminal import ready_for_search_node, reject_node, unsupported_node
from src.graph.routing import route_after_intake
from src.graph.state import ScoutState


def build_graph(llm, checkpointer=None):
    graph = StateGraph(ScoutState)
    graph.add_node("intake", make_intake_node(llm))
    graph.add_node("clarify", clarify_node)
    graph.add_node("reject", reject_node)
    graph.add_node("unsupported", unsupported_node)
    graph.add_node("ready_for_search", ready_for_search_node)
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
    graph.add_edge("reject", END)
    graph.add_edge("unsupported", END)
    graph.add_edge("ready_for_search", END)
    return graph.compile(checkpointer=checkpointer or MemorySaver())
