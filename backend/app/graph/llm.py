"""LLM factory for the DeepSeek Anthropic-compatible endpoint + content helpers.

DeepSeek v4 models are *reasoning* models: message content comes back as a list
of blocks ({"type": "thinking", ...} and {"type": "text", ...}) rather than a
plain string, and streaming emits those block-deltas as either dicts or bare
strings. The helpers here normalize both shapes. `thinking={"type":"disabled"}`
is honored by the endpoint and is used for structured/JSON critic calls.
"""
from __future__ import annotations

from typing import Any, Iterable, Literal

from langchain_anthropic import ChatAnthropic

from app.config import get_settings

Role = Literal["planner", "humanizer", "forensic", "meaning", "style"]

# Roles that benefit from quality/long-context -> pro; the rest -> flash.
_PRO_ROLES = {"planner", "humanizer"}


def _model_for(role: Role, override: str | None) -> str:
    settings = get_settings()
    if override == "pro":
        return settings.model_pro
    if override == "flash":
        return settings.model_flash
    return settings.model_pro if role in _PRO_ROLES else settings.model_flash


def get_llm(
    role: Role,
    *,
    streaming: bool = False,
    thinking: bool = True,
    max_tokens: int = 4096,
    temperature: float = 0.7,
    model_override: str | None = None,
) -> ChatAnthropic:
    """Build a ChatAnthropic client pointed at DeepSeek.

    model_override: None (auto-route by role) | "pro" | "flash".
    thinking=False disables the model's reasoning trace (used for JSON critics).
    """
    settings = get_settings()
    kwargs: dict[str, Any] = dict(
        model=_model_for(role, model_override),
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        max_tokens=max_tokens,
        streaming=streaming,
        max_retries=3,
        default_request_timeout=180.0,
    )
    if thinking:
        # Anthropic API requires temperature == 1 when extended thinking is on.
        kwargs["temperature"] = 1
    else:
        kwargs["thinking"] = {"type": "disabled"}
        kwargs["temperature"] = temperature
    return ChatAnthropic(**kwargs)


def extract_text(content: Any) -> str:
    """Visible answer text from a message content (str | list[block])."""
    if isinstance(content, str):
        return content
    parts: list[str] = []
    for block in content or []:
        if isinstance(block, dict):
            if block.get("type") == "text" and block.get("text"):
                parts.append(block["text"])
        elif isinstance(block, str):
            parts.append(block)
    return "".join(parts)


def iter_stream_parts(chunk_content: Any) -> Iterable[tuple[str, str]]:
    """Yield (kind, text) pairs from one streamed chunk's content.

    kind is "text" or "thinking". Handles both dict-block and bare-string chunks.
    """
    if isinstance(chunk_content, str):
        if chunk_content:
            yield ("text", chunk_content)
        return
    for block in chunk_content or []:
        if isinstance(block, dict):
            btype = block.get("type")
            if btype == "text" and block.get("text"):
                yield ("text", block["text"])
            elif btype == "thinking" and block.get("thinking"):
                yield ("thinking", block["thinking"])
        elif isinstance(block, str) and block:
            yield ("text", block)
