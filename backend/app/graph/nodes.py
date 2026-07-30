"""All graph node functions + the pure critic runners they wrap.

Flow: ingest -> planner -> humanizer -> {stat, forensic, meaning, style}
      -> aggregator -> acceptance -> decision -> (planner | END)
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

from langchain_core.runnables import RunnableConfig

from app.graph import prompts
from app.graph.events import emit
from app.graph.jsonutil import parse_json
from app.graph.llm import get_llm, extract_text, iter_stream_parts
from app.graph.state import HumanizerState
from app.metrics.statistical import analyze_text
from app.metrics.facts import compare_facts


# ---------------------------------------------------------------- helpers

def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    try:
        return max(lo, min(hi, float(x)))
    except (TypeError, ValueError):
        return hi


def fuse_ai_score(stat: dict, forensic: dict, style: dict) -> float:
    """Composite AI-likelihood in [0,1] from the measurable + LLM signals."""
    stat_c = _clamp(stat.get("composite", 0.5))
    forensic_c = _clamp(forensic.get("ai_likelihood", 0.5))
    # The forensic "prosecutor" is biased to always find AI evidence, so its
    # absolute likelihood is a weak gradient; the statistical detector carries
    # the real signal. Weight accordingly (0.7 / 0.3) and add a mild style penalty.
    consistency = _clamp(style.get("consistency", 1.0)) if style else 1.0
    style_pen = (1.0 - consistency) * 0.1
    return round(_clamp(0.7 * stat_c + 0.3 * forensic_c + style_pen), 3)


def fuse_meaning_score(meaning: dict) -> float:
    semantic = _clamp(meaning.get("semantic_similarity", 1.0))
    fact = _clamp(meaning.get("fact_score", 1.0))
    score = min(semantic, fact) if meaning.get("fact_hard_loss") else 0.5 * semantic + 0.5 * fact
    return round(score, 3)


# ------------------------------------------------------- pure critic runners

def run_statistical(text: str) -> dict:
    return analyze_text(text).to_dict()


async def run_forensic(text: str, model_override: str | None) -> dict:
    llm = get_llm("forensic", thinking=False, temperature=0.3,
                  max_tokens=1500, model_override=model_override)
    resp = await llm.ainvoke([
        ("system", prompts.FORENSIC_SYSTEM),
        ("human", f"Analyze this passage:\n\n{text}"),
    ])
    data = parse_json(extract_text(resp.content), default={"ai_likelihood": 0.5, "evidence": []})
    data["ai_likelihood"] = _clamp(data.get("ai_likelihood", 0.5))
    return data


async def run_meaning(original: str, candidate: str, model_override: str | None) -> dict:
    fact = compare_facts(original, candidate)
    if candidate.strip() == original.strip():
        return {"semantic_similarity": 1.0, "preserved": True, "drifted_claims": [],
                "fact_score": 1.0, "fact_missing": {}, "fact_hard_loss": False}
    llm = get_llm("meaning", thinking=False, temperature=0.1,
                  max_tokens=800, model_override=model_override)
    resp = await llm.ainvoke([
        ("system", prompts.MEANING_SYSTEM),
        ("human", f"ORIGINAL:\n{original}\n\nREWRITE:\n{candidate}"),
    ])
    data = parse_json(extract_text(resp.content),
                      default={"semantic_similarity": 0.8, "preserved": True, "drifted_claims": []})
    data["semantic_similarity"] = _clamp(data.get("semantic_similarity", 0.8))
    data["fact_score"] = fact.score
    data["fact_missing"] = fact.missing
    data["fact_hard_loss"] = not fact.preserved and bool(fact.missing)
    if not fact.preserved:
        data["preserved"] = False
    return data


async def run_style(text: str, register: str, model_override: str | None) -> dict:
    llm = get_llm("style", thinking=False, temperature=0.2,
                  max_tokens=500, model_override=model_override)
    resp = await llm.ainvoke([
        ("system", prompts.STYLE_SYSTEM.replace("{register}", register)),
        ("human", text),
    ])
    data = parse_json(extract_text(resp.content),
                      default={"consistency": 1.0, "matches_register": True, "issues": []})
    data["consistency"] = _clamp(data.get("consistency", 1.0))
    return data


# ----------------------------------------------------------------- nodes

async def ingest(state: HumanizerState, config: RunnableConfig) -> dict:
    text = state["original_text"]
    mo = state.get("model_override")
    register = state.get("register", "natural, clear")
    await emit(config, "node_start", agent="ingest", iteration=0,
               message="Measuring the original text…")

    stat = run_statistical(text)
    forensic, style = await asyncio.gather(
        run_forensic(text, mo),
        run_style(text, register, mo),
    )
    meaning = {"semantic_similarity": 1.0, "preserved": True, "drifted_claims": [],
               "fact_score": 1.0, "fact_missing": {}, "fact_hard_loss": False}
    ai_score = fuse_ai_score(stat, forensic, style)

    await emit(config, "baseline", iteration=0, ai_score=ai_score,
               stat=stat, forensic=forensic, style=style, text=text)

    entry = {"iteration": 0, "ai_score": ai_score, "meaning_score": 1.0,
             "accepted": True, "text": text, "stat": stat, "forensic": forensic}
    return {
        "current_text": text,
        "best_text": text,
        "best_score": ai_score,
        "ai_score": ai_score,
        "meaning_score": 1.0,
        "stat_report": stat,
        "forensic_report": forensic,
        "meaning_report": meaning,
        "style_report": style,
        "iteration": 0,
        "patience_counter": 0,
        "escalate": False,
        "history": [entry],
    }


async def planner(state: HumanizerState, config: RunnableConfig) -> dict:
    it = state["iteration"] + 1
    mo = state.get("model_override")
    await emit(config, "node_start", agent="planner", iteration=it,
               message="Planning targeted edits from the evidence…")

    stat = state["stat_report"]
    forensic = state.get("forensic_report", {})
    top_signals = sorted(stat["signals"], key=lambda s: s["score"] * s["weight"], reverse=True)
    evidence = {
        "statistical_top_issues": [
            {"signal": s["name"], "score": s["score"], "evidence": s["evidence"]}
            for s in top_signals if s["score"] > 0.3
        ][:6],
        "forensic_evidence": forensic.get("evidence", [])[:5],
        "current_ai_score": state["best_score"],
    }
    sys = prompts.PLANNER_SYSTEM + (prompts.PLANNER_ESCALATE_NOTE if state.get("escalate") else "")
    llm = get_llm("planner", thinking=False, temperature=0.4,
                  max_tokens=1200, model_override=mo)
    resp = await llm.ainvoke([
        ("system", sys),
        ("human", f"TEXT:\n{state['best_text']}\n\nEVIDENCE:\n{json.dumps(evidence, indent=2)}\n\n"
                  f"Produce the edit plan."),
    ])
    plan = parse_json(extract_text(resp.content),
                      default={"issues": [], "global_guidance": "Make it read more naturally.",
                               "preserve": "all facts and numbers"})
    await emit(config, "plan", iteration=it, agent="planner", plan=plan)
    return {"edit_plan": plan, "iteration": it}


async def humanizer(state: HumanizerState, config: RunnableConfig) -> dict:
    it = state["iteration"]
    mo = state.get("model_override")
    register = state.get("register", "natural, clear")
    plan = state.get("edit_plan", {})
    await emit(config, "node_start", agent="humanizer", iteration=it,
               message="Rewriting — applying only the planned fixes…")

    user = (
        f"EDIT PLAN:\n{json.dumps(plan, indent=2)}\n\n"
        f"PASSAGE TO REVISE:\n{state['best_text']}\n\n"
        f"Apply only the plan. Return the full revised passage as plain text."
    )
    messages = [
        ("system", prompts.HUMANIZER_SYSTEM.replace("{register}", register)),
        ("human", user),
    ]

    text_parts: list[str] = []
    try:
        llm = get_llm("humanizer", streaming=True, thinking=True,
                      max_tokens=4096, model_override=mo)
        async for chunk in llm.astream(messages):
            for kind, piece in iter_stream_parts(chunk.content):
                if kind == "text":
                    text_parts.append(piece)
                    await emit(config, "token", agent="humanizer", iteration=it, text=piece)
                else:
                    await emit(config, "reasoning_token", agent="humanizer", iteration=it, text=piece)
    except Exception as exc:
        # Streaming connections to the endpoint can drop mid-response; fall back
        # to a single non-streaming call (SDK retries) and animate the result.
        await emit(config, "token_reset", agent="humanizer", iteration=it,
                   message=f"stream dropped ({type(exc).__name__}); retrying without streaming")
        text_parts = []
        llm = get_llm("humanizer", streaming=False, thinking=True,
                      max_tokens=4096, model_override=mo)
        resp = await llm.ainvoke(messages)
        full = extract_text(resp.content)
        text_parts.append(full)
        for word in full.split(" "):
            await emit(config, "token", agent="humanizer", iteration=it, text=word + " ")

    new_text = "".join(text_parts).strip().strip('"').strip()
    if not new_text:
        new_text = state["best_text"]
    await emit(config, "humanized", iteration=it, text=new_text)
    return {"current_text": new_text}


async def stat_node(state: HumanizerState, config: RunnableConfig) -> dict:
    it = state["iteration"]
    report = run_statistical(state["current_text"])
    await emit(config, "stat_scores", iteration=it, agent="statistical", report=report)
    return {"stat_report": report}


async def forensic_node(state: HumanizerState, config: RunnableConfig) -> dict:
    it = state["iteration"]
    await emit(config, "node_start", agent="forensic", iteration=it,
               message="Prosecutor examining the rewrite…")
    report = await run_forensic(state["current_text"], state.get("model_override"))
    await emit(config, "forensic_evidence", iteration=it, agent="forensic", report=report)
    return {"forensic_report": report}


async def meaning_node(state: HumanizerState, config: RunnableConfig) -> dict:
    it = state["iteration"]
    await emit(config, "node_start", agent="meaning", iteration=it,
               message="Checking meaning is preserved…")
    report = await run_meaning(state["original_text"], state["current_text"],
                               state.get("model_override"))
    await emit(config, "meaning_verdict", iteration=it, agent="meaning", report=report)
    return {"meaning_report": report}


async def style_node(state: HumanizerState, config: RunnableConfig) -> dict:
    it = state["iteration"]
    report = await run_style(state["current_text"], state.get("register", "natural, clear"),
                             state.get("model_override"))
    await emit(config, "style_verdict", iteration=it, agent="style", report=report)
    return {"style_report": report}


async def aggregator(state: HumanizerState, config: RunnableConfig) -> dict:
    it = state["iteration"]
    ai_score = fuse_ai_score(state["stat_report"], state["forensic_report"], state["style_report"])
    meaning_score = fuse_meaning_score(state["meaning_report"])
    aggregated = {"ai_score": ai_score, "meaning_score": meaning_score,
                  "best_score": state["best_score"]}
    await emit(config, "aggregate", iteration=it, ai_score=ai_score,
               meaning_score=meaning_score, best_score=state["best_score"])
    return {"ai_score": ai_score, "meaning_score": meaning_score, "aggregated": aggregated}


async def acceptance(state: HumanizerState, config: RunnableConfig) -> dict:
    it = state["iteration"]
    ai_score = state["ai_score"]
    meaning_score = state["meaning_score"]
    epsilon = state.get("epsilon", 0.01)
    meaning_threshold = state.get("meaning_threshold", 0.85)

    improved = ai_score <= state["best_score"] - epsilon
    meaning_ok = meaning_score >= meaning_threshold
    accepted = improved and meaning_ok

    updates: dict[str, Any] = {}
    if accepted:
        reason = f"AI-likeness dropped {state['best_score']:.2f} → {ai_score:.2f}, meaning intact."
        updates["best_text"] = state["current_text"]
        updates["best_score"] = ai_score
        updates["patience_counter"] = 0
        updates["escalate"] = False
    else:
        if not meaning_ok:
            reason = f"Rejected: meaning drifted (score {meaning_score:.2f} < {meaning_threshold})."
        else:
            reason = f"Rejected: no improvement ({ai_score:.2f} vs best {state['best_score']:.2f})."
        updates["current_text"] = state["best_text"]        # rollback
        updates["patience_counter"] = state.get("patience_counter", 0) + 1
        updates["escalate"] = True

    entry = {
        "iteration": it, "ai_score": ai_score, "meaning_score": meaning_score,
        "accepted": accepted, "reason": reason,
        "text": state["current_text"] if accepted else state["best_text"],
        "stat": state["stat_report"], "forensic": state["forensic_report"],
        "meaning": state["meaning_report"], "plan": state.get("edit_plan", {}),
    }
    history = state.get("history", []) + [entry]
    updates["history"] = history

    await emit(config, "accept" if accepted else "rollback",
               iteration=it, accepted=accepted, reason=reason,
               ai_score=ai_score, meaning_score=meaning_score,
               best_score=updates.get("best_score", state["best_score"]))
    return updates


def decision_router(state: HumanizerState) -> str:
    best = state.get("best_score", 1.0)
    it = state["iteration"]
    if best <= state.get("target_threshold", 0.25):
        return "stop"
    if it >= state.get("max_iterations", 5):
        return "stop"
    if state.get("patience_counter", 0) >= state.get("patience", 3):
        return "stop"
    return "continue"


async def finalize(state: HumanizerState, config: RunnableConfig) -> dict:
    reason = "target reached" if state.get("best_score", 1) <= state.get("target_threshold", 0.25) \
        else ("max iterations" if state["iteration"] >= state.get("max_iterations", 5)
              else "converged (no further improvement)")
    final = {
        "best_text": state["best_text"],
        "best_score": state["best_score"],
        "original_score": state["history"][0]["ai_score"] if state.get("history") else None,
        "iterations": state["iteration"],
        "stop_reason": reason,
    }
    await emit(config, "final", **final)
    return {"final": final, "should_continue": False}
