"""The list of requirements of a project, before there is a spec: where each one came from and where it went."""

from __future__ import annotations

import csv
import difflib
import io
import json
import re
from datetime import date

from . import wording
from .agent import AgentUnavailable
from .desk import MOST_QUESTIONS, Desk, new_id
from .document import Document, one_line, words
from .project import PRODUCT_FOLDER, Problem, Project, item_record
from .records import Record
from .secrets_check import find_secret
from .share import TABLE
from .store import now
from .textfile import write_text
from .wording import conflict_between, key_words

REQUIREMENTS = "requirements.md"
FEATURES = "features.md"
HEADS = {
    REQUIREMENTS: "# Requirements\n\nWhat the team wants and has agreed on. Spec Desk keeps this list. Each line is talked through on the "
                  "page.\n\n## The list\n",
    FEATURES: "# Features\n\nEach feature can be built and tested alone. Only the next one becomes a full spec.\n\n## The list\n",
    "changes.md": "# What changes in the existing program\n\nFor each requirement that changes something: today, after, and what must "
                  "stay the same.\n",
}
MOST_LINES = 500
GROUPS = ["kept", "joined with another", "already there", "later", "dropped", "not a requirement", "not sorted yet"]


class NeedsYes(Problem):
    """The app asks before it goes on, for example when a text looks like it holds a password."""


def refuse_secrets(text: str, sure: bool) -> None:
    hint = find_secret(text)
    if hint and not sure:
        raise NeedsYes(f"This looks like it holds a key or a password ({hint}). Nothing was saved or sent. Take it out, or say "
                       "that it is no secret.")


# The tables at the end of the two readable files. They are made from the records, so they can be made again at any time.


def _cell(text: str, most: int = 200) -> str:
    text = one_line(text).replace("|", "\\|").replace("<", "&lt;")
    return text if len(text) <= most else text[: most - 3] + "..."


def _table(name: str, records: dict[str, Record], document: Document) -> str:
    rows = []
    items = [i for i in document.items if i.kind in ("requirement", "feature")]
    if not items:
        return ""
    if name == REQUIREMENTS:
        rows += ["| ID | Original words | From | Example | Feature |", "|---|---|---|---|---|"]
        for item in items:
            record = records.get(item.key, {})
            origins = record.get("origins", [])
            quotes = "; ".join(f"\"{o['text']}\"" for o in origins)
            sources = ", ".join(dict.fromkeys(o["source"] + (f", line {o['line']}" if o.get("line") else "") for o in origins))
            rows.append(f"| {item.id} | {_cell(quotes)} | {_cell(sources)} | {_cell(record.get('example', ''))} | {record.get('feature', '')} |")
    else:
        rows += ["| Order | ID | Requirements | Needs first | State |", "|---|---|---|---|---|"]
        for at, item in enumerate(sorted(items, key=lambda i: records.get(i.key, {}).get("order", 999)), 1):
            record = records.get(item.key, {})
            rows.append(f"| {at} | {item.id} | {', '.join(record.get('requirements', []))} | {', '.join(record.get('needs', [])) or 'nothing'} "
                        f"| {'Started: specs/' + record['started'] if record.get('started') else 'Not started'} |")
    return f"\n{TABLE}\n\n## Where they come from and where they go\n\n" + "\n".join(rows) + "\n"


def with_table(name: str, text: str, records: list[Record]) -> str:
    body = text.split(TABLE)[0].rstrip("\n") + "\n"
    stem = name.removesuffix(".md")
    mine = {r["key"]: r for r in records if r.get("kind") == "item" and r.get("document") == name and r["id"].startswith(stem)}
    return body + _table(name, mine, Document.from_text(name, body))


def rebuild_files(files: dict[str, str]) -> dict[str, str]:
    """After two people's work was joined, make the tables again from the joined records."""
    records = []
    for path, text in files.items():
        if path.startswith("product/desk/"):
            try:
                records.append(json.loads(text))
            except ValueError:
                continue
    for name in (REQUIREMENTS, FEATURES):
        path = f"product/{name}"
        if path in files:
            files[path] = with_table(name, files[path], records)
    return files


