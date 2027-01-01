"""Compare requirements with the code that exists already. The code is only read, never changed."""

from __future__ import annotations

import hashlib
import re

from .agent import AgentUnavailable
from .desk import Desk
from .document import one_line
from .lists import Requirements
from .project import PRODUCT_FOLDER, Problem
from .records import new_id
from .store import now
from .tables import HEADS, REQUIREMENTS
from .textfile import write_text
from .wording import key_words

CHANGES = "changes.md"
SKIP = re.compile(r"(^|/)(specs|product|docs|node_modules|vendor|dist|build|\.specify|\.claude|\.github)/|(^|/)\.|\.(lock|min\.js|svg|png|jpe?g|gif|ico|pdf|zip|"
                  r"csv|map|woff2?|ttf|sqlite|mp4)$|(^|/)(package-lock\.json|LICENSE|GLOSSARY\.md|CLAUDE\.md|README\.md)$", re.I)
TEST = re.compile(r"(^|/)(tests?|spec|__tests__)/|(^|/)test_|[._-](test|spec)\.", re.I)
MOST_FILES, MOST_LINES = 6, 40
PARTS = ("today", "after", "must_stay")


class Codebase:
    def __init__(self, desk: Desk, requirements: Requirements):
        self.desk = desk
        self.project = desk.project
        self.requirements = requirements

    def files(self) -> list[str]:
        """The code files that Git knows, without specs, documents and generated files."""
        names = self.project.git.ask("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
        return [name for name in names if name and not SKIP.search(name)]

    def exists(self) -> bool:
        return bool(self.files())

    def _text(self, name: str) -> list[str] | None:
        path = self.project.folder / name
        try:
            if path.is_symlink() or path.stat().st_size > 300_000:
                return None
            return path.read_text("utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            return None

    def _mark(self, name: str) -> str:
        lines = self._text(name)
        return hashlib.sha256("\n".join(lines or []).encode()).hexdigest()[:16] if lines is not None else ""

    def look(self, requirement: str) -> tuple[list[dict], list[str], list[str]]:
        """The parts of the code that a requirement touches, where the app looked, and what it did not read."""
        wanted = key_words(requirement)
        scored, unread = [], []
        names = self.files()
        for name in names:
            lines = self._text(name)
            if lines is None:
                unread.append(name)
                continue
            path_words = key_words(re.sub(r"[/_.-]", " ", name))
            hits = []
            for number, line in enumerate(lines, 1):
                shared = len(wanted & key_words(re.sub(r"[_./(){}\[\]=:,'\"]", " ", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", line))))
                if shared:
                    hits.append((shared, number))
            score = sum(s * s for s, _ in hits) + 3 * len(wanted & path_words)
            if score:
                scored.append((score, name, lines, hits))
            else:
                unread.append(name)
        scored.sort(key=lambda one: (-one[0], one[1]))
        parts = []
        for _, name, lines, hits in scored[:MOST_FILES]:
            shown: set[int] = set()
            for _, number in sorted(hits, reverse=True):
                if len(shown) >= MOST_LINES:
                    break
                shown |= set(range(max(1, number - 2), min(len(lines), number + 3) + 1))
            parts.append({"file": name, "lines": [{"number": n, "text": lines[n - 1]} for n in sorted(shown)] or
                          [{"number": n, "text": t} for n, t in enumerate(lines[:10], 1)]})
        unread += [name for _, name, _, _ in scored[MOST_FILES:]]
        return parts, [part["file"] for part in parts] or names[:12], sorted(unread)

    def compare(self, identities: list[str]) -> None:
        """Compare some requirements with the code, one after the other."""
        mark = (PRODUCT_FOLDER, "compare")
        self.desk.thinking[mark] = "reading the code"

        def work() -> None:
            try:
                for identity in identities:
                    self._compare_one(identity)
            finally:
                self.desk.thinking.pop(mark, None)

        self.desk.run(work)

    def _ask(self, text: str, correction: str = "") -> dict:
        parts, looked, unread = self.look(f"{text} {correction}")
        try:
            answer = self.project.agent.ask("compare-code", {"requirement": text, "correction_of_today": correction, "parts": parts})
            waiting = ""
        except AgentUnavailable as error:
            answer = {"result": "can't tell", "reason": "No agent has looked at it yet.", "places": [], "today": "", "after": "", "must_stay": [], "unexplained": ""}
            waiting = str(error)
        places = []
        for place in answer["places"]:
            lines = self._text(place["file"]) if place["file"] in looked else None
            if not lines or not 1 <= place["line"] <= len(lines) or place["text"].strip() != lines[place["line"] - 1].strip() or not place["text"].strip():
                continue  # the agent named a place that does not exist, so it does not count
            places.append({"file": place["file"], "line": place["line"], "text": lines[place["line"] - 1].strip(), "mark": self._mark(place["file"])})
        result, reason = answer["result"], answer["reason"]
        if result not in ("new", "can't tell") and not places:
            result, reason = "can't tell", "The agent named no place in the code that exists."
        return {"result": result, "reason": reason, "places": places, "looked_in": looked, "not_read": unread[:200], "not_read_count": len(unread),
                "at": now(), "today": answer["today"], "after": answer["after"], "must_stay": [s for s in answer["must_stay"] if s.strip()][:6],
                "unexplained": answer["unexplained"] if places else "", "odd": "", "waiting": waiting, "confirmed": [],
                "tested": any(TEST.search(name) for name in self.files())}

    def _compare_one(self, identity: str) -> None:
        item = self.requirements.item(REQUIREMENTS, identity)
        found = self._ask(item.body)
        with self.project.lock:
            if self.requirements.item(REQUIREMENTS, identity).body != item.body:
                return
            self.requirements.update(REQUIREMENTS, identity, code=found)
            if found["result"] in ("changes something", "conflicts"):
                self._write_changes(identity, item.body, found)

    def _write_changes(self, identity: str, text: str, found: dict) -> None:
        """Put today, after and must stay into a readable file, where each line can be talked through."""
        path = self.project.document_path(PRODUCT_FOLDER, CHANGES)
        if not path.exists():
            write_text(path, HEADS[CHANGES])
            self.project.forget()
        self.project.start_of(PRODUCT_FOLDER, CHANGES)
        document = self.project.fresh(PRODUCT_FOLDER, CHANGES)
        lines = [f"## {identity}", "", f"{text}", "", f"- Today: {one_line(found['today'] or found['reason'])}", f"- After: {one_line(found['after'] or text)}",
                 *[f"- Must stay the same: {one_line(stay)}" for stay in found["must_stay"]]]
        source = document.source
        start = next((i for i, line in enumerate(source.lines) if line.strip() == f"## {identity}"), None)
        if start is None:
            source.replace(len(source.lines), len(source.lines), ["", *lines])
        else:
            stop = next((i for i in range(start + 1, len(source.lines)) if source.lines[i].startswith("## ")), len(source.lines))
            source.replace(start, stop, [*lines, ""] if stop < len(source.lines) else lines)
        source.write(path)
        self.project.forget()
        # These words came from the comparison. The owner confirms each part, and a change of them is talked through.
        record = self.project.start_of(PRODUCT_FOLDER, CHANGES)
        kept = {one["id"]: one for one in record["items"]}
        for item in self.project.document(PRODUCT_FOLDER, CHANGES).items:
            if item.spoken:
                kept[f"{identity}-{item.key}"] = {"id": f"{identity}-{item.key}", "kind": item.kind, "item_id": item.id, "text": item.body}
        record["items"] = [one for one in kept.values() if any(one["text"] == i.body for i in self.project.document(PRODUCT_FOLDER, CHANGES).items)]
        self.project.save(PRODUCT_FOLDER, record)
        self.desk.saved()

    def view(self, identity: str) -> dict:
        """One result, with "check again" when the code it relied on has changed."""
        record = self.requirements.record_of(REQUIREMENTS, identity)
        code = record.get("code")
        if not code:
            return {"id": identity, "code": None, "parts": []}
        again = any(self._mark(place["file"]) != place["mark"] for place in code["places"])
        parts = []
        if self.requirements.has(CHANGES):
            document = self.project.document(PRODUCT_FOLDER, CHANGES)
            states = {c.key: c.state for c in self.project.changes(PRODUCT_FOLDER, CHANGES)}
            inside = False
            for item in document.items:
                if item.kind == "heading":
                    inside = item.body == identity
                elif inside and item.prefix.startswith("- "):
                    label, _, text = item.body.partition(": ")
                    parts.append({"key": item.key, "label": label, "text": text, "body": item.body, "state": states.get(item.key, ""),
                                  "confirmed": item.body in code["confirmed"]})
        return {"id": identity, "code": {**code, "check_again": again}, "parts": parts if code["result"] in ("changes something", "conflicts") else []}

    def confirm(self, identity: str, body: str) -> None:
        """Yes to one part: today, after, or one thing that must stay the same."""
        with self.project.lock:
            record = self.requirements.record_of(REQUIREMENTS, identity)
            if not any(part["body"] == body and part["state"] != "not agreed" for part in self.view(identity)["parts"]):
                raise Problem("This part is being talked through. Finish that first.")
            code = {**record["code"], "confirmed": list(dict.fromkeys([*record["code"]["confirmed"], body]))}
            self.requirements.update(REQUIREMENTS, identity, code=code)

    def correct(self, identity: str, key: str, old: str, new: str) -> dict:
        """Change one part. It is talked through, and a correction of today is compared with the code as well."""
        label = old.partition(": ")[0]
        body = new if new.startswith(f"{label}: ") else f"{label}: {new}"
        self.desk.edit(PRODUCT_FOLDER, CHANGES, key, old, body)
        found = {}
        if label == "Today":
            item = self.requirements.item(REQUIREMENTS, identity)
            answer = self._ask(item.body, new)
            found = {"places": answer["places"], "reason": answer["reason"], "result": answer["result"]}
            self.requirements.update(REQUIREMENTS, identity, code={
                **self.requirements.record_of(REQUIREMENTS, identity)["code"], "correction": {"id": new_id(), "text": new, **found}})
        return found

    def settle_odd(self, identity: str, choice: str) -> None:
        """Behavior that nobody asked for: keep it, change it, or treat it as a mistake."""
        if choice not in ("keep", "change", "mistake"):
            raise Problem("Choose keep, change or mistake.")
        with self.project.lock:
            record = self.requirements.record_of(REQUIREMENTS, identity)
            code = {**record["code"], "odd": choice}
            self.requirements.update(REQUIREMENTS, identity, code=code)
            if choice == "keep" and code["unexplained"]:
                document = self.project.fresh(PRODUCT_FOLDER, CHANGES)
                start = next((i for i, line in enumerate(document.source.lines) if line.strip() == f"## {identity}"), None)
                if start is not None:
                    stop = next((i for i in range(start + 1, len(document.source.lines)) if document.source.lines[i].startswith("## ")), len(document.source.lines))
                    while not document.source.lines[stop - 1].strip():
                        stop -= 1
                    text = f"Must stay the same: {one_line(code['unexplained'])}"
                    document.insert_after(stop, [f"- {text}"])
                    self.project.write(PRODUCT_FOLDER, CHANGES, document)
                    record = self.project.start_of(PRODUCT_FOLDER, CHANGES)
                    record["items"].append({"id": new_id(), "kind": "text", "item_id": "", "text": text})
                    self.project.save(PRODUCT_FOLDER, record)
        self.confirm(identity, f"Must stay the same: {one_line(code['unexplained'])}") if choice == "keep" and code["unexplained"] else None

    def stays(self, identities: list[str]) -> list[dict]:
        """Every confirmed "must stay the same" of these requirements."""
        found = []
        for identity in identities:
            view = self.view(identity)
            if view["code"]:
                found += [{"text": part["text"], "tested": view["code"]["tested"]} for part in view["parts"] if part["label"].startswith("Must stay")]
        return found


