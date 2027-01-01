"""The version of a document: a short code made from its words, and nothing else."""

from __future__ import annotations

import hashlib
import re

_TICK = re.compile(r"^(\s*[-*]\s+)\[[ xX]\]", re.M)
_STATUS = re.compile(r"^\*\*Status\*\*\s*:.*$\n?", re.M)


def same_words(text: str) -> str:
    """The text without the things that do not change its words: line endings, end spaces, status and ticks."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+$", "", text, flags=re.M)
    text = _STATUS.sub("", text)
    return _TICK.sub(r"\1[ ]", text).rstrip("\n") + "\n"


def version_of(text: str) -> str:
    return hashlib.sha256(same_words(text).encode("utf-8")).hexdigest()


def short(version: str) -> str:
    return version[:8]