class Requirements:
    """The requirements and features of a project, as items of readable files."""

    def __init__(self, desk: Desk):
        self.desk = desk
        self.project: Project = desk.project

    def ready(self, name: str) -> None:
        path = self.project.document_path(PRODUCT_FOLDER, name)
        if not path.exists():
            write_text(path, HEADS[name])
            self.project.forget()
        self.project.start_of(PRODUCT_FOLDER, name)

    def has(self, name: str) -> bool:
        return self.project.has(PRODUCT_FOLDER, name)

    def rebuild(self, name: str) -> None:
        path = self.project.document_path(PRODUCT_FOLDER, name)
        document = self.project.fresh(PRODUCT_FOLDER, name)
        write_text(path, with_table(name, document.text, self.project.records(PRODUCT_FOLDER)))
        self.project.forget()

    def record_of(self, name: str, identity: str) -> Record:
        item = self.item(name, identity)
        found = next((r for r in self.project.records(PRODUCT_FOLDER, "item") if r["document"] == name and r["key"] == item.key), None)
        return found or item_record(item.key, item, name, item.body, item.kind, item.id)

    def item(self, name: str, identity: str):
        item = self.project.document(PRODUCT_FOLDER, name).by_id(identity) if self.has(name) else None
        if not item:
            raise Problem(f"{identity} is not there any more. Load the page again.")
        return item

    def add_item(self, name: str, body: str, *, agreed: dict | None = None, **more) -> str:
        """Add one line with the next number. `agreed` holds the agreement when the words were talked through already."""
        self.ready(name)
        letter, kind = ("R", "requirement") if name == REQUIREMENTS else ("F", "feature")
        document = self.project.fresh(PRODUCT_FOLDER, name)
        items = [i for i in document.items if i.kind == kind]
        taken = [int(i.id.split("-")[1]) for i in items]
        taken += [int(r["item_id"].split("-")[1]) for r in self.project.records(PRODUCT_FOLDER, "item") if r["document"] == name]
        identity = f"{letter}-{max(taken, default=0) + 1:03d}"
        if items:
            at, lines = items[-1].stop, [f"- **{identity}**: {one_line(body)}"]
        else:
            at = next(i.stop for i in document.items if i.kind == "heading" and i.body == "The list")
            lines = ["", f"- **{identity}**: {one_line(body)}"]
        document.insert_after(at, lines)
        document = self.project.write(PRODUCT_FOLDER, name, document)
        item = document.by_id(identity)
        record = item_record(item.key, item, name, "", kind, identity)
        record.update(words=item.body, writer=self.project.me, state="agreed" if agreed else "not agreed",
                      agreements=[agreed] if agreed else [], messages=more.pop("messages", []), **more)
        self.project.save(PRODUCT_FOLDER, record)
        self.rebuild(name)
        self.desk.saved()
        return identity

    def update(self, name: str, identity: str, **more) -> Record:
        record = self.record_of(name, identity)
        record.update(more)
        self.project.save(PRODUCT_FOLDER, record)
        self.rebuild(name)
        self.desk.saved()
        return record

    def all(self) -> list[dict]:
        """Every requirement in the list, with its state and where it came from."""
        if not self.has(REQUIREMENTS):
            return []
        states = {c.key: c.state for c in self.project.changes(PRODUCT_FOLDER, REQUIREMENTS)}
        found = []
        for item in self.project.document(PRODUCT_FOLDER, REQUIREMENTS).items:
            if item.kind == "requirement":
                record = self.record_of(REQUIREMENTS, item.id)
                found.append({"id": item.id, "key": item.key, "words": item.body, "state": states.get(item.key, "agreed"),
                              "example": record["example"], "origins": record.get("origins", []), "feature": record.get("feature", ""),
                              "code": record.get("code"), "everywhere": record.get("everywhere", False), "record": record["id"]})
        return found


def agreement(desk: Desk, text: str, example: str, read_back: str) -> dict:
    return {"id": new_id(), "at": now(), "by": desk.project.me, "words": text, "example": example, "read_back": read_back,
            "agent": desk.project.agent.name}


def read_back(desk: Desk, text: str, example: str) -> dict:
    """What a new session would build from these words, and whether that is what was meant."""
    agent = desk.project.agent
    read = agent.ask("read-back", {"wording": text, "example": example, "word_list": [
        {"word": w["word"], "meaning": w["meaning"]} for w in desk.project.glossary() if w["word"].lower() in text.lower()]})
    verdict = agent.ask("compare-readings", {"wording": text, "example": example, "word_list": [], "conversation": [],
                                             "second_agent": read["would_build"], "guesses": read["guesses"]})
    return {**read, **verdict}


