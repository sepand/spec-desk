"""Cut a text into pieces for the page. The page shows each piece as text, so nothing in it can run."""

from __future__ import annotations

import re
import unicodedata

from .document import INVISIBLE, REFERENCE

_COMMENT = re.compile(r"<!--.*?(?:-->|$)", re.S)
_TOKEN = re.compile(
    r"(?P<comment><!--.*?(?:-->|$))"
    r"|(?P<code>`[^`\n]+`)"
    r"|(?P<bold>\*\*(?=\S)(?:.+?)(?<=\S)\*\*)"
    r"|(?P<italic>(?<![\w*])[*_](?=[^\s*_])[^*_\n]+?(?<=[^\s*_])[*_](?![\w*]))"
    r"|(?P<link>\[[^\]\n]+\]\([^)\s]+\))"
    r"|(?P<invisible>[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\U000e0000-\U000e007f]+)"
    r"|(?P<ref>" + REFERENCE.pattern + r")",
    re.S,
)


def pieces(text: str) -> list[dict]:
    """A list of {t: text, k: kind}. Kinds: bold, code, italic, link, ref, hidden. No kind means plain."""
    found: list[dict] = []

    def add(piece: str, kind: str = "", **more) -> None:
        if piece:
            found.append({"t": piece, **({"k": kind} if kind else {}), **more})

    at = 0
    for match in _TOKEN.finditer(text):
        add(text[at : match.start()])
        at = match.end()
        kind, token = match.lastgroup, match.group()
        if kind == "comment":
            add(re.sub(r"^<!--\s*|\s*-->$", "", token) or "empty comment", "hidden", why="comment")
        elif kind == "invisible":
            names = ", ".join(dict.fromkeys(unicodedata.name(c, f"U+{ord(c):04X}").lower() for c in token))
            add(f"{len(token)} invisible character{'s' if len(token) > 1 else ''}: {names}", "hidden", why="invisible")
        elif kind == "code":
            add(token[1:-1], "code")
        elif kind == "bold":
            inner = token[2:-2]
            if _TOKEN.search(inner):
                for piece in pieces(inner):
                    found.append({**piece, "k": piece.get("k", "bold")})
            else:
                add(inner, "bold")
        elif kind == "italic":
            add(token[1:-1], "italic")
        elif kind == "link":
            label, address = re.match(r"\[([^\]]+)\]\(([^)]+)\)", token).groups()
            add(label, "link", to=address)
        else:
            add(token, "ref")
    add(text[at:])
    return found


def has_hidden(text: str) -> bool:
    return bool(_COMMENT.search(text) or INVISIBLE.search(text))
