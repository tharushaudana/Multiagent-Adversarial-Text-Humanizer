"""Shared LangGraph state for the adversarial humanizer."""
from __future__ import annotations

from typing import Any, TypedDict


class HumanizerState(TypedDict, total=False):
    # inputs / config
    original_text: str
    register: str                 # target human register e.g. "casual", "professional"
    max_iterations: int
    target_threshold: float       # stop when best ai_score <= this
    meaning_threshold: float      # min meaning-preservation to accept an edit
    epsilon: float                # min ai_score improvement to accept
    patience: int                 # stop after N non-improving iterations
    model_override: str | None    # None | "pro" | "flash"

    # evolving text
    current_text: str
    best_text: str
    best_score: float

    # loop bookkeeping
    iteration: int
    patience_counter: int
    escalate: bool                # planner should be bolder after a rollback
    should_continue: bool

    # latest critic reports (distinct keys => safe parallel writes)
    stat_report: dict[str, Any]
    forensic_report: dict[str, Any]
    meaning_report: dict[str, Any]
    style_report: dict[str, Any]

    # fused scores for this iteration
    ai_score: float
    meaning_score: float
    aggregated: dict[str, Any]

    # planner output
    edit_plan: dict[str, Any]

    # full history of iterations (for UI + final summary)
    history: list[dict[str, Any]]
    final: dict[str, Any]
