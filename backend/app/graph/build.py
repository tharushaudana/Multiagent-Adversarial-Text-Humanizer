"""Assemble the adversarial humanizer StateGraph."""
from __future__ import annotations

from langgraph.graph import StateGraph, START, END

from app.graph import nodes
from app.graph.state import HumanizerState

_CRITICS = ("stat_node", "forensic_node", "meaning_node", "style_node")


def build_graph():
    g = StateGraph(HumanizerState)

    g.add_node("ingest", nodes.ingest)
    g.add_node("planner", nodes.planner)
    g.add_node("humanizer", nodes.humanizer)
    g.add_node("stat_node", nodes.stat_node)
    g.add_node("forensic_node", nodes.forensic_node)
    g.add_node("meaning_node", nodes.meaning_node)
    g.add_node("style_node", nodes.style_node)
    g.add_node("aggregator", nodes.aggregator)
    g.add_node("acceptance", nodes.acceptance)
    g.add_node("finalize", nodes.finalize)

    g.add_edge(START, "ingest")
    g.add_edge("ingest", "planner")
    g.add_edge("planner", "humanizer")

    # fan-out to parallel critics, fan-in to aggregator
    for critic in _CRITICS:
        g.add_edge("humanizer", critic)
        g.add_edge(critic, "aggregator")

    g.add_edge("aggregator", "acceptance")

    g.add_conditional_edges(
        "acceptance",
        nodes.decision_router,
        {"continue": "planner", "stop": "finalize"},
    )
    g.add_edge("finalize", END)

    return g.compile()
