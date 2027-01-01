"""Turn a Spec Kit document into items that a person can read, and change one item without touching the rest."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from pathlib import Path

from .textfile import TextFile

DOCUMENTS = ("spec.md", "plan.md", "tasks.md")
PRODUCT = ("requirements.md", "features.md", "brief.md", "changes.md")

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
STORY = re.compile(r"^(#{2,4}\s+User Story (\d+)\s*[-:\u2013\u2014]\s*)(.*)$", re.I)
BULLET = re.compile(r"^(\s*(?:[-*+]|\d+[.)])\s+)(.*)$")
TASK = re.compile(r"^(\s*[-*]\s+\[([ xX])\]\s+(T\d+[a-z]?)\s+)(.*)$")
NAMED = re.compile(r"^(\s*[-*]\s+\*\*((?:FR|SC|NFR|R|F)-\d+[a-z]?)\*\*\s*:\s*)(.*)$")
FENCE = re.compile(r"^\s*(```+|~~~+)")
REFERENCE = re.compile(r"\b(?:(?:FR|SC|NFR|R|F)-\d+[a-z]?|US\d+(?:-S\d+)?|T\d{3,}[a-z]?|User Story \d+)\b")
META = re.compile(r"^\*\*(Feature Branch|Created|Status|Input|Branch|Date|Spec)\*\*\s*:", re.I)
INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\U000e0000-\U000e007f]")

#: Kinds whose words an agent later builds from. A change to one of them is talked through.
SPOKEN = {"story", "scenario", "requirement", "success", "edge", "entity", "assumption", "plan", "task", "text",
          "feature"}


@dataclass
class Item:
    """One story, scenario, requirement, plan part, task or other piece of a document."""

    key: str
    kind: str
    id: str
    prefix: str
    body: str
    start: int
    stop: int
    section: str = ""
    parent: str = ""
    done: bool | None = None
    level: int = 0
    refs: list[str] = field(default_factory=list)

    @property
    def spoken(self) -> bool:
        return self.kind in SPOKEN


def words(text: str) -> str:
    """The words of an item for comparing: no difference for spaces at the end, line breaks or a tick."""
    text = re.sub(r"[ \t]+(?=\n|$)", "", text.replace("\r\n", "\n")).strip()
    return re.sub(r"\s*\n\s*", "\n", text)


def one_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class Document:
    """A document on disk, read into items. Lines that belong to no item are kept as they are."""

    def __init__(self, name: str, source: TextFile):
        self.name = name
        self.source = source
        self.items: list[Item] = []
        self._read()

    @classmethod
    def load(cls, path: Path) -> "Document":
        return cls(path.name, TextFile.read(path))

    @classmethod
    def from_text(cls, name: str, text: str) -> "Document":
        return cls(name, TextFile(text))

    @property
    def text(self) -> str:
        return self.source.text

    @property
    def title(self) -> str:
        for item in self.items:
            if item.kind == "heading" and item.level == 1:
                return re.sub(r"^(Feature Specification|Implementation Plan|Tasks)\s*:\s*", "", item.body)
        return ""

    def find(self, key: str) -> Item | None:
        return next((item for item in self.items if item.key == key), None)

    def by_id(self, identity: str) -> Item | None:
        match = re.match(r"User Story (\d+)$", identity)
        wanted = f"US{match.group(1)}" if match else identity
        return next((item for item in self.items if item.id == wanted), None)

    # Reading

    def _read(self) -> None:
        lines = self.source.lines
        place = {"section": "", "parent": "", "scenario": 0, "edge": 0, "part": 0, "piece": 0, "other": 0}
        used: dict[str, int] = {}
        at = 0
        while at < len(lines):
            if not lines[at].strip():
                at += 1
                continue
            stop = self._end_of_block(at)
            item = self._item(at, stop, place)
            count = used.get(item.key, 0) + 1
            used[item.key] = count
            if count > 1:
                item.key = f"{item.key}-{count}"
            item.refs = [ref for ref in dict.fromkeys(REFERENCE.findall(item.body)) if ref != item.id]
            self.items.append(item)
            at = stop

    def _end_of_block(self, at: int) -> int:
        lines = self.source.lines
        line = lines[at]
        stop = at + 1
        fence = FENCE.match(line)
        if fence:
            mark = fence.group(1)
            while stop < len(lines) and not lines[stop].strip().startswith(mark):
                stop += 1
            return min(stop + 1, len(lines))
        if line.lstrip().startswith("<!--"):
            while "-->" not in lines[stop - 1] and stop < len(lines):
                stop += 1
            return stop
        if HEADING.match(line) or re.match(r"^\s*([-*_])(\s*\1){2,}\s*$", line):
            return stop
        if line.lstrip().startswith("|"):
            while stop < len(lines) and lines[stop].lstrip().startswith("|"):
                stop += 1
            return stop
        bullet = BULLET.match(line)
        indent = len(line) - len(line.lstrip())
        while stop < len(lines) and lines[stop].strip():
            following = lines[stop]
            if HEADING.match(following) or FENCE.match(following) or following.lstrip().startswith("<!--"):
                break
            if bullet and BULLET.match(following) and len(following) - len(following.lstrip()) <= indent:
                break
            if not bullet and (BULLET.match(following) or following.lstrip().startswith("|")):
                break
            stop += 1
        return stop

    def _item(self, at: int, stop: int, place: dict) -> Item:
        lines = self.source.lines
        first, rest = lines[at], lines[at + 1 : stop]
        whole = "\n".join(lines[at:stop])

        def make(kind: str, identity: str, prefix: str, body: str, key: str = "", **more) -> Item:
            body = "\n".join([body, *rest])
            key = key or re.sub(r"[^a-z0-9]+", "-", identity.lower()).strip("-")
            return Item(key, kind, identity, prefix, body, at, stop, place["section"], place["parent"], **more)

        story = STORY.match(first)
        if story:
            place.update(section="User stories", parent=f"US{story.group(2)}", scenario=0)
            return make("story", place["parent"], story.group(1), story.group(3), level=3)
        heading = HEADING.match(first)
        if heading:
            level, title = len(heading.group(1)), heading.group(2)
            if level <= 2 or not (place["section"].startswith("User") and re.match(r"Edge Cases", title, re.I)):
                if level <= 2:
                    place["section"] = re.sub(r"\s*\*\(.*?\)\*", "", title)
            if re.match(r"Edge Cases", title, re.I):
                place["section"] = "Edge Cases"
            if level <= 3:
                place["parent"] = ""
            place["part"] += 1
            place["piece"] = 0
            if self.name == "tasks.md" and level == 2:
                place["parent"] = title
            return make("heading", "", first[: first.index(title)] if title else first, title,
                        key=f"heading-{place['part']}", level=level)
        if first.lstrip().startswith("<!--"):
            return make("hidden", "", "", first, key=self._other(place))
        if FENCE.match(first) or first.lstrip().startswith("|") or re.match(r"^\s*([-*_])(\s*\1){2,}\s*$", first):
            kind = "rule" if re.match(r"^\s*([-*_])(\s*\1){2,}\s*$", first) else (
                "table" if first.lstrip().startswith("|") else "code")
            if self.name == "plan.md" and kind != "rule":
                return self._plan_piece(make, first, place, kind)
            return make(kind, "", "", first, key=self._other(place))
        task = TASK.match(first)
        if task:
            return make("task", task.group(3), task.group(1), task.group(4), done=task.group(2) != " ")
        named = NAMED.match(first)
        if named:
            start = named.group(2).split("-")[0]
            kind = {"SC": "success", "F": "feature"}.get(start, "requirement")
            return make(kind, named.group(2), named.group(1), named.group(3))
        if META.match(first):
            return make("about", "", "", first, key=self._other(place))
        bullet = BULLET.match(first)
        if self.name == "plan.md":
            return self._plan_piece(make, first, place, "plan")
        if bullet and place["parent"].startswith("US") and re.search(r"\*\*(Given|When|Then)\*\*|\bGiven\b", whole):
            place["scenario"] += 1
            return make("scenario", f"{place['parent']}-S{place['scenario']}", bullet.group(1), bullet.group(2))
        section = place["section"].lower()
        if section.startswith("clarifications"):
            return make("clarification", "", bullet.group(1) if bullet else "", bullet.group(2) if bullet else first,
                        key=self._other(place))
        if bullet and section.startswith("edge"):
            place["edge"] += 1
            return make("edge", f"EC-{place['edge']}", bullet.group(1), bullet.group(2))
        if bullet and "assumption" in section:
            return make("assumption", "", bullet.group(1), bullet.group(2), key=self._other(place, "assumption"))
        if bullet and re.match(r"\*\*[^*]+\*\*\s*:", bullet.group(2)) and "requirement" in section:
            return make("entity", "", bullet.group(1), bullet.group(2), key=self._other(place, "entity"))
        prefix, body = (bullet.group(1), bullet.group(2)) if bullet else ("", first)
        if re.match(r"^\*\*[^*]+\*\*:?\s*$", body) and stop == at + 1:
            return make("label", "", prefix, body, key=self._other(place))
        return make("text", "", prefix, body, key=self._other(place))

    def _plan_piece(self, make, first: str, place: dict, kind: str) -> Item:
        place["piece"] += 1
        bullet = BULLET.match(first) if kind == "plan" else None
        prefix, body = (bullet.group(1), bullet.group(2)) if bullet else ("", first)
        return make("plan", f"P{place['part']}.{place['piece']}", prefix, body)

    @staticmethod
    def _other(place: dict, name: str = "text") -> str:
        place["other"] += 1
        return f"{name}-{place['other']}"

    # Changing

    def change(self, item: Item, new_body: str) -> None:
        """Put new words in the place of one item. An empty text takes the item out."""
        new_body = new_body.replace("\r\n", "\n").strip("\n")
        if new_body.strip():
            new_lines = (item.prefix + new_body).split("\n")
            if BULLET.match(item.prefix + "x") or item.kind == "task":
                # A new paragraph inside a list item would end the item, so it stays one block.
                new_lines = [line for i, line in enumerate(new_lines) if i == 0 or line.strip()]
                for i in range(1, len(new_lines)):
                    if not new_lines[i].startswith((" ", "\t")):
                        new_lines[i] = "  " + new_lines[i]
        else:
            new_lines = []
        self.source.replace(item.start, item.stop, new_lines)
        self.items = []
        self._read()

    def insert_after(self, line: int, new_lines: list[str]) -> None:
        self.source.replace(line, line, new_lines)
        self.items = []
        self._read()

    def end_of_section(self, title: str) -> int | None:
        """The line after the last words of a section with this title, or None when there is no such section."""
        inside, last = False, None
        for item in self.items:
            if item.kind == "heading" and item.level <= 2:
                inside = item.body.lower().startswith(title.lower())
                if inside:
                    last = item.stop
            elif inside:
                last = item.stop
        return last


def closest(item_kind: str, text: str, items: list[Item], floor: float = 0.6) -> Item | None:
    """The item of the same kind with the most similar words, for items that have no lasting ID."""
    best, best_ratio = None, floor
    for item in items:
        if item.kind != item_kind:
            continue
        ratio = difflib.SequenceMatcher(None, words(text), words(item.body), autojunk=False).ratio()
        if ratio > best_ratio:
            best, best_ratio = item, ratio
    return best
