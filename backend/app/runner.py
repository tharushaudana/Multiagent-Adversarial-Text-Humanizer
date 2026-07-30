"""Drives the compiled graph for one humanization run."""
from __future__ import annotations

from typing import Any

from app.graph.build import build_graph
from app.graph.events import Emitter

_GRAPH = None


def get_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


def make_initial_state(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "original_text": payload["text"],
        "register": payload.get("register", "natural, clear"),
        "max_iterations": int(payload.get("max_iterations", 5)),
        "target_threshold": float(payload.get("target_threshold", 0.25)),
        "meaning_threshold": float(payload.get("meaning_threshold", 0.85)),
        "epsilon": float(payload.get("epsilon", 0.01)),
        "patience": int(payload.get("patience", 3)),
        "model_override": payload.get("model_override"),
    }


async def run_graph(payload: dict[str, Any], emitter: Emitter) -> dict[str, Any]:
    graph = get_graph()
    state = make_initial_state(payload)
    max_it = state["max_iterations"]
    config = {
        "configurable": {"emitter": emitter},
        "recursion_limit": max_it * 12 + 25,
    }
    try:
        result = await graph.ainvoke(state, config=config)
        return result
    except Exception as exc:  # surface failures to the UI instead of a silent hang
        await emitter.emit("error", message=f"{type(exc).__name__}: {exc}")
        raise
    finally:
        await emitter.close()
