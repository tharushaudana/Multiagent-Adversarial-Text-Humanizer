"""FastAPI app: REST /config + WebSocket /ws/humanize that streams the
adversarial humanization run live and supports a stop control message.
"""
from __future__ import annotations

import asyncio

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.graph.events import Emitter
from app.runner import run_graph

app = FastAPI(title="Adversarial Text Humanizer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/config")
async def config() -> dict:
    s = get_settings()
    return {
        "models": [
            {"id": "auto", "label": "Auto (pro rewrites · flash critics)"},
            {"id": "pro", "label": f"Pro only ({s.model_pro})"},
            {"id": "flash", "label": f"Flash only ({s.model_flash})"},
        ],
        "registers": ["casual, conversational", "professional", "academic",
                      "journalistic", "storytelling", "natural, clear"],
        "defaults": {
            "max_iterations": 5,
            "target_threshold": 0.25,
            "meaning_threshold": 0.85,
            "register": "natural, clear",
        },
    }


@app.get("/health")
async def health() -> dict:
    return {"ok": True}


async def _forward(emitter: Emitter, ws: WebSocket) -> None:
    async for ev in emitter.drain():
        await ws.send_json(ev)
    await ws.send_json({"type": "run_complete"})


async def _cancel(run: asyncio.Task | None, fwd: asyncio.Task | None) -> None:
    for task in (run, fwd):
        if task and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass


@app.websocket("/ws/humanize")
async def ws_humanize(ws: WebSocket) -> None:
    await ws.accept()
    run: asyncio.Task | None = None
    fwd: asyncio.Task | None = None
    try:
        while True:
            msg = await ws.receive_json()
            action = msg.get("action")

            if action == "start":
                if not (msg.get("text") or "").strip():
                    await ws.send_json({"type": "error", "message": "No text provided."})
                    continue
                await _cancel(run, fwd)
                emitter = Emitter()
                run = asyncio.create_task(run_graph(msg, emitter))
                fwd = asyncio.create_task(_forward(emitter, ws))

            elif action == "stop":
                await _cancel(run, fwd)
                run = fwd = None
                await ws.send_json({"type": "stopped"})

            elif action == "ping":
                await ws.send_json({"type": "pong"})

    except WebSocketDisconnect:
        await _cancel(run, fwd)
    except Exception as exc:  # pragma: no cover - defensive
        try:
            await ws.send_json({"type": "error", "message": f"{type(exc).__name__}: {exc}"})
        except Exception:
            pass
        await _cancel(run, fwd)
