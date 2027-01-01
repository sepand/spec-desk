"""What a person can do with the documents of a project: change, talk through, answer, ask, approve.

Everything that decides something lives here and is called by the page with the name of the person. The MCP
server never gets this class, so an agent has nothing to call.
"""

from __future__ import annotations

import re
import threading
import uuid
from typing import Callable

from . import approvals, glossary, wording
from .agent import AgentUnavailable
from .approvals import Approval
from .demo_agent import VAGUE
from .document import Item, one_line, words
from .project import AFTER, NAMES, PRODUCT_FOLDER, Change, Problem, Project, item_record
from .records import Record, short_id
from .store import now
from .versions import short, version_of

MOST_QUESTIONS = 5
MOST_TERMS = 3


def new_id() -> str:
    return uuid.uuid4().hex[:10]


def in_background(work: Callable[[], None]) -> None:
    threading.Thread(target=work, daemon=True).start()


def at_once(work: Callable[[], None]) -> None:
    work()


class Desk:
    def __init__(self, project: Project, run: Callable[[Callable[[], None]], None] = in_background,
                 saved: Callable[[], None] = lambda: None):
        self.project = project
        self.run = run
        self.saved = saved  # called after each save, so that the change is shared soon
        self.thinking: dict[tuple[str, str], str] = {}

    # Small helpers

    def _record_for(self, feature: str, name: str, key: str) -> tuple[Record, Change | None]:
        """The record of an item, or a new one that is not saved yet."""
        change = next((c for c in self.project.changes(feature, name) if c.key == key), None)
        if change and change.record:
            return change.record, change
        item = self.project.document(feature, name).find(key)
        if change:
            return item_record(key, item, name, change.before, change.kind, change.item_id), change
        if not item:
            raise Problem("This line is not there any more. Somebody may have changed it. Load the page again.")
        for record in self.project.records(feature, "item"):
            if record["document"] == name and record["key"] == key and record["item_kind"] == item.kind and \
                    words(item.body) in {words(record["words"]), words(record["first"]), words(record["before"])}:
                return record, None
        return item_record(key, item, name, item.body, item.kind, item.id), None

    @staticmethod
    def _message(role: str, who: str, text: str, **more) -> dict:
        return {"id": new_id(), "at": now(), "role": role, "who": who, "text": text,
                **{name: value for name, value in more.items() if value}}

    def _save(self, feature: str, record: Record) -> Record:
        self.project.save(feature, record)
        self.saved()
        return record

    def _item_with(self, feature: str, name: str, key: str, old: str):
        """The fresh document and the item, only when it still has the words that the person saw."""
        document = self.project.fresh(feature, name)
        item = document.find(key)
        if not item or words(item.body) != words(old):
            item = next((i for i in document.items if i.spoken and words(i.body) == words(old)), None)
        if not item:
            raise Problem("Somebody changed this line while you were writing. Nothing was saved. Copy your words, "
                          "load the page again, and look at the new line first.")
        return document, item

    # Changing a line

    def edit(self, feature: str, name: str, key: str, old: str, new: str, *, accepted_from: str = "",
             talk: bool = True, assumed: str = "") -> Record:
        """Save new words for one item. Typed words open a conversation. Accepted words get a read-back."""
        with self.project.lock:
            self.project.start_of(feature, name)
            document, item = self._item_with(feature, name, key, old)
            record, change = self._record_for(feature, name, item.key)
            new = new.replace("\r\n", "\n").strip()
            if words(new) == words(item.body):
                return record
            settled = not change or change.state in ("agreed", "same")
            if settled:
                record.update(before=item.body, asked=0)
            after = document.source.lines[item.start - 1] if item.start else ""
            edit = {"id": new_id(), "at": now(), "by": self.project.me, "from": item.body, "to": new, "after": after,
                    "line": document.source.lines[item.start : item.stop]}
            start = item.start
            document.change(item, new)
            document = self.project.write(feature, name, document)
            now_item = next((i for i in document.items if i.start == start), None) if new else None
            record["edits"] = [*record["edits"], edit]
            record.update(words=now_item.body if now_item else "", writer=self.project.me, state="not agreed", wording="",
                          example="", turn=None, waiting="", question_to="", assumed=assumed)
            if now_item:
                record["key"] = now_item.key
            if record["messages"] and talk and not accepted_from:
                record["messages"].append(self._message("note", self.project.me, f"Changed the line to: {new or '(deleted)'}"))
            if self._was_settled(feature, name, record, new):
                record["state"] = "agreed" if any(words(a["words"]) == words(new) for a in record["agreements"]) else ""
                return self._save(feature, record)
            self._save(feature, record)
        if accepted_from:
            with self.project.lock:
                record["messages"].append(self._message("note", self.project.me, f"Accepted these words. They came from: {accepted_from}"))
                record.update(wording=record["words"], example=record["example"])
                self._save(feature, record)
            self._start(feature, record["id"], "reading back", self._read_back)
        elif talk:
            self._start(feature, record["id"], "thinking", self._next_turn)
        return record

    def _was_settled(self, feature: str, name: str, record: Record, new: str) -> bool:
        started = {words(one["text"]) for one in self.project.start_of(feature, name)["items"]}
        return bool(new) and (words(new) in started and words(new) == words(record["first"])
                              or any(words(a["words"]) == words(new) for a in record["agreements"]))

    def add(self, feature: str, name: str, kind: str, text: str, near: str = "") -> Record:
        """Add a requirement, a scenario or a task. It is talked through like a changed line."""
        with self.project.lock:
            self.project.start_of(feature, name)
            document = self.project.fresh(feature, name)
            same = [item for item in document.items if item.kind == kind and (not near or item.parent == near)]
            if not same:
                raise Problem("There is no place for this in the document yet. Add the first one in the file.")
            last = same[-1]
            if kind in ("requirement", "task"):
                numbers = [int(re.search(r"\d+", i.id).group()) for i in document.items if i.kind == kind]
                width = len(re.search(r"\d+", last.id).group())
                number = f"{max(numbers) + 1:0{width}d}"
                line = f"- **FR-{number}**: {one_line(text)}" if kind == "requirement" else f"- [ ] T{number} {one_line(text)}"
            else:
                count = re.match(r"\s*(\d+)", last.prefix)
                line = f"{int(count.group(1)) + 1}. {one_line(text)}" if count else f"- {one_line(text)}"
            at = last.stop
            document.insert_after(at, [line])
            document = self.project.write(feature, name, document)
            item = next(i for i in document.items if i.start == at)
            record = item_record(item.key, item, name, "", item.kind, item.id)
            record.update(words=item.body, writer=self.project.me, state="not agreed",
                          edits=[{"id": new_id(), "at": now(), "by": self.project.me, "from": "", "to": item.body, "after": "", "line": []}])
            self._save(feature, record)
        self._start(feature, record["id"], "thinking", self._next_turn)
        return record

    def undo(self, feature: str, identity: str) -> Record:
        """Put back the words from before the last edit. No other line changes."""
        with self.project.lock:
            record = self.project.record(feature, identity)
            if not record["edits"]:
                raise Problem("There is nothing to undo for this line.")
            last = record["edits"][-1]
            name = record["document"]
            document = self.project.fresh(feature, name)
            item = next((i for i in document.items if i.spoken and words(i.body) == words(record["words"])
                         and i.kind == record["item_kind"]), None) if record["words"] else None
            if record["words"] and not item:
                raise Problem("The line was changed somewhere else after your edit, so it was not undone.")
            if item:
                if last["from"]:
                    document.source.replace(item.start, item.stop, last["line"])
                else:
                    document.change(item, "")
            else:
                lines = document.source.lines
                at = next((i + 1 for i, line in enumerate(lines) if line == last["after"]), len(lines)) if last["after"].strip() else None
                if at is None:
                    near = document.end_of_section("Functional Requirements") or len(lines)
                    at = near
                document.source.replace(at, at, last["line"])
            document.source.write(self.project.document_path(feature, name))
            self.project.forget()
            document = self.project.document(feature, name)
            record["edits"].pop()
            if not last["from"] and not record["agreements"]:
                self.project.drop(feature, record)
                self.project.forget()
                self.saved()
                return {**record, "state": ""}
            found = next((i for i in document.items if words(i.body) == words(last["from"]) and i.kind == record["item_kind"]), None)
            record.update(words=last["from"], wording="", example="", turn=None, waiting="", question_to="", assumed="",
                          key=found.key if found else record["key"])
            if any(words(a["words"]) == words(last["from"]) for a in record["agreements"]):
                record["state"] = "agreed"
            elif words(last["from"]) == words(record["first"]):
                record["state"] = ""
            else:
                record["state"] = "not agreed"
            record["messages"].append(self._message("note", self.project.me, "Put the earlier words back."))
            return self._save(feature, record)

    def tick(self, feature: str, key: str, done: bool) -> None:
        """Tick a task or take the tick off. This changes no words, so the approval still counts."""
        with self.project.lock:
            document = self.project.fresh(feature, "tasks.md")
            item = document.find(key)
            if not item or item.kind != "task":
                raise Problem("This task is not there any more. Load the page again.")
            line = document.source.lines[item.start]
            document.source.replace(item.start, item.start + 1, [re.sub(r"\[[ xX]\]", "[x]" if done else "[ ]", line, count=1)])
            self.project.write(feature, "tasks.md", document)
            self.saved()

    # The conversation

    def _start(self, feature: str, identity: str, doing: str, step: Callable[[str, str], None]) -> None:
        mark = (feature, identity)
        self.thinking[mark] = doing

        def work() -> None:
            try:
                step(feature, identity)
            except AgentUnavailable as error:
                with self.project.lock:
                    record = self.project.record(feature, identity)
                    record["waiting"] = str(error)
                    self._save(feature, record)
            except Problem:
                pass  # the line is gone, so there is nothing left to talk about
            finally:
                self.thinking.pop(mark, None)

        self.run(work)

    def open_talk(self, feature: str, name: str, key: str) -> Record:
        """Start or go on with the conversation about a line, also when it was changed outside the app."""
        with self.project.lock:
            record, change = self._record_for(feature, name, key)
            if not change:
                raise Problem("This line has not changed, so there is nothing to talk through.")
            if record["state"] == "" or words(record["words"]) != words(change.words):
                who = self.project.writer(feature, name, change.item, None)
                record.update(words=change.words, state="not agreed", writer=who, turn=None, wording="", example="",
                              asked=0, before=change.before)
                record["messages"].append(self._message("note", who, "Changed this line outside Spec Desk."))
                self._save(feature, record)
            elif record["messages"] and record["turn"] and not record["waiting"]:
                return record
        if (feature, record["id"]) not in self.thinking and record["state"] == "not agreed":
            self._start(feature, record["id"], "thinking", self._next_turn)
        return record

    def try_again(self, feature: str, identity: str) -> Record:
        record = self.project.record(feature, identity)
        if (feature, identity) in self.thinking:
            return record
        checking = bool(record["wording"]) and record.get("agreeing")
        self._start(feature, identity, "reading back" if checking else "thinking", self._read_back if checking else self._next_turn)
        return record

    def _context(self, feature: str, record: Record) -> dict:
        project, name = self.project, record["document"]
        document = project.document(feature, name)
        about = {}
        others = [{"id": i.id, "text": i.body} for i in document.items
                  if i.kind in ("requirement", "task", "plan") and i.key != record["key"]][:80]
        if name in ("plan.md", "tasks.md") and project.has(feature, "spec.md"):
            spec = project.document(feature, "spec.md")
            requirements = [i for i in spec.items if i.kind == "requirement"]
            others = [{"id": i.id, "text": i.body} for i in requirements][:80]
            mine = wording.key_words(record["words"] or record["before"])
            named = [i.id for i in requirements if i.id in (record["words"] or record["before"])]
            near = max(requirements, key=lambda i: len(mine & wording.key_words(i.body)), default=None)
            about = {"serves": ", ".join(named) or (f"{near.id} ({near.body})" if near and mine & wording.key_words(near.body) else ""),
                     "approved_spec": project.state(feature, "spec.md") == "approved"}
        return {"project": project.title(feature), "document": name, "item": record["item_id"], "kind": record["item_kind"],
                "before": record["before"], "after": record["words"], "deleted": not record["words"],
                "other_requirements": others, "word_list": project.glossary(), **about}

    def _next_turn(self, feature: str, identity: str) -> None:
        record = self.project.record(feature, identity)
        said = [{"role": "agent" if m["role"] in ("agent", "readback") else "person", "who": m["who"],
                 "text": " ".join(filter(None, [m["text"], m.get("question", "")]))} for m in self._this_round(record)
                if m["role"] != "note"]
        points = [{"wording": record["wording"] or record["words"], "example": record["example"]}] if said else []
        answer = self.project.agent.ask("talk", {
            **self._context(feature, record), "conversation": said, "points": points, "questions_asked": record["asked"],
            "accepted_words": record.get("accepted_words", [])})
        with self.project.lock:
            now_record = self.project.record(feature, identity)
            if words(now_record["words"]) != words(record["words"]) or len(now_record["messages"]) != len(record["messages"]):
                record = now_record
                if record["state"] == "not agreed" and not record["turn"]:
                    return self._next_turn(feature, identity)  # the words changed while the agent was thinking
                return None
            self._take_turn(feature, now_record, answer, first=not said)
        return None

    @staticmethod
    def _this_round(record: Record) -> list[dict]:
        """The messages since the last agreement."""
        last = max((i for i, m in enumerate(record["messages"]) if m.get("agreed")), default=-1)
        return record["messages"][last + 1:]

    def _take_turn(self, feature: str, record: Record, answer: dict, first: bool) -> None:
        name = self.project.agent.name
        record["waiting"] = ""
        if answer["same"] and first and record["before"] and record["words"]:
            record.update(state="same", turn=None, wording=record["words"])
            record["messages"].append(self._message("agent", name, "Same meaning: I would build the same thing as before.", agreed=True))
            self._save(feature, record)
            return
        point = answer["points"][0] if answer["points"] else {"wording": record["wording"] or record["words"], "example": ""}
        new_wording = one_line(point["wording"]) if record["item_kind"] != "plan" else point["wording"].strip()
        terms = answer["terms"][: MOST_TERMS - len(record.get("offered", []))]
        allowed = {t.lower() for t in record.get("accepted_words", [])}
        earlier = (record["wording"] or record["words"]).lower()
        sneaked = next((t["word"] for t in answer["terms"] if t["word"].lower() not in allowed
                        and t["word"].lower() in new_wording.lower() and t["word"].lower() not in earlier), "")
        if sneaked:  # an expert word came in without a yes, so the wording stays as it was
            new_wording = record["wording"] or record["words"]
        record["offered"] = [*record.get("offered", []), *[t["word"] for t in terms]]
        question, suggestions = answer["question"].strip(), [s for s in answer["suggestions"] if s.strip()][:4]
        stopped = bool(question) and record["asked"] >= MOST_QUESTIONS
        left = question if stopped else ""
        if stopped:
            question, suggestions = "", []
        if question:
            record["asked"] += 1
        clash = answer["contradiction"]
        record["messages"].append(self._message(
            "agent", name, answer["understood"], example=answer["example"], differs=answer["differs"],
            leaves_out=answer["leaves_out"], serves=answer["serves"], fits=answer["fits"],
            contradiction=clash if clash["earlier"] and clash["now"] else None, terms=terms, question=question,
            suggestions=suggestions, still_open=left))
        record.update(was=record["wording"] or record["words"], wording=new_wording,
                      example=(point["example"] or answer["example"]).strip(),
                      turn={"question": question, "suggestions": suggestions, "ready": not question, "still_open": left,
                            "deleted": not new_wording})
        self._save(feature, record)

    def say(self, feature: str, identity: str, text: str) -> Record:
        """An answer in any words. An "ok" to a question with two choices is not a choice."""
        text = text.strip()
        if not text:
            raise Problem("Write an answer first. Any words will do.")
        with self.project.lock:
            record = self.project.record(feature, identity)
            me = self.project.me
            record["messages"].append(self._message("person", me, text))
            if record["question_to"] == me:
                record.update(question_to="", asked_by="")
            turn = record["turn"] or {}
            if VAGUE.match(text) and len(turn.get("suggestions", [])) > 1:
                record["messages"].append(self._message(
                    "agent", "Spec Desk", "That does not tell me which one you mean, so nothing is settled yet.",
                    question=turn["question"], suggestions=turn["suggestions"]))
                return self._save(feature, record)
            record.update(state="not agreed", agreeing=False)
            self._save(feature, record)
            if record["question_to"]:
                return record
        self._start(feature, identity, "thinking", self._next_turn)
        return record

    def use_word(self, feature: str, identity: str, word: str) -> Record:
        """Yes to an expert word. It goes into the word list and may be used in the wording from now on."""
        with self.project.lock:
            record = self.project.record(feature, identity)
            term = next((t for m in record["messages"] for t in m.get("terms", []) if t["word"] == word), None)
            if not term:
                raise Problem("This word was not offered in the conversation.")
            record["accepted_words"] = list(dict.fromkeys([*record.get("accepted_words", []), word]))
            glossary.put(self.project.folder / "GLOSSARY.md", word, term["meaning"], [term["instead_of"]] if term.get("instead_of") else [])
            self._save(feature, record)
        return self.say(feature, identity, f'Yes, use the word "{word}".')

    def agree(self, feature: str, identity: str, agreed_wording: str, agreed_example: str) -> Record:
        """Yes to the exact final wording and example. A new session then reads only those words."""
        with self.project.lock:
            record = self.project.record(feature, identity)
            if record["question_to"]:
                raise Problem(f"This line waits for an answer from {record['question_to']}.")
            if not record["turn"]:
                raise Problem("There is no final wording yet.")
            if record["turn"]["question"]:
                raise Problem("There is still a question open. Answer it first, so that the final words are clear.")
            if words(record["wording"]) != words(agreed_wording) or words(record["example"]) != words(agreed_example):
                raise Problem("The wording changed while you were reading. Nothing was agreed. Read the new words first.")
            name = record["document"]
            record["messages"].append(self._message("person", self.project.me, "I agree to these exact words."))
            if not record["wording"]:  # a deletion
                record["agreements"].append(self._agreement(record, "Nothing is built for this any more."))
                record.update(state="agreed", turn=None)
                record["messages"][-1]["agreed"] = True
                return self._save(feature, record)
            if words(record["wording"]) != words(record["words"]):
                before = record["words"]
                if before:
                    document, item = self._item_with(feature, name, record["key"], before)
                    line, start = document.source.lines[item.start : item.stop], item.start
                    document.change(item, record["wording"])
                    after = document.source.lines[start - 1] if start else ""
                else:
                    raise Problem("The line was deleted. Undo the deletion first, then change it.")
                document = self.project.write(feature, name, document)
                item = next(i for i in document.items if i.start == start)
                record["edits"].append({"id": new_id(), "at": now(), "by": self.project.me, "from": before, "to": item.body,
                                        "after": after, "line": line})
                record.update(words=item.body, key=item.key, wording=item.body)
            record.update(agreeing=True, writer=record["writer"] or self.project.me, agreeing_by=self.project.me)
            self._save(feature, record)
        self._start(feature, identity, "reading back", self._read_back)
        return record

    def _agreement(self, record: Record, read_back: str) -> dict:
        return {"id": new_id(), "at": now(), "by": record.get("agreeing_by") or self.project.me, "words": record["words"],
                "example": record["example"], "read_back": read_back, "agent": self.project.agent.name}

    def _read_back(self, feature: str, identity: str) -> None:
        """A new session that saw nothing of the conversation says what it would build from the agreed words."""
        record = self.project.record(feature, identity)
        with self.project.lock:
            record["agreeing"] = True
            record.setdefault("agreeing_by", self.project.me)
            self._save(feature, record)
        seen = {"wording": record["words"], "example": record["example"],
                "word_list": [{"word": w["word"], "meaning": w["meaning"]} for w in self.project.glossary()
                              if re.search(rf"\b{re.escape(w['word'])}\b", record["words"], re.I)]}
        read = self.project.agent.ask("read-back", seen)
        talk = [{"who": m["who"], "text": m["text"]} for m in self._this_round(record) if m["role"] != "note"]
        verdict = self.project.agent.ask("compare-readings", {**seen, "conversation": talk, "second_agent": read["would_build"],
                                                              "guesses": read["guesses"]})
        with self.project.lock:
            record = self.project.record(feature, identity)
            if words(record["words"]) != words(seen["wording"]):
                return
            record.update(waiting="", agreeing=False)
            if verdict["same"]:
                if not record["example"]:
                    record["example"] = read["example"]
                record["agreements"].append(self._agreement(record, read["would_build"]))
                record["messages"].append(self._message("readback", self.project.agent.name, read["would_build"], agreed=True))
                record.update(state="agreed", turn=None, wording=record["words"])
            else:
                record["messages"].append(self._message(
                    "readback", self.project.agent.name, read["would_build"], differs=verdict["difference"],
                    question=verdict["question"] or "Which one is right?", suggestions=verdict["suggestions"][:4]))
                record.update(state="not agreed", wording=record["words"], turn={
                    "question": verdict["question"] or "Which one is right?", "suggestions": verdict["suggestions"][:4],
                    "ready": False, "still_open": "", "deleted": False})
            self._save(feature, record)

    def keep_words(self, feature: str, identity: str, example: str) -> Record:
        """Keep words that the agent reads differently. An example is kept with the line, and the read-back runs again."""
        if not example.strip():
            raise Problem("Give one example first, so that the next reader knows what you mean.")
        with self.project.lock:
            record = self.project.record(feature, identity)
            if not record["words"]:
                raise Problem("This line was deleted.")
            record["messages"].append(self._message("person", self.project.me, f"I keep these words. Example: {example.strip()}"))
            record.update(example=example.strip(), wording=record["words"], agreeing=True, agreeing_by=self.project.me,
                          turn={"question": "", "suggestions": [], "ready": True, "still_open": "", "deleted": False})
            self._save(feature, record)
        self._start(feature, identity, "reading back", self._read_back)
        return record

    # Teammates in a conversation

    def ask_teammate(self, feature: str, identity: str, to: str, text: str) -> Record:
        with self.project.lock:
            if to == self.project.me or to not in self.project.people.seen():
                raise Problem("Choose somebody else from the team.")
            record = self.project.record(feature, identity)
            question = text.strip() or (record["turn"] or {}).get("question", "") or "What do you think this line means?"
            record["messages"].append(self._message("person", self.project.me, question, to=to))
            record.update(question_to=to, asked_by=self.project.me, state="not agreed")
            return self._save(feature, record)

    def read_differently(self, feature: str, name: str, key: str, text: str) -> Record:
        """A teammate reads an agreed line in another way. The line is open again, and its writer is asked."""
        if not text.strip():
            raise Problem("Say how you read it, in any words.")
        with self.project.lock:
            self.project.start_of(feature, name)
            record, change = self._record_for(feature, name, key)
            item = self.project.document(feature, name).find(key)
            writer = record["writer"] or self.project.writer(feature, name, item)
            record.update(state="not agreed", words=item.body, writer=writer, asked=0, turn=None, wording=item.body)
            record["messages"].append(self._message("person", self.project.me, f"I read this differently: {text.strip()}"))
            self._save(feature, record)
        self._start(feature, record["id"], "thinking", self._next_turn)
        return record

    # Questions about unclear wording

    def findings(self, feature: str, name: str = "spec.md") -> list[wording.Finding]:
        """Open questions: what the wording check and the agent found, without what was settled."""
        if name != "spec.md" or not self.project.has(feature, name):
            return []
        document = self.project.document(feature, name)
        found = wording.check_document(document, self.project.glossary())
        for record in self.project.records(feature, "findings"):
            for one in record["items"]:
                item = document.by_id(one["item_id"])
                if item and words(item.body) == one["line"] and one["phrase"] in item.body:
                    answers = [wording.Answer(**a) for a in one["answers"]]
                    finding = wording.Finding(item.key, item.id, one["rule"], one["phrase"], one["why"], one["readings"], answers,
                                              found_by=record["agent"], weight=one.get("weight", 1)).finish(item.body)
                    if not any(f.item == finding.item and (f.phrase.lower() in finding.phrase.lower() or finding.phrase.lower() in f.phrase.lower())
                               for f in found):
                        found.append(finding)
        fine: set[tuple] = set()
        talking = set()
        for record in self.project.records(feature, "item"):
            fine |= {(one["rule"], one["phrase"].lower(), one["words"]) for one in record["fine"]}
        for change in self.project.changes(feature, name):
            if change.state == "not agreed" and change.record:
                talking.add(change.key)
        return [f for f in found if f.item not in talking and
                (f.rule, f.phrase.lower(), words(document.find(f.item).body)) not in fine]

    def look_closer(self, feature: str) -> int:
        """Let the agent look for what the fixed rules cannot see. Findings that do not quote the document are dropped."""
        document = self.project.document(feature, "spec.md")
        requirements = [i for i in document.items if i.kind == "requirement"]
        known = [{"id": f.item_id, "words": f.phrase} for f in self.findings(feature)]
        answer = self.project.agent.ask("check", {
            "requirements": [{"id": i.id, "text": i.body} for i in requirements], "word_list": self.project.glossary(), "known": known})
        kept = []
        for one in answer["findings"]:
            item = document.by_id(one["id"])
            if not item or not one["words"].strip() or one["words"] not in item.body or len(one["readings"]) < 2 or len(one["answers"]) < 2:
                continue
            kept.append({"item_id": item.id, "line": words(item.body), "rule": one["rule"], "phrase": one["words"], "why": one["why"],
                         "readings": one["readings"][:3], "answers": one["answers"][:4]})
        with self.project.lock:
            self._save(feature, {"id": "spec", "kind": "findings", "agent": self.project.agent.name, "items": kept})
        return len(kept)

    def _sitting(self, feature: str) -> dict:
        return self.project.store.get(f"sitting:{self.project.path}:{feature}", {"answered": 0, "decided": []})

    def questions(self, feature: str) -> dict:
        """At most 5 questions in one sitting, and how many are left after those."""
        found, sitting = self.findings(feature), self._sitting(feature)
        room = max(0, MOST_QUESTIONS - sitting["answered"])
        return {"questions": [f.as_dict() for f in found[:room]], "total": len(found), "later": max(0, len(found) - room),
                "answered": sitting["answered"], "decided": sitting["decided"]}

    def new_sitting(self, feature: str) -> None:
        self.project.store.put(f"sitting:{self.project.path}:{feature}", {"answered": 0, "decided": []})

    def _others(self, feature: str, finding: wording.Finding, choice: int) -> list[dict]:
        """Every other place with the same unclear words, with the words it would get."""
        document = self.project.document(feature, "spec.md")
        if finding.rule == "conflict" and finding.others:
            item = document.find(finding.others[0])
            return [{"key": item.key, "id": item.id, "old": item.body, "new": finding.others[1]}] if choice == 0 and item else []
        found = []
        for other in self.findings(feature):
            if other.id != finding.id and other.rule == finding.rule and other.phrase.lower() == finding.phrase.lower() and \
                    other.rule not in ("no scenario", "conflict") and choice < len(other.answers):
                item = document.find(other.item)
                found.append({"key": other.item, "id": other.item_id, "old": item.body, "new": other.answers[choice].wording})
        return found

    def preview(self, feature: str, finding_id: str, choice: int | str, own: str = "") -> dict:
        """What would change, before anything is saved."""
        finding = next((f for f in self.findings(feature) if f.id == finding_id), None)
        if not finding:
            raise Problem("This question is settled already, or the line changed. Load the page again.")
        item = self.project.document(feature, "spec.md").find(finding.item)
        index = finding.suggested if choice == "not sure" else choice
        question = f'What does "{finding.phrase}" mean in {finding.item_id}?' if finding.rule not in ("no scenario", "conflict", "missing actor") \
            else one_line(finding.why)
        if choice == "fine":
            return {"old": item.body, "new": item.body, "others": [], "adds": [], "question": question, "answer": "It is fine as it is."}
        if choice == "own":
            return {"old": item.body, "new": own.strip(), "others": [], "question": question, "answer": one_line(own),
                    "adds": ["The question and your answer go into Clarifications.", "Then the agent talks your wording through with you."]}
        answer = finding.answers[index]
        adds = ["The question and the answer go into Clarifications."]
        if choice == "not sure":
            adds.append("The answer is listed under Assumptions, and again when somebody approves.")
        if finding.rule == "no scenario" and index == 0:
            adds.append("A new scenario is added, and the agent talks its words through with you.")
        return {"old": item.body, "new": answer.wording, "others": self._others(feature, finding, index), "adds": adds,
                "question": question, "answer": answer.label + (" (assumed, not confirmed yet)" if choice == "not sure" else "")}

    def answer(self, feature: str, finding_id: str, choice: int | str, own: str = "", others: list[str] = ()) -> dict:
        """Save an answer: the new wording, the places that were ticked, and the line under Clarifications."""
        with self.project.lock:
            finding = next((f for f in self.findings(feature) if f.id == finding_id), None)
            shown = self.preview(feature, finding_id, choice, own)
            if choice == "fine":
                record, _ = self._record_for(feature, "spec.md", finding.item)
                record["fine"].append({"id": new_id(), "rule": finding.rule, "phrase": finding.phrase, "words": words(shown["old"]),
                                       "by": self.project.me, "at": now()})
                record["words"] = record["words"] or shown["old"]
                self._save(feature, record)
            elif choice == "own":
                if not own.strip():
                    raise Problem("Write your own wording first.")
                self.edit(feature, "spec.md", finding.item, shown["old"], own)
            elif finding.rule == "no scenario" and (choice == "not sure" or choice == 0):
                self._scenario_for(feature, finding)
            else:
                source = f'the question about "{finding.phrase}"'
                assumed = shown["answer"] if choice == "not sure" else ""
                for place in shown["others"]:
                    if place["key"] in others:
                        self.edit(feature, "spec.md", place["key"], place["old"], place["new"], accepted_from=source)
                self.edit(feature, "spec.md", finding.item, shown["old"], shown["new"],
                          accepted_from=source if shown["new"] else "", assumed=assumed)
            if choice != "fine":
                self._clarify(feature, shown["question"], shown["answer"])
            if choice == "not sure":
                self._assume(feature, f'{finding.item_id}: "{finding.phrase}" means: {finding.answers[finding.suggested].label}. Assumed, not confirmed yet.')
            sitting = self._sitting(feature)
            sitting["answered"] += 1
            sitting["decided"].append({"item": finding.item_id, "question": shown["question"], "answer": shown["answer"],
                                       "new": shown["new"]})
            self.project.store.put(f"sitting:{self.project.path}:{feature}", sitting)
            self.project.log(feature, "answered a question", f"{finding.item_id}: {shown['answer']}")
            self.saved()
        return self.questions(feature)

    def _scenario_for(self, feature: str, finding: wording.Finding) -> None:
        document = self.project.document(feature, "spec.md")
        item = document.find(finding.item)
        mine = wording.key_words(item.body)
        stories = {i.parent for i in document.items if i.kind == "scenario"}
        if not stories:
            raise Problem("This spec has no scenarios yet. Add the first one to the file, then come back.")
        best = max(sorted(stories), key=lambda s: sum(len(mine & wording.key_words(i.body)) for i in document.items if i.parent == s))
        fact = re.sub(r"^The system MUST (NOT )?", lambda m: "the system does " + ("not " if m.group(1) else ""), item.body.rstrip("."))
        fact = re.sub(r"\bMUST (NOT )?be able to\b", lambda m: "cannot" if m.group(1) else "can", fact)
        fact = re.sub(r"\bMUST NOT\b", "does not", fact).replace(" MUST ", " ")
        self.add(feature, "spec.md", "scenario", f"**Given** the normal case of {item.id}, **When** somebody tries it, **Then** {fact}.", best)

    def _clarify(self, feature: str, question: str, answer: str) -> None:
        """Write the question and the answer where Spec Kit keeps them."""
        document = self.project.fresh(feature, "spec.md")
        today = now()[:10]
        line = f"- Q: {one_line(question)} \u2192 A: {one_line(answer)}"
        lines = document.source.lines
        section = next((i for i, text in enumerate(lines) if re.match(r"^##\s+Clarifications\s*$", text)), None)
        if section is None:
            at = next((i.start for i in document.items if i.kind == "heading" and i.level == 2), len(lines))
            document.insert_after(at, ["## Clarifications", "", f"### Session {today}", "", line, ""])
        else:
            stop = next((i for i in range(section + 1, len(lines)) if re.match(r"^##\s", lines[i])), len(lines))
            session = next((i for i in range(section + 1, stop) if lines[i].strip() == f"### Session {today}"), None)
            at = stop if session is None else next((i for i in range(session + 1, stop) if lines[i].startswith("#")), stop)
            while at > section + 1 and not lines[at - 1].strip():
                at -= 1
            document.insert_after(at, [line] if session is not None else ["", f"### Session {today}", "", line])
        self.project.write(feature, "spec.md", document)

    def _assume(self, feature: str, text: str) -> None:
        document = self.project.fresh(feature, "spec.md")
        at = document.end_of_section("Assumptions")
        new = [f"- {text}"]
        if at is None:
            at = len(document.source.lines)
            new = ["", "## Assumptions", "", *new]
        elif document.items and any(i.kind == "heading" and i.stop == at for i in document.items):
            new = ["", *new]
        document.insert_after(at, new)
        document = self.project.write(feature, "spec.md", document)
        item = next((i for i in document.items if words(i.body) == words(text)), None)
        if item:  # the person chose these words, so the line itself needs no conversation
            record = item_record(item.key, item, "spec.md", "", item.kind, "")
            record.update(state="same", writer=self.project.me)
            self._save(feature, record)

    # The word list

    def word_uses(self, word: str) -> list[dict]:
        """Every item that uses a word, in all features."""
        found = []
        for feature in [*self.project.features(), PRODUCT_FOLDER]:
            for name in self.project.names_in(feature):
                if self.project.has(feature, name):
                    for item in self.project.document(feature, name).items:
                        if item.spoken and re.search(rf"\b{re.escape(word)}s?\b", item.body, re.I):
                            found.append({"feature": feature, "document": name, "key": item.key, "id": item.id, "text": item.body})
        return found

    def change_word(self, word: str, meaning: str) -> int:
        """Change what a word means. Every item that uses it has to be talked through again."""
        if not word.strip() or not meaning.strip():
            raise Problem("A word needs a meaning in one plain sentence.")
        with self.project.lock:
            old = next((w for w in self.project.glossary() if w["word"].lower() == word.lower()), None)
            if old and old["meaning"] == meaning.strip():
                return 0
            uses = self.word_uses(word) if old else []
            glossary.put(self.project.folder / "GLOSSARY.md", word.strip(), one_line(meaning))
            for use in uses:
                self.project.start_of(use["feature"], use["document"])
                record, _ = self._record_for(use["feature"], use["document"], use["key"])
                if not record["writer"]:
                    item = self.project.document(use["feature"], use["document"]).find(use["key"])
                    record["writer"] = self.project.writer(use["feature"], use["document"], item)
                record.update(state="not agreed", words=use["text"], turn=None, asked=0, wording="")
                record["messages"].append(self._message("note", self.project.me, f'The word "{word}" now means: {meaning}'))
                self.project.save(use["feature"], record)
            self.saved()
        return len(uses)

    # Two versions of one line

    def clashes(self, feature: str) -> list[Record]:
        return [r for r in self.project.records(feature, "clash") if r["state"] == "open"]

    def choose(self, feature: str, identity: str, choice: int | str, own: str = "") -> None:
        """Choose one of two versions of a line, or write a third one."""
        with self.project.lock:
            record = self.project.record(feature, identity)
            if record["state"] != "open":
                raise Problem("Somebody has chosen already. Load the page again.")
            name, base = record["document"], record["base"].split("\n")
            document = self.project.fresh(feature, name)
            lines = document.source.lines
            at = next((i for i in range(len(lines) - len(base) + 1) if lines[i : i + len(base)] == base), None)
            if at is None:
                raise Problem("The line changed again in the meantime. Nothing was saved. Load the page again.")
            chosen = own.strip() if choice == "own" else record["versions"][choice]["text"]
            item = next((i for i in document.items if i.start <= at < i.stop), None)
            if not item or len(base) != item.stop - item.start or not chosen.startswith(item.prefix) and choice != "own":
                document.source.replace(at, at + len(base), chosen.split("\n") if chosen else [])
                self.project.write(feature, name, document)
            else:
                body = chosen if choice == "own" else chosen[len(item.prefix):]
                by = "your own words" if choice == "own" else f"the version of {record['versions'][choice]['by']}"
                if words(body) != words(item.body):
                    self.edit(feature, name, item.key, item.body, body, accepted_from="" if choice == "own" else by)
            record.update(state="settled", chosen=chosen, chosen_by=self.project.me, chosen_at=now())
            self._save(feature, record)

    # Suggestions from an agent

    def suggestions(self, feature: str) -> list[dict]:
        found = []
        for record in self.project.records(feature, "suggestion"):
            if record["state"] == "open":
                document = self.project.document(feature, record["document"])
                item = next((i for i in document.items if i.spoken and words(i.body) == words(record["old"])), None)
                found.append({**record, "older_words": item is None, "now": (document.find(record["key"]) or item or Item("", "", "", "", "", 0, 0)).body})
        return found

    def settle_suggestion(self, feature: str, identity: str, accept: bool) -> None:
        with self.project.lock:
            record = self.project.record(feature, identity)
            if record["kind"] != "suggestion" or record["state"] != "open":
                raise Problem("This suggestion is settled already.")
            if accept:
                self.edit(feature, record["document"], record["key"], record["old"], record["new"],
                          accepted_from=f"a suggestion from {record['agent']}")
            record.update(state="accepted" if accept else "declined", settled_by=self.project.me, settled_at=now())
            self._save(feature, record)

    # Asking for approval and approving

    def in_the_way(self, feature: str, name: str) -> list[dict]:
        """Everything that has to be settled before this document can be approved, with who it waits on."""
        project, found = self.project, []
        if not project.has(feature, name):
            return [{"text": f"There is no {name} yet.", "who": "", "view": "read"}]
        for change in project.changes(feature, name):
            if change.state == "not agreed":
                who = (change.record or {}).get("question_to") or project.writer(feature, name, change.item, change.record)
                label = change.item_id or one_line(change.words or change.before)[:50]
                found.append({"text": f"{label} is not agreed yet", "who": who, "view": "read", "key": change.key,
                              "document": name, "kind": "edit"})
        open_questions = self.findings(feature, name)
        if open_questions:
            document = project.document(feature, name)
            who = sorted({project.writer(feature, name, document.find(f.item)) for f in open_questions})
            count = len(open_questions)
            found.append({"text": f"{count} unclear requirement{'s' if count > 1 else ''} to settle", "who": ", ".join(who),
                          "view": "questions", "kind": "questions"})
        for clash in self.clashes(feature):
            if clash["document"] == name:
                found.append({"text": "A line has two versions", "who": project.starter(feature), "view": "read", "kind": "clash"})
        for difference in self._jira_open(feature) if name == "spec.md" else []:
            found.append({"text": f"Jira says something else: {difference['label']}", "who": project.starter(feature),
                          "view": "jira", "kind": "jira"})
        for other in AFTER[name]:
            if project.has(feature, other) and project.state(feature, other) != "approved":
                found.append({"text": f"The {NAMES[other]} needs its approval first", "who": "", "view": "approve", "kind": "order",
                              "document": other})
                break
        return found

    def _jira_open(self, feature: str) -> list[dict]:
        from .jirasync import open_differences

        return open_differences(self.project, feature)

    def request_of(self, feature: str, name: str) -> Record | None:
        """An open request, only while the words are the ones that the request was made for."""
        for record in self.project.records(feature, "request"):
            if record["document"] == name and record["state"] == "open" and record["version"] == self.project.version(feature, name):
                return record
        return None

    def ask_for_approval(self, feature: str, name: str) -> Record:
        with self.project.lock:
            self._must_write()
            if self.in_the_way(feature, name):
                raise Problem("Something is still in the way, so nobody was asked. Settle what the page lists first.")
            if self.project.state(feature, name) == "approved":
                raise Problem("These words are approved already.")
            return self._save(feature, {"id": NAMES[name], "kind": "request", "document": name, "state": "open",
                                        "version": self.project.version(feature, name), "asked_by": self.project.me, "asked_at": now()})

    def take_back(self, feature: str, name: str) -> None:
        with self.project.lock:
            record = self.request_of(feature, name)
            if not record or record["asked_by"] != self.project.me:
                raise Problem("Only the person who asked can take the request back.")
            self._save(feature, {**record, "state": "taken back"})

    def _must_write(self) -> None:
        if self.project.share.status.state == "read-only" or not self.project.people.about()["can_write"]:
            raise Problem("You can read this project, but GitHub does not let you write to it. Nothing was saved.")

    def may_approve(self, feature: str, name: str) -> tuple[bool, str]:
        """Whether this person can approve now, and why not."""
        if not self.project.has(feature, name):
            return False, "There is nothing to approve yet."
        if self.project.state(feature, name) == "approved":
            return False, "These words are approved."
        if self.in_the_way(feature, name):
            return False, "Something is still in the way."
        if self.project.people.alone():
            return True, ""
        request = self.request_of(feature, name)
        if not request:
            return False, "Nobody has asked for an approval of these words yet."
        if request["asked_by"] == self.project.me:
            return False, "You asked, so somebody else has to say yes."
        return True, ""

    def approve(self, feature: str, name: str, version: str) -> Approval:
        """One person's yes to exactly the words that were on the page."""
        with self.project.lock:
            self._must_write()
            current = version_of(self.project.fresh(feature, name).text)
            if current != version:
                raise Problem("The words changed while you were reading. Nothing was approved. Read the new words first.")
            allowed, why = self.may_approve(feature, name)
            if not allowed:
                raise Problem(f"Nothing was approved. {why}")
            request = self.request_of(feature, name)
            approval = Approval(
                name, current, request["asked_by"] if request else self.project.me, self.project.me, now(), self.project.identity,
                {other: self.project.version(feature, other) for other in AFTER[name] if self.project.has(feature, other)})
            approvals.add(self.project.feature_folder(feature) / "approvals.md", approval)
            if request:
                self.project.save(feature, {**request, "state": "approved", "approved_by": self.project.me})
            self.saved()
        return approval

    def to_read_before(self, feature: str, name: str) -> dict:
        """What the person who approves should look at: everything the first time, then only what changed."""
        document = self.project.document(feature, name)
        rows = [a for a in self.project.approvals(feature) if a.document == name and a.known]
        old: dict[str, str] = {}
        if rows:
            from .document import Document

            text = self.project.approved_text(feature, rows[-1])
            old = {item.key: item.body for item in Document.from_text(name, text).items if item.spoken} if text else {}
        items = [i for i in document.items if i.spoken]
        known = {words(text) for text in old.values()}
        changed = [{"key": i.key, "id": i.id, "kind": i.kind, "new": i.body, "old": old.get(i.key, "")} for i in items
                   if words(i.body) not in known]
        here = {i.key for i in items}
        present = {words(i.body) for i in items}
        gone = [{"key": k, "id": "", "kind": "", "new": "", "old": t} for k, t in old.items() if k not in here and words(t) not in present]
        listed = self.project.changes(feature, name)
        return {"first_time": not old, "changed": changed + gone if old else [],
                "same_meaning": [{"id": c.item_id, "before": c.before, "words": c.words} for c in listed if c.state == "same" and c.before],
                "assumed": [{"id": c.item_id, "text": c.words} for c in listed if c.record and c.record.get("assumed")]}

    def check_approval(self, feature: str, index: int) -> dict:
        """Compare a past approval with the words that are there now."""
        rows = self.project.approvals(feature)
        if not 0 <= index < len(rows):
            raise Problem("This approval is not in the list any more.")
        row = rows[index]
        text = self.project.approved_text(feature, row) if row.known else ""
        elsewhere = not row.known or row.project not in ("", self.project.identity)
        return {"document": row.document, "version": short(row.version), "approved_by": row.approved_by, "at": row.at,
                "matches": self.project.counts(feature, row), "elsewhere": elsewhere, "text": text,
                "now": self.project.document(feature, row.document).text if self.project.has(feature, row.document) else ""}

    # History

    def history(self, feature: str) -> list[dict]:
        """Everything that was decided, the newest first, with the time and who did it."""
        found = []

        def add(at: str, who: str, what: str, detail: str = "", kind: str = "") -> None:
            found.append({"at": at, "who": who, "what": what, "detail": detail, "kind": kind})

        for index, row in enumerate(self.project.approvals(feature)):
            add(row.at, row.approved_by, f"approved the {NAMES.get(row.document, row.document)}",
                f"Version {short(row.version)}, asked by {row.asked_by}", f"approval:{index}")
        for record in self.project.records(feature):
            label = record.get("item_id") or one_line(record.get("words", "") or record.get("before", ""))[:50]
            if record["kind"] == "item":
                for edit in record["edits"]:
                    add(edit["at"], edit["by"], f"changed {label}" if edit["to"] else f"deleted {label}",
                        f"{one_line(edit['from'])} \u2192 {one_line(edit['to']) or 'nothing'}", "edit")
                for agreed in record["agreements"]:
                    add(agreed["at"], agreed["by"], f"agreed on {label}", one_line(agreed["words"]), "agreed")
                for fine in record["fine"]:
                    add(fine["at"], fine["by"], f"kept \"{fine['phrase']}\" in {label}", "It is fine as it is.", "answer")
            elif record["kind"] == "suggestion":
                add(record["at"], f"{record['agent']} of {record['by']}", f"suggested a change to {record['item_id'] or 'a line'}", record["reason"], "suggestion")
                if record["state"] in ("accepted", "declined"):
                    add(record["settled_at"], record["settled_by"], f"{record['state']} a suggestion for {record['item_id'] or 'a line'}", record["new"], "suggestion")
            elif record["kind"] == "clash" and record["state"] == "settled":
                add(record["chosen_at"], record["chosen_by"], "chose between two versions of a line", record["chosen"], "clash")
            elif record["kind"] == "request":
                add(record["asked_at"], record["asked_by"], f"asked for approval of the {NAMES[record['document']]}", "", "request")
        for one in self.project.store.logged(self.project.path, feature):
            add(one["at"], one["who"], one["what"], one["detail"], "log")
        from .jirasync import written

        for one in written(self.project, feature):
            add(one["at"], one["by"], one["what"], one.get("detail", ""), "jira")
        return sorted(found, key=lambda one: one["at"], reverse=True)
