"""Check that a source uses an expert word. Only the name of a general article leaves this computer."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request

ENCYCLOPEDIA = "https://en.wikipedia.org"


def article_address(title: str) -> str:
    return f"{ENCYCLOPEDIA}/wiki/{urllib.parse.quote(title.strip().replace(' ', '_'))}"


def read_article(title: str) -> dict | None:
    address = f"{ENCYCLOPEDIA}/api/rest_v1/page/summary/{urllib.parse.quote(title.strip().replace(' ', '_'), safe='')}"
    request = urllib.request.Request(address, headers={"User-Agent": "spec-desk (a local tool)", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=8) as answer:
            return json.loads(answer.read(400_000).decode("utf-8", "replace"))
    except (urllib.error.URLError, ValueError, OSError):
        return None


def check_source(word: str, title: str, private: list[str], read=read_article) -> str:
    """The address of an article that uses the word, or nothing. A title that holds the owner's own words is not sent."""
    from .wording import key_words

    title = title.strip()
    if not title or len(title) > 60 or len(title.split()) > 6:
        return ""
    if any(text and len(text) > 3 and text.lower() in title.lower() for text in private):
        return ""
    article = read(title)
    if not article or article.get("type") not in (None, "standard"):
        return ""
    text = f"{article.get('title', '')} {article.get('extract', '')}"
    wanted = key_words(word) or {word.lower()}
    found = key_words(text)
    if not (wanted <= found or re.search(rf"\b{re.escape(word)}", text, re.I)):
        return ""
    return article_address(article.get("title") or title)
