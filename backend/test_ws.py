"""Smoke test for the WebSocket API. Requires the server running:
  ./.venv/Scripts/python.exe -m uvicorn app.main:app --port 8000
Then: ./.venv/Scripts/python.exe test_ws.py
"""
import asyncio
import json
import sys
import websockets

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SAMPLE = (
    "Moreover, it is important to note that artificial intelligence plays a crucial "
    "role in today's world. Furthermore, this transformative technology continues to "
    "delve into new realms, processing over 1000 requests per second. Additionally, "
    "organizations must navigate the complexities of this ever-evolving landscape, "
    "improving efficiency by 40%."
)


async def main():
    uri = "ws://127.0.0.1:8000/ws/humanize"
    async with websockets.connect(uri, max_size=None) as ws:
        await ws.send(json.dumps({
            "action": "start", "text": SAMPLE,
            "max_iterations": 2, "target_threshold": 0.2,
            "register": "casual, conversational",
        }))
        types = {}
        while True:
            raw = await asyncio.wait_for(ws.recv(), timeout=300)
            ev = json.loads(raw)
            t = ev["type"]
            types[t] = types.get(t, 0) + 1
            if t == "baseline":
                print("baseline ai_score:", ev["ai_score"])
            elif t in ("accept", "rollback"):
                print(f"it{ev['iteration']} {t}: {ev['reason']}")
            elif t == "final":
                print(f"FINAL {ev['original_score']} -> {ev['best_score']} ({ev['stop_reason']})")
            elif t == "run_complete":
                break
            elif t == "error":
                print("ERROR:", ev["message"]); break
        print("event counts:", types)
        assert "final" in types, "no final event"
        print("WS OK")


if __name__ == "__main__":
    asyncio.run(main())
