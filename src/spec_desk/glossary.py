"""The word list of a project: GLOSSARY.md, readable without the app."""

from __future__ import annotations

import re
from pathlib import Path

from .textfile import TextFile, write_text

ENTRY = re.compile(r"^\*\*(?P<word>[^*]+)\*\*:\s*(?P<meaning>.*)$")
LISTED = re.compile(r"^_(?P<what>Avoid|Also said)_:\s*(?P<words>.*)$")
SAID = re.compile(r"^\|\s*(?P<said>[^|]+?)\s*\|\s*(?P<means>[^|]+?)\s*\|$")
HEAD = "# Glossary\n\nThe words of this project. Spec Desk uses them in every conversation.\n"


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    found: list[dict] = []
    said: dict[str, list[str]] = {}
    closed = True
    for line in TextFile.read(path).lines:
        if entry := ENTRY.match(line):
            found.append({"word": entry["word"].strip(), "meaning": entry["meaning"].strip(), "avoid": [], "also": []})
        elif found and (listed := LISTED.match(line)):
            names = [name.strip() for name in listed["words"].split(",") if name.strip()]
            found[-1]["avoid" if listed["what"] == "Avoid" else "also"] += names
        elif (row := SAID.match(line)) and not set(row["said"]) <= {"-", ":"} and row["said"] != "They say":
            said.setdefault(row["means"], []).append(row["said"])
        elif found and line.strip() and not line.startswith(("#", "|")) and not closed:
            found[-1]["meaning"] = f"{found[-1]['meaning']} {line.strip()}".strip()
        closed = not line.strip()
    for means, names in said.items():
        entry = next((one for one in found if one["word"].lower() == means.lower()), None)
        for name in names:
            words = [part.strip() for part in name.split(",")]
            if entry:
                entry["also"] += words
            else:
                found.append({"word": means, "meaning": "", "avoid": [], "also": words})
    return found


def put(path: Path, word: str, meaning: str, also: list[str] = (), avoid: list[str] = ()) -> None:
    """Add a word, or change the meaning of one that is there. Everything else in the file stays."""
    text = TextFile.read(path).text if path.exists() else HEAD
    lines = text.rstrip("\n").split("\n")
    new = [f"**{word}**: {meaning}"]
    at = next((i for i, line in enumerate(lines) if (m := ENTRY.match(line)) and m["word"].strip().lower() == word.lower()), None)
    old = next((one for one in read(path) if one["word"].lower() == word.lower()), {"avoid": [], "also": []})
    names = {"Avoid": list(dict.fromkeys([*old["avoid"], *avoid])), "Also said": list(dict.fromkeys([*old["also"], *also]))}
    new += [f"_{what}_: {', '.join(words)}" for what, words in names.items() if words]
    if at is None:
        table = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
        before, after = lines[:table], lines[table:]
        while before and not before[-1].strip():
            before.pop()
        lines = [*before, "", *new, *([""] if after else []), *after]
    else:
        stop = at + 1
        while stop < len(lines) and lines[stop].strip() and not ENTRY.match(lines[stop]):
            stop += 1
        lines[at:stop] = new
    write_text(path, "\n".join(lines) + "\n")
