"""Deterministic, dependency-free statistical AI-likeness detector.

Produces per-signal scores in [0, 1] where 1 == very AI-like, each with an
evidence string, plus a weighted composite. This mirrors the signals real
detectors key on (burstiness, rhythm, lexical predictability, slop lexicon)
so the adversarial loop optimizes against something measurable rather than
an LLM's opinion alone.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, asdict

from app.metrics import lexicon
from app.metrics.text_utils import split_sentences, words, words_lower


@dataclass
class SignalScore:
    name: str
    score: float           # 0..1, higher = more AI-like
    weight: float
    evidence: str
    detail: dict = field(default_factory=dict)


@dataclass
class StatReport:
    composite: float                 # 0..1 weighted AI-likelihood
    signals: list[SignalScore]
    confidence: float                # 0..1, grows with sample size
    sentence_lengths: list[int]
    num_words: int
    num_sentences: int

    def to_dict(self) -> dict:
        d = asdict(self)
        return d

    def top_evidence(self, k: int = 6) -> list[SignalScore]:
        return sorted(self.signals, key=lambda s: s.score * s.weight, reverse=True)[:k]


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _linmap(x: float, x0: float, x1: float) -> float:
    """0 when x==x0, 1 when x==x1, clamped. Works for x1<x0 too."""
    if x1 == x0:
        return 0.0
    return _clamp((x - x0) / (x1 - x0))


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _stdev(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


# ---- individual signals -------------------------------------------------

def _burstiness(sentences: list[str], slens: list[int]) -> SignalScore:
    """Human writing mixes very short and very long sentences (high variance)."""
    cv = (_stdev([float(x) for x in slens]) / _mean([float(x) for x in slens])) if slens and _mean([float(x) for x in slens]) else 0.0
    # CV ~0.75 = human/bursty (score 0); CV ~0.25 = uniform/AI (score 1)
    score = _linmap(cv, 0.75, 0.25)
    return SignalScore(
        name="burstiness",
        score=round(score, 3),
        weight=0.20,
        evidence=(
            f"Sentence-length variation is low (CV={cv:.2f}); human writing is "
            f"burstier, mixing short punchy lines with long ones."
            if score > 0.5 else
            f"Sentence-length variation looks natural (CV={cv:.2f})."
        ),
        detail={"cv": round(cv, 3), "mean_len": round(_mean([float(x) for x in slens]), 1)},
    )


def _opener_repetition(sentences: list[str]) -> SignalScore:
    openers: dict[str, int] = {}
    for s in sentences:
        w = words_lower(s)
        if w:
            openers[w[0]] = openers.get(w[0], 0) + 1
    repeat_rate = (max(openers.values()) / len(sentences)) if sentences and openers else 0.0
    score = _linmap(repeat_rate, 0.2, 0.6)
    top = max(openers, key=openers.get) if openers else ""
    return SignalScore(
        name="opener_repetition",
        score=round(score, 3),
        weight=0.10,
        evidence=(
            f"Sentences repeatedly open the same way (e.g. '{top}' starts "
            f"{int(repeat_rate * len(sentences))} of {len(sentences)})."
            if score > 0.4 else "Sentence openings are varied."
        ),
        detail={"repeat_rate": round(repeat_rate, 3), "top_opener": top},
    )


def _lexical_richness(toks: list[str]) -> SignalScore:
    """Moving-average type-token ratio; low diversity leans AI."""
    n = len(toks)
    if n < 30:
        mattr = len(set(toks)) / n if n else 1.0
    else:
        window = 50 if n >= 50 else n
        ratios = []
        for i in range(0, n - window + 1):
            chunk = toks[i:i + window]
            ratios.append(len(set(chunk)) / window)
        mattr = _mean(ratios)
    # MATTR ~0.78 rich/human (score 0); ~0.55 repetitive/AI (score 1)
    score = _linmap(mattr, 0.78, 0.55)
    return SignalScore(
        name="lexical_richness",
        score=round(score, 3),
        weight=0.12,
        evidence=(
            f"Vocabulary is repetitive (MATTR={mattr:.2f}); word choice recycles."
            if score > 0.5 else f"Vocabulary diversity is healthy (MATTR={mattr:.2f})."
        ),
        detail={"mattr": round(mattr, 3)},
    )


def _slop_lexicon(text: str, toks: list[str]) -> SignalScore:
    low = text.lower()
    word_hits = [w for w in toks if w in lexicon.SLOP_WORDS]
    phrase_hits = [p for p in lexicon.SLOP_PHRASES if re.search(r"\b" + re.escape(p) + r"\b", low)]
    n = max(len(toks), 1)
    per100 = (len(word_hits) + 2 * len(phrase_hits)) / n * 100
    score = _linmap(per100, 0.3, 4.0)
    found = sorted(set(word_hits))[:5] + phrase_hits[:3]
    return SignalScore(
        name="slop_lexicon",
        score=round(score, 3),
        weight=0.22,
        evidence=(
            f"Contains {len(word_hits) + len(phrase_hits)} LLM-favored words/phrases"
            f"{' (e.g. ' + ', '.join(found) + ')' if found else ''}."
            if score > 0.3 else "Little of the usual LLM vocabulary."
        ),
        detail={"per_100_words": round(per100, 2), "found": found},
    )


def _punctuation(text: str, sentences: list[str]) -> SignalScore:
    ns = max(len(sentences), 1)
    em = text.count("—") + len(re.findall(r"\s-\s|--", text))
    semi = text.count(";")
    em_rate = em / ns
    semi_rate = semi / ns
    score = _clamp(_linmap(em_rate, 0.1, 0.6) * 0.6 + _linmap(semi_rate, 0.1, 0.5) * 0.4)
    return SignalScore(
        name="punctuation",
        score=round(score, 3),
        weight=0.10,
        evidence=(
            f"Heavy use of em-dashes/semicolons ({em} em-dashes, {semi} semicolons "
            f"across {ns} sentences) — a common LLM tell."
            if score > 0.4 else "Punctuation rhythm looks natural."
        ),
        detail={"em_dashes": em, "semicolons": semi},
    )


def _transitions(sentences: list[str]) -> SignalScore:
    hits = 0
    examples: list[str] = []
    for s in sentences:
        w = words_lower(s)
        if w and w[0] in lexicon.SENTENCE_START_TRANSITIONS:
            hits += 1
            if len(examples) < 4:
                examples.append(w[0].capitalize())
    rate = hits / len(sentences) if sentences else 0.0
    score = _linmap(rate, 0.05, 0.4)
    return SignalScore(
        name="discourse_transitions",
        score=round(score, 3),
        weight=0.14,
        evidence=(
            f"{hits} sentence(s) open with formal connectors "
            f"({', '.join(examples)}) — an LLM discourse pattern."
            if score > 0.3 else "Discourse transitions are used sparingly."
        ),
        detail={"rate": round(rate, 3), "examples": examples},
    )


def _contractions(text: str, toks: list[str]) -> SignalScore:
    contr = len(re.findall(r"\b\w+'(?:t|s|re|ve|ll|d|m)\b", text.lower()))
    # expandable formal forms that a human would often contract
    formal = len(re.findall(r"\b(?:do not|does not|did not|is not|are not|was not|"
                            r"were not|cannot|will not|would not|should not|could not|"
                            r"it is|there is|they are|we are|you are|i am|that is)\b", text.lower()))
    total = contr + formal
    ratio = contr / total if total else 0.5
    # Low contraction ratio => formal/AI. score high when ratio low.
    score = _linmap(ratio, 0.5, 0.05)
    return SignalScore(
        name="contractions",
        score=round(score, 3),
        weight=0.07,
        evidence=(
            f"Almost no contractions ({contr} vs {formal} expandable forms); "
            f"reads stiff and formal."
            if score > 0.5 else f"Natural contraction use ({contr} found)."
        ),
        detail={"contractions": contr, "formal_forms": formal},
    )


def _ngram_repetition(toks: list[str]) -> SignalScore:
    if len(toks) < 6:
        return SignalScore("ngram_repetition", 0.0, 0.05, "Too short to assess repetition.")
    trigrams = [tuple(toks[i:i + 3]) for i in range(len(toks) - 2)]
    unique = len(set(trigrams))
    rep = 1 - unique / len(trigrams)
    score = _linmap(rep, 0.02, 0.25)
    return SignalScore(
        name="ngram_repetition",
        score=round(score, 3),
        weight=0.05,
        evidence=(
            f"Repeated 3-word patterns ({rep*100:.1f}% of trigrams recur)."
            if score > 0.4 else "Little phrase-level repetition."
        ),
        detail={"trigram_repeat_rate": round(rep, 3)},
    )


def analyze_text(text: str) -> StatReport:
    sentences = split_sentences(text)
    toks = words_lower(text)
    slens = [len(words(s)) for s in sentences]

    signals = [
        _burstiness(sentences, slens),
        _opener_repetition(sentences),
        _lexical_richness(toks),
        _slop_lexicon(text, toks),
        _punctuation(text, sentences),
        _transitions(sentences),
        _contractions(text, toks),
        _ngram_repetition(toks),
    ]

    total_w = sum(s.weight for s in signals) or 1.0
    composite = sum(s.score * s.weight for s in signals) / total_w

    # Confidence scales with sample size (words + sentences).
    confidence = _clamp(0.3 + 0.5 * _linmap(len(toks), 20, 250) + 0.2 * _linmap(len(sentences), 3, 20))

    return StatReport(
        composite=round(composite, 3),
        signals=signals,
        confidence=round(confidence, 3),
        sentence_lengths=slens,
        num_words=len(toks),
        num_sentences=len(sentences),
    )
