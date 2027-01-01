"""Approvals, kept in a readable table next to the document."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .textfile import TextFile, write_text
from .versions import short

HEAD = """# Approvals

Spec Desk writes this file. Each row is one person's yes to the exact words of a whole document. When the words
change, the approval stops counting.

| Document | Version | Asked by | Approved by | When |
|---|---|---|---|---|
"""
ROW = re.compile(
    r"^\|\s*(?P<document>[^|]+?)\s*\|\s*(?P<short>[^|]+?)\s*\|\s*(?P<asked_by>[^|]*?)\s*\|\s*(?P<approved_by>[^|]*?)\s*"
    r"\|\s*(?P<at>[^|<]*?)\s*(?:<!--(?P<hidden>.*?)-->)?\s*\|")


@dataclass
class Approval:
    document: str
    version: str
    asked_by: str
    approved_by: str
    at: str
    project: str = ""
    after: dict[str, str] = field(default_factory=dict)  # the versions of the documents this one depends on
    known: bool = True

    def row(self) -> str:
        hidden = [f"version={self.version}", f"project={self.project}"]
        hidden += [f"{name}={version}" for name, version in self.after.items()]
        cells = [self.document, short(self.version), _cell(self.asked_by), _cell(self.approved_by),
                 f"{self.at} <!-- {' '.join(hidden)} -->"]
        return "| " + " | ".join(cells) + " |"


def _cell(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("|", "/").replace("<", "").replace(">", "")).strip()


def read(path: Path) -> list[Approval]:
    if not path.exists():
        return []
    found = []
    for line in TextFile.read(path).lines:
        match = ROW.match(line)
        if not match or match["document"] in ("Document",) or set(match["document"]) <= {"-", ":"}:
            continue
        hidden = dict(part.split("=", 1) for part in (match["hidden"] or "").split() if "=" in part)
        version = hidden.pop("version", "")
        complete = bool(re.fullmatch(r"[0-9a-f]{64}", version)) and version.startswith(match["short"])
        found.append(Approval(
            match["document"], version if complete else match["short"], match["asked_by"], match["approved_by"],
            match["at"], hidden.pop("project", ""), hidden, complete))
    return found


def add(path: Path, approval: Approval) -> None:
    text = TextFile.read(path).text if path.exists() else HEAD
    if not text.endswith("\n"):
        text += "\n"
    if "| Document |" not in text:
        text += "\n" + HEAD.split("\n\n")[-1]
    write_text(path, text + approval.row() + "\n")
