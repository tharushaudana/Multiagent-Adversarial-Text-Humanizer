"""Event plumbing: nodes push typed events onto a per-run queue that the
WebSocket handler drains. Passed to nodes via the LangGraph config.
"""
from __future__ import annotations

import asyncio
from typing import Any

from langchain_core.runnables import RunnableConfig


class Emitter:
    """Async queue of UI events for a single humanization run."""

    def __init__(self) -> None:
        self.queue: asyncio.Queue = asyncio.Queue()
        self._closed = False

    async def emit(self, type: str, **payload: Any) -> None:
        await self.queue.put({"type": type, **payload})

    async def close(self) -> None:
        if not self._closed:
            self._closed = True
            await self.queue.put(None)  # sentinel

    async def drain(self):
        """Yield events until closed."""
        while True:
            item = await self.queue.get()
            if item is None:
                break
            yield item


def get_emitter(config: RunnableConfig | None) -> Emitter | None:
    if not config:
        return None
    return (config.get("configurable") or {}).get("emitter")


async def emit(config: RunnableConfig | None, type: str, **payload: Any) -> None:
    em = get_emitter(config)
    if em is not None:
        await em.emit(type, **payload)
