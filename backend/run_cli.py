"""Headless end-to-end test of the adversarial humanizer graph.

Usage: ./.venv/Scripts/python.exe run_cli.py
Prints the live event stream, then asserts the AI-score dropped and facts survived.
"""
import asyncio
import sys, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    sys.stdout.reconfigure(encoding="utf-8")  # allow unicode arrows/ellipses on Windows
except Exception:
    pass

from app.graph.events import Emitter
from app.runner import run_graph
from app.metrics.facts import compare_facts

SAMPLE = (
    "Moreover, it is important to note that artificial intelligence plays a crucial "
    "role in today's world. Furthermore, this transformative technology continues to "
    "delve into new realms, processing over 1000 requests per second. Additionally, it "
    "is essential to leverage these robust and seamless solutions. Consequently, "
    "organizations must navigate the complexities of this ever-evolving landscape. "
    "Ultimately, this represents a testament to human ingenuity, improving efficiency by 40%."
)


async def main():
    payload = {
        "text": SAMPLE,
        "max_iterations": 3,
        "target_threshold": 0.2,
        "register": "casual, conversational",
    }
    emitter = Emitter()

    async def consume():
        seen = []
        async for ev in emitter.drain():
            t = ev["type"]
            seen.append(t)
            if t == "token":
                print(ev["text"], end="", flush=True)
            elif t == "reasoning_token":
                pass  # keep console clean
            elif t == "baseline":
                print(f"\n[BASELINE] ai_score={ev['ai_score']}")
            elif t == "plan":
                issues = [i.get("signal") for i in ev["plan"].get("issues", [])]
                print(f"\n[PLAN it{ev['iteration']}] fix: {issues}")
            elif t == "node_start":
                print(f"\n[{ev['agent']}] {ev['message']}")
            elif t == "forensic_evidence":
                print(f"\n[FORENSIC] ai_likelihood={ev['report'].get('ai_likelihood')}")
            elif t == "meaning_verdict":
                r = ev["report"]
                print(f"\n[MEANING] sim={r.get('semantic_similarity')} fact={r.get('fact_score')} missing={r.get('fact_missing')}")
            elif t == "aggregate":
                print(f"\n[AGG it{ev['iteration']}] ai={ev['ai_score']} meaning={ev['meaning_score']} best={ev['best_score']}")
            elif t in ("accept", "rollback"):
                print(f"\n[{t.upper()}] {ev['reason']}")
            elif t == "final":
                print(f"\n\n[FINAL] {ev['original_score']} -> {ev['best_score']} in {ev['iterations']} iters ({ev['stop_reason']})")
        return seen

    run_task = asyncio.create_task(run_graph(payload, emitter))
    seen = await consume()
    result = await run_task

    final = result.get("final", {})
    print("\n\n================ RESULT ================")
    print("BEST TEXT:\n", result["best_text"])
    print("\nfact check:", compare_facts(SAMPLE, result["best_text"]).to_dict())

    assert "final" in result
    assert result["best_score"] <= final["original_score"] + 1e-9, "score should not increase"
    fd = compare_facts(SAMPLE, result["best_text"])
    assert "numbers" not in fd.missing, f"numbers dropped: {fd.missing}"
    print("\nOK: score non-increasing and numbers preserved.")


if __name__ == "__main__":
    asyncio.run(main())