class Lists:
    """A long list: every original line is kept and ends in exactly one group."""

    def __init__(self, desk: Desk, requirements: Requirements):
        self.desk = desk
        self.project = desk.project
        self.requirements = requirements

    # Bringing a list in

    @staticmethod
    def read(text: str, kind: str) -> list[dict]:
        """Every line of a list, unchanged, with the part of it that holds the words."""
        text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
        if kind == "csv":
            rows = list(csv.reader(io.StringIO(text)))
            while rows and not any(cell.strip() for cell in rows[-1]):
                rows.pop()
            head = [cell.strip().lower() for cell in rows[0]] if rows else []
            named = [i for i, cell in enumerate(head) if re.search(r"requirement|description|summary|text|title|wish|story", cell)]
            lines = []
            for number, row in enumerate(rows, 1):
                cells = [row[i] for i in named if i < len(row)] if named and number > 1 else row
                lines.append({"raw": ",".join(row), "text": one_line(". ".join(c.strip().rstrip(".") for c in cells if c.strip())),
                              "none": bool(named) and number == 1})
        else:
            raw = text.split("\n")
            while raw and not raw[-1].strip():
                raw.pop()
            lines = [{"raw": line, "text": re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?", "", line).strip(), "none": False}
                     for line in raw]
        for number, line in enumerate(lines, 1):
            line.update(id=new_id(), number=number)
        return lines

    def bring_in(self, name: str, text: str, kind: str = "text", sure: bool = False, part: int = 0) -> Record:
        name = one_line(name) or "Pasted list"
        refuse_secrets(text, sure)
        lines = self.read(text, kind)
        if not lines:
            raise Problem("There are no lines in this list.")
        if len(lines) > MOST_LINES:
            if not part:
                raise NeedsYes(f"This list has {len(lines)} lines. Spec Desk takes {MOST_LINES} at a time. Bring it in by parts: "
                               f"{-(-len(lines) // MOST_LINES)} parts, one after the other.")
            lines = lines[(part - 1) * MOST_LINES : part * MOST_LINES]
            name = f"{name}, part {part}"
            if not lines:
                raise Problem("There is no such part.")
        with self.project.lock:
            earlier = next((r for r in self.project.records(PRODUCT_FOLDER, "list") if r["name"].lower() == name.lower()), None)
            fresh = [{"id": l["id"], "number": l["number"], "raw": l["raw"], "text": l["text"],
                      "group": "not a requirement" if l["none"] or self._no_requirement(l["text"]) else "not sorted yet",
                      "drafts": [], "sorted": bool(l["none"] or self._no_requirement(l["text"]))} for l in lines]
            if earlier:
                return self._again(earlier, fresh)
            record = {"id": new_id(), "kind": "list", "name": name, "by": self.project.me, "at": now(), "lines": fresh, "pairs": [],
                      "removed": [], "news": None, "answered": 0, "waiting": ""}
            self._save(record)
        return record

    @staticmethod
    def _no_requirement(text: str) -> bool:
        return not text or bool(re.match(r"^(#{1,6}\s|//|<!--|---+$|===+$|\|[-: |]+\|$)", text)) or \
            (text.endswith(":") and len(text.split()) <= 6)

    def _again(self, record: Record, fresh: list[dict]) -> Record:
        """A list that came in before: only new, changed and removed lines are news. Earlier choices stay."""
        old = list(record["lines"])
        news = {"new": [], "changed": [], "removed": []}
        result: list[dict | None] = [None] * len(fresh)
        for at, line in enumerate(fresh):
            same = next((o for o in old if o["raw"] == line["raw"]), None)
            if same:
                old.remove(same)
                result[at] = {**same, "number": line["number"]}
        for at, line in enumerate(fresh):
            if result[at]:
                continue
            near = max(old, key=lambda o: difflib.SequenceMatcher(None, o["text"], line["text"]).ratio(), default=None) if line["text"] else None
            if near and difflib.SequenceMatcher(None, near["text"], line["text"]).ratio() >= 0.6:
                old.remove(near)
                line["was"] = {"raw": near["raw"], "group": near["group"], "drafts": near["drafts"]}
                news["changed"].append(line["id"])
            else:
                news["new"].append(line["id"])
            result[at] = line
        gone = [o for o in old if o["text"]]
        news["removed"] = [o["id"] for o in gone]
        kept = {line["id"] for line in result}
        record.update(lines=result, removed=[*record["removed"], *gone], news=news,
                      pairs=[p for p in record["pairs"] if p["a"]["line"] in kept and p["b"].get("line", p["a"]["line"]) in kept])
        self._save(record)
        return record

    def _save(self, record: Record) -> Record:
        self.project.save(PRODUCT_FOLDER, record)
        self.desk.saved()
        return record

    def get(self, identity: str) -> Record:
        return self.project.record(PRODUCT_FOLDER, identity)

    def all(self) -> list[Record]:
        return self.project.records(PRODUCT_FOLDER, "list")

    # Sorting

    def sort(self, identity: str) -> None:
        """Split and word the lines in small groups. Each group is saved before the next one starts."""
        mark = (PRODUCT_FOLDER, identity)
        self.desk.thinking[mark] = "sorting"

        def work() -> None:
            try:
                while self._sort_some(identity):
                    pass
            finally:
                self.desk.thinking.pop(mark, None)

        self.desk.run(work)

    def _sort_some(self, identity: str, size: int = 20) -> bool:
        record = self.get(identity)
        todo = [line for line in record["lines"] if not line["sorted"]][:size]
        if not todo:
            with self.project.lock:
                record = self.get(identity)
                self._find_pairs(record)
                self._save(record)
            return False
        waiting = ""
        try:
            answer = self.project.agent.ask("sort", {
                "lines": [{"number": line["number"], "text": line["text"]} for line in todo], "word_list": self.project.glossary(),
                "known_requirements": [{"id": r["id"], "text": r["words"]} for r in self.requirements.all()][:200]})
            given = {line["number"]: line for line in answer["lines"]}
        except AgentUnavailable as error:
            given, waiting = {}, str(error)
        with self.project.lock:
            record = self.get(identity)
            by_number = {line["number"]: line for line in record["lines"]}
            for line in todo:
                target = by_number[line["number"]]
                if target["id"] != line["id"] or target["sorted"]:
                    continue
                drafts = [d for d in (one_line(d) for d in given[line["number"]]["requirements"]) if d] if line["number"] in given else None
                if drafts is None:  # the agent said nothing about this line, so its own words are the draft
                    drafts = [line["text"]]
                target["drafts"] = [{"id": f"{target['id']}-{n}", "words": d, "state": "open", "is": ""} for n, d in enumerate(drafts, 1)]
                target["sorted"] = True
                if not drafts:
                    target["group"] = "not a requirement"
            record["waiting"] = f"{waiting} The lines are sorted one by one with their own words." if waiting else ""
            self._save(record)
        return True

    def _find_pairs(self, record: Record) -> None:
        """Lines that say almost the same, or that cannot both be true. Nothing happens to them before somebody chooses."""
        known = {frozenset((p["a"]["draft"], p["b"]["draft"])) for p in record["pairs"]}
        mine = [(line, draft, key_words(draft["words"])) for line in record["lines"] for draft in line["drafts"] if draft["state"] == "open"]
        others = [({"id": "", "number": 0}, {"id": r["id"], "words": r["words"]}, key_words(r["words"])) for r in self.requirements.all()]
        for at, (line, draft, one) in enumerate(mine):
            for other_line, other, two in [*mine[at + 1:], *others]:
                if frozenset((draft["id"], other["id"])) in known:
                    continue
                clash = conflict_between(draft["words"], other["words"])
                shared = len(one & two)
                likeness = shared / max(1, len(one | two))
                near = likeness >= 0.6 or (shared >= 3 and shared >= 0.75 * min(len(one), len(two))) or (
                    likeness >= 0.4 and difflib.SequenceMatcher(None, draft["words"].lower(), other["words"].lower()).ratio() >= 0.8)
                if clash or near:
                    record["pairs"].append({
                        "id": new_id(), "kind": "conflict" if clash else "repeat", "choice": "", "by": "",
                        "a": {"line": line["id"], "number": line["number"], "draft": draft["id"], "words": draft["words"]},
                        "b": {"line": other_line["id"] or line["id"], "number": other_line["number"], "draft": other["id"], "words": other["words"]}})
                    known.add(frozenset((draft["id"], other["id"])))

    @staticmethod
    def _draft(record: Record, identity: str) -> tuple[dict, dict]:
        for line in record["lines"]:
            for draft in line["drafts"]:
                if draft["id"] == identity:
                    return line, draft
        raise Problem("This line is not in the list any more. Load the page again.")

    def _settle_line(self, line: dict) -> None:
        """A line's group follows from what happened to the requirements in it. Each line has exactly one."""
        states = [draft["state"] for draft in line["drafts"]]
        if "open" in states:
            line["group"] = "not sorted yet"
        else:
            for state in ("kept", "joined with another", "already there", "later", "dropped"):
                if state in states:
                    line["group"] = state
                    return

    def choose_pair(self, identity: str, pair_id: str, choice: str) -> Record:
        """For a repeat: join or both. For a conflict: a, b or both."""
        with self.project.lock:
            record = self.get(identity)
            pair = next((p for p in record["pairs"] if p["id"] == pair_id and not p["choice"]), None)
            if not pair or choice not in ("join", "both", "a", "b"):
                raise Problem("This pair is settled already. Load the page again.")
            pair.update(choice=choice, by=self.project.me)
            line, draft = self._draft(record, pair["a"]["draft"])
            in_list = not re.match(r"R-\d+$", pair["b"]["draft"])
            if choice == "join":
                if in_list:
                    other_line, other = self._draft(record, pair["b"]["draft"])
                    other.update(state="joined with another")
                    other["is"] = draft["id"]
                    self._settle_line(other_line)
                else:
                    draft["state"] = "already there"
                    draft["is"] = pair["b"]["draft"]
                    self._add_origin(pair["b"]["draft"], record, line)
            elif choice == "a" and in_list:
                other_line, other = self._draft(record, pair["b"]["draft"])
                other["state"] = "dropped"
                self._settle_line(other_line)
            elif choice == "b":
                draft["state"] = "dropped"
            self._settle_line(line)
            return self._save(record)

    def _add_origin(self, requirement: str, record: Record, line: dict) -> None:
        known = self.requirements.record_of(REQUIREMENTS, requirement).get("origins", [])
        self.requirements.update(REQUIREMENTS, requirement, origins=[*known, self._origin(record, line)])

    @staticmethod
    def _origin(record: Record, line: dict) -> dict:
        return {"id": line["id"], "source": record["name"], "line": line["number"], "text": line["raw"].strip(), "by": record["by"]}

    # One question for many lines

    def questions(self, record: Record) -> dict:
        """Unclear words that several lines share, as one question each. The ones that settle the most lines come first."""
        in_pairs = {p[side]["draft"] for p in record["pairs"] if not p["choice"] for side in ("a", "b")}
        groups: dict[tuple, dict] = {}
        unclear = set()
        for line in record["lines"]:
            for draft in line["drafts"]:
                if draft["state"] != "open" or draft["id"] in in_pairs:
                    continue
                for finding in wording.check_text(draft["words"], draft["id"], f"Line {line['number']}"):
                    if [finding.rule, finding.phrase.lower()] in draft.get("fine", []):
                        continue
                    unclear.add(line["id"])
                    group = groups.setdefault((finding.rule, finding.phrase.lower()), {
                        "id": f"{finding.rule}|{finding.phrase.lower()}", "phrase": finding.phrase, "why": finding.why, "readings": finding.readings,
                        "answers": [{"label": a.label, "why": a.why} for a in finding.answers], "lines": []})
                    group["lines"].append({"draft": draft["id"], "number": line["number"], "words": draft["words"],
                                           "new": [a.wording for a in finding.answers]})
        ordered = sorted(groups.values(), key=lambda g: -len(g["lines"]))
        room = max(0, MOST_QUESTIONS - record["answered"])
        return {"questions": ordered[:room], "later": max(0, len(ordered) - room), "unclear_lines": len(unclear), "answered": record["answered"]}

    def answer(self, identity: str, question: str, choice: int | str, leave_out: list[str] = (), own: str = "") -> Record:
        """One answer for every line that shares the unclear words. Lines that were taken out keep theirs."""
        with self.project.lock:
            record = self.get(identity)
            group = next((g for g in self.questions(record)["questions"] if g["id"] == question), None)
            if not group:
                raise Problem("This question is settled already. Load the page again.")
            rule, phrase = question.split("|", 1)
            for one in group["lines"]:
                if one["draft"] in leave_out:
                    continue
                _, draft = self._draft(record, one["draft"])
                if choice == "fine":
                    draft["fine"] = [*draft.get("fine", []), [rule, phrase]]
                elif choice == "own":
                    if not own.strip():
                        raise Problem("Write the words first.")
                    draft["words"] = re.sub(re.escape(group["phrase"]), lambda _: own.strip(), draft["words"], count=1, flags=re.I)
                    draft["needs_talk"] = True
                else:
                    draft["words"] = one["new"][choice]
            record["answered"] += 1
            return self._save(record)

    def new_sitting(self, identity: str) -> Record:
        with self.project.lock:
            return self._save({**self.get(identity), "answered": 0})

    # Where each line goes

    def clear_drafts(self, record: Record) -> list[dict]:
        """Drafts with nothing open: no pair to choose and no unclear words."""
        in_pairs = {p[side]["draft"] for p in record["pairs"] if not p["choice"] for side in ("a", "b")}
        return [{**draft, "number": line["number"], "raw": line["raw"]} for line in record["lines"] for draft in line["drafts"]
                if draft["state"] == "open" and draft["id"] not in in_pairs and not [
                    f for f in wording.check_text(draft["words"]) if [f.rule, f.phrase.lower()] not in draft.get("fine", [])]]

    def put(self, identity: str, drafts: list[str], where: str) -> Record:
        """Put drafts later or drop them, or take that back."""
        if where not in ("later", "dropped", "open"):
            raise Problem("There is no such place.")
        with self.project.lock:
            record = self.get(identity)
            for one in drafts:
                line, draft = self._draft(record, one)
                if draft["state"] == "kept":
                    raise Problem(f"Line {line['number']} is in the list of requirements already.")
                draft["state"] = where
                self._settle_line(line)
            return self._save(record)

    def keep(self, identity: str, drafts: list[str]) -> Record:
        """Yes to the exact words of these lines. Each one gets its own read-back and goes into the list of requirements."""
        mark = (PRODUCT_FOLDER, identity)
        self.desk.thinking[mark] = "reading back"

        def work() -> None:
            try:
                for one in drafts:
                    self._keep_one(identity, one)
            finally:
                self.desk.thinking.pop(mark, None)

        self.desk.run(work)
        return self.get(identity)

    def _keep_one(self, identity: str, draft_id: str) -> None:
        record = self.get(identity)
        line, draft = self._draft(record, draft_id)
        if draft["state"] != "open":
            return
        shown, waiting, verdict = draft["words"], "", None
        try:
            verdict = read_back(self.desk, shown, "")
        except AgentUnavailable as error:
            waiting = str(error)
        with self.project.lock:
            record = self.get(identity)
            line, draft = self._draft(record, draft_id)
            if draft["words"] != shown or draft["state"] != "open":
                return
            same = verdict is not None and verdict["same"]
            origins = [self._origin(record, line)]
            for other in record["lines"]:
                origins += [self._origin(record, other) for d in other["drafts"] if d["is"] == draft_id]
            talk = []
            if verdict and not same:
                talk = [self.desk._message("readback", self.project.agent.name, verdict["would_build"], differs=verdict["difference"],
                                           question=verdict["question"] or "Which one is right?", suggestions=verdict["suggestions"][:4])]
            example = verdict["example"] if verdict else ""
            requirement = self.requirements.add_item(
                REQUIREMENTS, shown, agreed=agreement(self.desk, shown, example, verdict["would_build"]) if same else None, example=example,
                origins=origins, messages=talk, waiting=waiting, wording=shown,
                turn={"question": talk[0]["question"], "suggestions": talk[0].get("suggestions", []), "ready": False, "still_open": "",
                      "deleted": False} if talk else None)
            draft.update(state="kept")
            draft["is"] = requirement
            self._settle_line(line)
            self._save(record)

    def counts(self, record: Record) -> dict[str, int]:
        """How many lines are in each group. The groups always add up to the number of lines."""
        found = {group: 0 for group in GROUPS}
        for line in record["lines"]:
            found[line["group"]] += 1
        return found

    def view(self, identity: str) -> dict:
        record = self.get(identity)
        return {"id": record["id"], "name": record["name"], "by": record["by"], "at": record["at"], "total": len(record["lines"]),
                "counts": self.counts(record), "pairs": [p for p in record["pairs"] if not p["choice"]],
                "lines": record["lines"], "removed": record["removed"], "news": record["news"], "waiting": record["waiting"],
                "clear": self.clear_drafts(record), "sorted": all(line["sorted"] for line in record["lines"]), **self.questions(record)}


def slug(text: str, most: int = 40) -> str:
    plain = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return plain[:most].rstrip("-") or "feature"


def today() -> str:
    return date.today().isoformat()
