"""Tolerant JSON extraction from LLM output."""
from __future__ import annotations

import json
import re


def parse_json(raw: str, default: dict | None = None) -> dict:
    """Best-effort parse: strips code fences, then falls back to the first
    balanced {...} object found in the string."""
    if not raw:
        return default or {}
    s = raw.strip()
    s = re.sub(r"^```(?:json)?", "", s).strip()
    s = re.sub(r"```$", "", s).strip()
    try:
        return json.loads(s)
    except Exception:
        pass
    # find first balanced object
    start = s.find("{")
    if start != -1:
        depth = 0
        for i in range(start, len(s)):
            if s[i] == "{":
                depth += 1
            elif s[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(s[start:i + 1])
                    except Exception:
                        break
    return default or {}
