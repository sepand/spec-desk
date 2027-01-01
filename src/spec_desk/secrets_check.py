"""Find text that looks like a key or a password, before it is saved or sent."""

from __future__ import annotations

import math
import re

KNOWN = re.compile(
    r"AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|sk-[A-Za-z0-9_-]{20,}|xox[abprs]-[A-Za-z0-9-]{10,}|"
    r"ATATT[A-Za-z0-9_=-]{20,}|AIza[0-9A-Za-z_-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}")
NAMED = re.compile(r"\b(pass(?:word|code|wd)?|pwd|secret|token|api[ _-]?key|access[ _-]?key)\b\s*(?:is|=|:)\s*[\"']?([^\s\"',;]{6,})", re.I)
LONG = re.compile(r"(?<![\w/.-])[A-Za-z0-9+/_=-]{28,}(?![\w/.-])")


def _mixed(text: str) -> bool:
    counts = [text.count(c) / len(text) for c in set(text)]
    spread = -sum(p * math.log2(p) for p in counts)
    return spread > 4 and bool(re.search(r"\d", text)) and bool(re.search(r"[a-z]", text)) and bool(re.search(r"[A-Z]", text))


def find_secret(text: str) -> str:
    """A short hint at what looks like a secret, without showing it, or an empty text."""
    match = KNOWN.search(text)
    if match:
        return f"{match.group()[:4]}..."
    for match in NAMED.finditer(text):
        value = match.group(2)
        if re.search(r"\d|[^\w]", value) or len(value) >= 12:
            return f"{match.group(1)} {value[:2]}..."
    for match in LONG.finditer(text):
        if _mixed(match.group()):
            return f"{match.group()[:4]}..."
    return ""
