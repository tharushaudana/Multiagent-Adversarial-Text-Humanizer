"""Deterministic extraction of facts that must survive humanization:
numbers, capitalized entities/names, acronyms, URLs, and citations.

Used by the Meaning Checker to catch semantic drift the LLM might miss
(e.g. "O(n log n)" silently becoming "quite efficient").
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict

# Numbers incl. decimals, percentages, big-O-ish tokens, years.
_NUMBER = re.compile(r"\d[\d,]*\.?\d*")
_ACRONYM = re.compile(r"\b[A-Z]{2,}(?:s)?\b")
_URL = re.compile(r"https?://\S+|www\.\S+")
_CITATION = re.compile(r"\[\d+\]|\(\d{4}\)|et al\.?")
# Proper nouns: capitalized words not at sentence start heuristically kept broad.
_PROPER = re.compile(r"\b[A-Z][a-zA-Z]+(?:\s[A-Z][a-zA-Z]+)*\b")

_STOP_CAPS = {"The", "A", "An", "This", "That", "These", "Those", "It", "In",
              "On", "At", "For", "But", "And", "Or", "If", "When", "While",
              "However", "Moreover", "Furthermore", "Additionally", "Therefore",
              "Thus", "Also", "As", "So", "We", "I", "They", "You", "He", "She"}


@dataclass
class FactSet:
    numbers: set
    entities: set
    acronyms: set
    urls: set
    citations: set

    def to_dict(self) -> dict:
        return {k: sorted(v) for k, v in asdict(self).items()}


def _norm_number(n: str) -> str:
    return n.replace(",", "").rstrip(".")


def _appears_midsentence(text: str, e: str) -> bool:
    """True if `e` occurs capitalized right after a lowercase letter or comma —
    i.e. it's a real proper noun, not just a sentence-initial capital."""
    return re.search(r"(?<=[a-z,])\s+" + re.escape(e) + r"\b", text) is not None


def extract_facts(text: str) -> FactSet:
    numbers = {_norm_number(n) for n in _NUMBER.findall(text) if any(c.isdigit() for c in n)}
    numbers = {n for n in numbers if n}
    acronyms = set(_ACRONYM.findall(text))
    urls = set(_URL.findall(text))
    citations = set(_CITATION.findall(text))
    entities = {
        e for e in _PROPER.findall(text)
        if e not in _STOP_CAPS
        and e not in acronyms
        and len(e) > 1
        # keep multi-word names, or single words that appear mid-sentence
        # (drops sentence-initial connectors like "Consequently"/"Ultimately")
        and (" " in e or _appears_midsentence(text, e))
    }
    return FactSet(numbers=numbers, entities=entities, acronyms=acronyms,
                   urls=urls, citations=citations)


@dataclass
class FactDiff:
    preserved: bool
    missing: dict          # category -> list of dropped items
    score: float           # 1.0 = nothing lost

    def to_dict(self) -> dict:
        return asdict(self)


def compare_facts(original: str, candidate: str) -> FactDiff:
    o, c = extract_facts(original), extract_facts(candidate)
    cand_text_low = candidate.lower()
    missing: dict[str, list] = {}
    weights = {"numbers": 1.0, "acronyms": 0.8, "urls": 1.0,
               "citations": 1.0, "entities": 0.3}
    lost_weight = 0.0
    total_weight = 0.0
    for cat, wt in weights.items():
        o_items = getattr(o, cat)
        c_items = getattr(c, cat)
        for item in o_items:
            total_weight += wt
            # entity/acronym may survive with different casing -> substring check
            present = item in c_items or item.lower() in cand_text_low
            if not present:
                lost_weight += wt
                missing.setdefault(cat, []).append(item)
    score = 1.0 if total_weight == 0 else 1.0 - lost_weight / total_weight
    # Any dropped number/url/citation is a hard failure regardless of ratio.
    hard_loss = any(k in missing for k in ("numbers", "urls", "citations"))
    return FactDiff(
        preserved=(score >= 0.999 and not hard_loss),
        missing=missing,
        score=round(score, 3),
    )
