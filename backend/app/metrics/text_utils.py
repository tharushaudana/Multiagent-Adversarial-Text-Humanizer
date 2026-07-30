"""Lightweight, dependency-free tokenization helpers."""
from __future__ import annotations

import re

_SENTENCE_END = re.compile(r"(?<=[.!?])[\"'”’)\]]*\s+(?=[A-Z0-9\"'“(\[])")
_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_PARAGRAPH = re.compile(r"\n\s*\n")


def split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in _PARAGRAPH.split(text.strip()) if p.strip()]


def split_sentences(text: str) -> list[str]:
    """Regex sentence splitter — good enough for prose metrics, no NLTK needed."""
    text = text.strip()
    if not text:
        return []
    # Split on paragraph breaks first, then sentence boundaries within.
    sentences: list[str] = []
    for para in re.split(r"\n+", text):
        para = para.strip()
        if not para:
            continue
        parts = _SENTENCE_END.split(para)
        sentences.extend(s.strip() for s in parts if s.strip())
    return sentences


def words(text: str) -> list[str]:
    return _WORD.findall(text)


def words_lower(text: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(text)]
