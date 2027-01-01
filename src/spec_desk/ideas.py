"""From rough words to clear requirements, as a conversation. An idea is private until its writer shares it."""

from __future__ import annotations

import re

from . import glossary
from .agent import AgentUnavailable
from .demo_agent import VAGUE
from .desk import MOST_QUESTIONS, Desk
from .document import one_line
from .lists import Requirements, agreement, read_back, refuse_secrets, slug
from .project import Problem
from .records import new_id
from .sources import check_source
from .store import now
from .tables import REQUIREMENTS
from .textfile import write_text

YES = re.compile(r"^\W*(yes|yep|right|correct|exactly|that'?s (it|right))\b", re.I)


class Ideas:
    def __init__(self, desk: Desk, requirements: Requirements, look_up=check_source):
        self.desk = desk
        self.project = desk.project
        self.store = desk.project.store
        self.requirements = requirements
        self.look_up = look_up

    def all(self) -> list[dict]:
        return self.store.ideas(self.project.path)

    def get(self, identity: str) -> dict:
        idea = self.store.idea(identity)
        if not idea:
            raise Problem("This idea is not there any more.")
        return idea

    def _save(self, idea: dict) -> dict:
        self.store.save_idea(self.project.path, idea)
        return idea

    def start(self, text: str, sure: bool = False) -> dict:
        """Keep the exact words, then let the agent say what it understood."""
        if not text.strip():
            raise Problem("Write something first. Any words will do.")
        refuse_secrets(text, sure)
        idea = {"id": new_id(), "text": text, "by": self.project.me, "at": now(), "text_now": text, "messages": [], "points": [], "directions": [],
                "question": "", "suggestions": [], "asked": 0, "ready": False, "waiting": "", "better": None, "added": []}
        self._save(idea)
        self._think(idea["id"])
        return idea

    def remove(self, identity: str) -> None:
        self.store.remove_idea(identity)

    def _run(self, identity: str, doing: str, step) -> None:
        mark = ("idea", identity)
        self.desk.thinking[mark] = doing

        def work() -> None:
            try:
                step(identity)
            except AgentUnavailable as error:
                with self.project.lock:
                    idea = self.get(identity)
                    idea["waiting"] = str(error)
                    self._save(idea)
            finally:
                self.desk.thinking.pop(mark, None)

        self.desk.run(work)

    def _think(self, identity: str, about: int | None = None) -> None:
        self._run(identity, "thinking", lambda i: self._turn(i, about))

    def try_again(self, identity: str) -> None:
        self._think(identity)

    def _turn(self, identity: str, about: int | None) -> None:
        idea = self.get(identity)
        shape = ("quote", "wording", "example", "state", "changed", "odd_word")
        answer = self.project.agent.ask("idea", {
            "project": self.project.name, "idea": idea["text_now"], "about": about, "word_list": self.project.glossary(), "glossary": self.project.glossary(),
            "directions": idea["directions"], "questions_asked": idea["asked"],
            "points": [{name: p[name] for name in shape} for p in idea["points"]],
            "conversation": [{"role": m["role"], "who": m["who"], "text": " ".join(filter(None, [m["text"], m.get("question", "")]))}
                             for m in idea["messages"]]})
        with self.project.lock:
            idea = self.get(identity)
            old, points = idea["points"], []
            for at, new in enumerate(answer["points"]):
                before = old[at] if at < len(old) and (old[at]["quote"] == new["quote"] or len(old) == len(answer["points"])) else \
                    next((p for p in old if p["quote"] == new["quote"]), None)
                if before and before["confirmed"] and at != about:
                    points.append({**before, "changed": False})  # a confirmed point stays as it is
                    continue
                point = {"id": before["id"] if before else new_id(), "confirmed": False, "read_back": "", "differs": "", "question": "",
                         "suggestions": [], **{name: new[name] for name in shape}}
                point["wording"] = one_line(point["wording"])
                if not before and point["quote"] and not _says(idea, point["quote"]):
                    point["state"] = "guessed"  # the agent made up a quote, so this is a guess
                points.append(point)
            points += [p for p in old if p["confirmed"] and p["id"] not in {q["id"] for q in points}]
            question = answer["question"].strip()
            stopped = bool(question) and idea["asked"] >= MOST_QUESTIONS
            if question and not stopped:
                idea["asked"] += 1
            idea.update(points=points, directions=answer["directions"][:3], question="" if stopped else question, waiting="",
                        suggestions=[] if stopped else answer["suggestions"][:4], ready=not question or stopped)
            idea["messages"].append(self.desk._message(
                "agent", self.project.agent.name, answer["understood"], example=answer["example"], question=idea["question"],
                suggestions=idea["suggestions"], directions=idea["directions"], still_open=question if stopped else ""))
            self._save(idea)

    def say(self, identity: str, text: str, about: str = "") -> dict:
        """An answer in any words, or a correction of one point."""
        text = text.strip()
        if not text:
            raise Problem("Write an answer first. Any words will do.")
        refuse_secrets(text, False)
        with self.project.lock:
            idea = self.get(identity)
            at = next((i for i, p in enumerate(idea["points"]) if p["id"] == about), None)
            if at is not None:
                idea["points"][at]["confirmed"] = False
            idea["messages"].append(self.desk._message("person", self.project.me, text, about=idea["points"][at]["quote"] if at is not None else ""))
            if at is None and VAGUE.match(text) and not YES.match(text) and len(idea["suggestions"]) > 1:
                idea["messages"].append(self.desk._message("agent", "Spec Desk", "That does not tell me which one you mean, so nothing is settled yet.",
                                                           question=idea["question"], suggestions=idea["suggestions"]))
                return self._save(idea)
            if at is None:
                self._remember_word(idea, text)
            self._save(idea)
        self._think(identity, at)
        return idea

    def _remember_word(self, idea: dict, text: str) -> None:
        """Yes to a word that did not fit: the project's word list keeps what the owner says for it."""
        point = next((p for p in idea["points"] if p["odd_word"]["word"]), None)
        if point and YES.match(text) and point["odd_word"]["word"].lower() in idea["question"].lower():
            said, means = point["odd_word"]["word"], point["odd_word"]["likely"]
            known = next((w for w in self.project.glossary() if w["word"].lower() == means.lower()), None)
            glossary.put(self.project.folder / "GLOSSARY.md", known["word"] if known else means,
                         known["meaning"] if known else "", [said])
            self.desk.saved()

    def mark(self, identity: str, point_id: str, answer: str) -> dict:
        """Yes, or I don't know, to one point. Only a point with a yes can become a requirement."""
        with self.project.lock:
            idea = self.get(identity)
            point = next((p for p in idea["points"] if p["id"] == point_id), None)
            if not point:
                raise Problem("This point is not there any more.")
            if answer == "yes":
                if point["odd_word"]["word"]:
                    raise Problem(f'First say what "{point["odd_word"]["word"]}" means here.')
                point.update(confirmed=True, state="settled", changed=False)
            else:
                point.update(confirmed=False, state="guessed", read_back="", differs="")
            return self._save(idea)

    def check(self, identity: str) -> None:
        """A new session reads only the final wording of each confirmed point and says what it would build."""
        def work(identity: str) -> None:
            for point in self.get(identity)["points"]:
                if not point["confirmed"] or point["read_back"] and not point["differs"]:
                    continue
                verdict = read_back(self.desk, point["wording"], point["example"])
                with self.project.lock:
                    idea = self.get(identity)
                    now_point = next((p for p in idea["points"] if p["id"] == point["id"]), None)
                    if now_point and now_point["wording"] == point["wording"]:
                        now_point.update(read_back=verdict["would_build"], differs="" if verdict["same"] else verdict["difference"] or "It reads this differently.",
                                         question=verdict["question"], suggestions=verdict["suggestions"][:3], example=now_point["example"] or verdict["example"])
                        idea["waiting"] = ""
                        self._save(idea)

        if not any(p["confirmed"] for p in self.get(identity)["points"]):
            raise Problem("Say yes to at least one point first.")
        self._run(identity, "reading back", work)

    def add_to_project(self, identity: str) -> list[str]:
        """Confirmed points with the same read-back become requirements. Now the team can see them, and the original words."""
        with self.project.lock:
            idea = self.get(identity)
            good = [p for p in idea["points"] if p["confirmed"] and p["read_back"] and not p["differs"] and p["id"] not in idea["added"]]
            if not good:
                raise Problem("No point is ready yet. Say yes to a point, then let a new session read it back.")
            name = idea.get("file") or f"{idea['at'][:10]}-{slug(idea['text'], 30)}-{idea['id'][:4]}"
            path = self.project.folder / "product" / "ideas" / f"{name}.md"
            if not path.exists():
                fence = "~" * max(3, max((len(m) for m in re.findall(r"~+", idea["text"])), default=0) + 1)
                write_text(path, f"# An idea from {idea['by']}, {idea['at'][:10]}\n\nThe exact words:\n\n{fence}text\n{idea['text']}\n{fence}\n")
            idea["file"] = name
            made = []
            for point in good:
                made.append(self.requirements.add_item(
                    REQUIREMENTS, point["wording"], agreed=agreement(self.desk, point["wording"], point["example"], point["read_back"]), example=point["example"],
                    origins=[{"id": point["id"], "source": f"ideas/{name}.md", "line": 0, "text": point["quote"] or one_line(idea["text"]), "by": idea["by"]}],
                    messages=[*idea["messages"][-40:], self.desk._message("readback", self.project.agent.name, point["read_back"], agreed=True)], wording=point["wording"]))
                idea["added"].append(point["id"])
            self._save(idea)
            self.project.log("product", "added requirements from an idea", ", ".join(made))
        return made

    # Better words

    def find_words(self, identity: str) -> None:
        self._run(identity, "looking for better words", lambda i: self._find(i))

    def _find(self, identity: str) -> None:
        idea = self.get(identity)
        better = self.better_words(idea["text_now"], idea.get("problem", ""))
        with self.project.lock:
            idea = self.get(identity)
            idea.update(better=better, waiting="")
            self._save(idea)

    def better_words(self, text: str, problem: str = "") -> dict:
        """Expert words for a text, each with a source that was opened, or marked as not checked."""
        answer = self.project.agent.ask("terms", {"idea": text, "problem": problem, "word_list": self.project.glossary()})
        private = [self.project.name, text.strip()]
        terms = [{**term, "source": self.look_up(term["word"], term["article"], private)} for term in answer["terms"][:12]]
        return {"problems": answer["problems"][:3], "terms": terms, "fields": answer["fields"][:3], "leaves_out": answer["leaves_out"][:5],
                "rewritten": "", "marked": []}

    def choose_problem(self, identity: str, problem: str) -> None:
        with self.project.lock:
            idea = self.get(identity)
            idea["problem"] = problem
            self._save(idea)
        self.find_words(identity)

    def rewrite(self, identity: str, marked: list[str]) -> None:
        """Write the idea again with the marked words only. It replaces nothing until the owner accepts it."""
        def work(identity: str) -> None:
            idea = self.get(identity)
            terms = [t for t in (idea["better"] or {}).get("terms", []) if t["word"] in marked]
            if not terms:
                return
            text = self.project.agent.ask("rewrite", {"idea": idea["text_now"], "terms": [
                {name: t[name] for name in ("word", "meaning", "names", "lets_you_ask")} for t in terms]})["text"]
            with self.project.lock:
                idea = self.get(identity)
                idea["better"].update(rewritten=text, marked=[t["word"] for t in terms])
                self._save(idea)

        if not marked:
            raise Problem("Mark at least one word that fits.")
        self._run(identity, "writing it again", work)

    def accept_rewrite(self, identity: str) -> None:
        with self.project.lock:
            idea = self.get(identity)
            better = idea["better"] or {}
            if not better.get("rewritten"):
                raise Problem("There is no new text yet.")
            for term in better["terms"]:
                if term["word"] in better["marked"]:
                    said = term["names"] if term["names"].lower() in idea["text_now"].lower() else ""
                    glossary.put(self.project.folder / "GLOSSARY.md", term["word"], f"{term['meaning'][:1].upper()}{term['meaning'][1:].rstrip('.')}.", [said] if said else [])
            idea.update(text_now=better["rewritten"], better=None, points=[p for p in idea["points"] if p["confirmed"]], asked=0)
            idea["messages"].append(self.desk._message("person", self.project.me, f"Use this text: {better['rewritten']}"))
            self._save(idea)
            self.desk.saved()
        self._think(identity)


def _says(idea: dict, quote: str) -> bool:
    """True when the owner really said this, in the idea or in an answer."""
    def plain(text: str) -> str:
        return re.sub(r"\W+", " ", text.lower()).strip()

    return plain(quote) in plain(" ".join([idea["text"], idea["text_now"], *[m["text"] for m in idea["messages"] if m["role"] == "person"]]))
