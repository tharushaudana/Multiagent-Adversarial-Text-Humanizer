"""Metrics must rank obviously-AI text above obviously-human text, and the
fact checker must catch dropped numbers/entities."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.metrics.statistical import analyze_text
from app.metrics.facts import compare_facts, extract_facts

AI_TEXT = (
    "Moreover, it is important to note that artificial intelligence plays a "
    "crucial role in today's world. Furthermore, this transformative technology "
    "continues to delve into new realms. Additionally, it is essential to leverage "
    "these robust and seamless solutions. Consequently, organizations must navigate "
    "the complexities of this ever-evolving landscape. Ultimately, this represents a "
    "testament to human ingenuity and a rich tapestry of innovation."
)

HUMAN_TEXT = (
    "I didn't expect much when I opened the box. Honestly? It blew me away. "
    "The little motor whirs to life, and suddenly the whole desk hums. "
    "My cat hates it. She bolted the second it started. "
    "But here's the thing — after a week, I can't imagine working without it. "
    "Weird how fast that happens."
)


def test_ai_scores_higher_than_human():
    ai = analyze_text(AI_TEXT)
    human = analyze_text(HUMAN_TEXT)
    print(f"\nAI composite={ai.composite}  HUMAN composite={human.composite}")
    for s in ai.signals:
        print(f"  AI  {s.name:22s} {s.score}")
    for s in human.signals:
        print(f"  HUM {s.name:22s} {s.score}")
    assert ai.composite > human.composite
    assert ai.composite > 0.5
    assert human.composite < 0.5


def test_slop_signal_fires():
    ai = analyze_text(AI_TEXT)
    slop = next(s for s in ai.signals if s.name == "slop_lexicon")
    assert slop.score > 0.5


def test_transitions_signal_fires():
    ai = analyze_text(AI_TEXT)
    tr = next(s for s in ai.signals if s.name == "discourse_transitions")
    assert tr.score > 0.5


def test_facts_preserved_when_paraphrased():
    orig = "The algorithm runs in O(n log n) and improved throughput by 42% for the NASA team."
    good = "For NASA, throughput jumped 42% because the algorithm runs in O(n log n)."
    diff = compare_facts(orig, good)
    print("\npreserved diff:", diff.to_dict())
    assert diff.preserved


def test_facts_dropped_is_caught():
    orig = "The algorithm improved throughput by 42% for the NASA team."
    bad = "The algorithm made things quite a bit more efficient for the team."
    diff = compare_facts(orig, bad)
    print("\ndropped diff:", diff.to_dict())
    assert not diff.preserved
    assert "42" in str(diff.missing)


if __name__ == "__main__":
    test_ai_scores_higher_than_human()
    test_slop_signal_fires()
    test_transitions_signal_fires()
    test_facts_preserved_when_paraphrased()
    test_facts_dropped_is_caught()
    print("\nALL PASSED")
