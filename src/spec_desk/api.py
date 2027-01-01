"""What the page can ask for. Each function is one request. The name of the person always comes from Git."""

from __future__ import annotations

import inspect
import threading
import time
from pathlib import Path

from . import inbox, wording
from .agent import Agent
from .codebase import Codebase
from .desk import Desk, in_background
from .document import one_line, words
from .features import Features
from .ideas import Ideas
from .inline import pieces
from .jira import JiraError, KeyStore
from .jirasync import JiraSync
from .lists import Lists, NeedsYes, Requirements
from .people import People
from .project import NAMES, PRODUCT_FOLDER, Problem, Project
from .store import Store
from .versions import short

SYNC_EVERY = 30  # seconds between two looks for what others changed


class Work:
    """One open project with everything that can be done in it."""

    def __init__(self, folder: str, store: Store, agent: Agent, run=in_background, people: People | None = None, keys: KeyStore | None = None, look_up=None):
        self.project = Project(folder, store, agent, people)
        self._wake = threading.Event()
        self._stop = False
        self.desk = Desk(self.project, run, self._wake.set)
        self.requirements = Requirements(self.desk)
        self.lists = Lists(self.desk, self.requirements)
        self.code = Codebase(self.desk, self.requirements)
        self.features = Features(self.desk, self.requirements, self.code)
        self.ideas = Ideas(self.desk, self.requirements, **({"look_up": look_up} if look_up else {}))
        self.jira = JiraSync(self.desk, keys)
        self.news: list[dict] = []

    def start_sharing(self) -> None:
        threading.Thread(target=self._share, daemon=True).start()

    def _share(self) -> None:
        while not self._stop:
            self.sync()
            self._wake.wait(SYNC_EVERY)
            time.sleep(0.5)  # several saves in a row are shared together
            self._wake.clear()

    def sync(self) -> None:
        status = self.project.share.sync()
        if status.changed:
            self.project.forget()

    def close(self) -> None:
        self._stop = True
        self._wake.set()

    def mark(self) -> str:
        """Changes whenever a file that the page shows changes."""
        root, newest, count = self.project.folder, 0, 0
        for pattern in ("specs/*/*.md", "specs/*/desk", "specs/*/desk/*.json", "specs/*/links.json", "product/*.md", "product/desk/*.json", "GLOSSARY.md"):
            for path in root.glob(pattern):
                try:
                    newest = max(newest, path.stat().st_mtime_ns)
                    count += 1
                except OSError:
                    continue
        ideas = self.project.store.ideas(self.project.path)
        thinking = sorted(map(str, self.desk.thinking))
        talked = [(i["id"], len(i["messages"]), [(p["confirmed"], p["read_back"], p["differs"]) for p in i["points"]], i["waiting"], bool(i["better"]),
                   (i["better"] or {}).get("rewritten", "")) for i in ideas]
        return f"{newest}-{count}-{hash((str(thinking), str(talked)))}-{self.project.share.status.state}"


class Api:
    def __init__(self, store: Store, agent: Agent, run=in_background, work_options: dict | None = None):
        self.store = store
        self.agent = agent
        self.run = run
        self.options = work_options or {}
        self.open: dict[str, Work] = {}
        self._lock = threading.RLock()

    # Projects

    def work(self, path: str) -> Work:
        with self._lock:
            if path not in self.open:
                if path not in self.store.projects():
                    raise Problem("This project is not in your list. Add it first.")
                if not Path(path).is_dir():
                    raise Problem(f"The folder {path} is not there any more. Nothing else has changed. Take it out of the list, or put it back.")
                self.open[path] = Work(path, self.store, self.agent, self.run, **self.options)
                self.open[path].start_sharing()
            return self.open[path]

    def works(self) -> list[Work]:
        found = []
        for path in self.store.projects():
            try:
                found.append(self.work(path))
            except Problem:
                continue
        return found

    def add_project(self, folder: str) -> dict:
        path = Path(folder.strip().strip('"')).expanduser()
        if not path.is_dir():
            raise Problem(f"There is no folder {folder}.")
        project = Project(path, self.store, self.agent, self.options.get("people"))
        self.store.add_project(project.path)
        self.work(project.path)
        return {"path": project.path}

    def remove_project(self, path: str) -> dict:
        """Take a project out of the list of this person. Its files stay as they are."""
        self.store.remove_project(path)
        work = self.open.pop(path, None)
        if work:
            work.close()
        return {}

    def start(self) -> dict:
        projects = []
        for path in self.store.projects():
            try:
                work = self.work(path)
                project = work.project
                projects.append({"path": path, "name": project.name, "me": project.people.me, "members": project.people.seen(), "alone": project.people.alone(),
                                 "sharing": vars(project.share.status), "features": [{"id": f, "title": project.title(f)} for f in project.features()],
                                 "spec_kit": (project.folder / ".specify").is_dir()})
            except Problem as error:
                projects.append({"path": path, "name": Path(path).name, "me": "", "members": [], "alone": True, "sharing": {"state": "gone", "message": str(error)}, "features": [], "spec_kit": False})
        return {"projects": projects, "agent": self.agent.name}

    def pulse(self) -> dict:
        """A short answer that changes when something on the page may be old."""
        works = self.works()
        return {"mark": "|".join(w.mark() for w in works), "thinking": {w.project.path: {f"{a}|{b}": doing for (a, b), doing in list(w.desk.thinking.items())} for w in works}}

    def inbox(self) -> dict:
        found = []
        for work in self.works():
            with work.project.lock:
                found += inbox.entries(work.desk)
        ideas = [{"project": w.project.path, "project_name": w.project.name, "id": i["id"], "text": one_line(i["text"])[:120]} for w in self.works() for i in w.ideas.all()
                 if len(i["added"]) < max(1, len(i["points"]))]
        found = inbox.in_order(found)  # across all projects
        return {"mine": [e for e in found if e["mine"]], "others": [e for e in found if not e["mine"]], "ideas": ideas}

    # Reading

    def feature(self, project: str, feature: str) -> dict:
        work = self.work(project)
        p = work.project
        with p.lock:
            documents = []
            for name in p.names_in(feature):
                if p.has(feature, name):
                    documents.append({"name": name, "label": NAMES[name], "state": p.state(feature, name) if feature != PRODUCT_FOLDER else "", "version": short(p.version(feature, name)),
                                      "waiting": len(work.desk.in_the_way(feature, name)) if feature != PRODUCT_FOLDER else 0})
            return {"id": feature, "title": p.title(feature), "documents": documents, "starter": p.starter(feature)}

    def document(self, project: str, feature: str, name: str) -> dict:
        """A document as items, with what changed since this person last read it."""
        work = self.work(project)
        p = work.project
        with p.lock:
            document = p.document(feature, name)
            changes = {c.key: c for c in p.changes(feature, name)}
            findings: dict[str, list] = {}
            for finding in work.desk.findings(feature, name):
                findings.setdefault(finding.item, []).append(finding.as_dict())
            seen_name = f"read:{p.path}:{feature}:{name}"
            seen = self.store.get(seen_name)
            known = {words(text) for text in seen.values()} if seen else set()
            lines = p.people.writers(p.relative(feature, name))
            items = []
            for item in document.items:
                change = changes.get(item.key)
                items.append({
                    "key": item.key, "kind": item.kind, "id": item.id, "body": item.body, "pieces": pieces(item.body), "level": item.level, "parent": item.parent, "section": item.section,
                    "done": item.done, "spoken": item.spoken, "state": change.state if change else "", "record": change.record["id"] if change and change.record else "",
                    "writer": (change.record or {}).get("writer") if change and change.record and change.record.get("writer") else ((lines[item.start] if item.start < len(lines) else "") or p.people.me),
                    "waits_for": (change.record or {}).get("question_to", "") if change and change.record else "", "findings": findings.get(item.key, []),
                    "new": bool(seen) and item.spoken and words(item.body) not in known, "old": (seen or {}).get(item.key, "")})
            gone = [{"key": c.key, "id": c.item_id, "before": c.before, "state": c.state, "record": c.record["id"] if c.record else ""} for c in changes.values() if c.item is None and c.state == "not agreed"]
            return {"name": name, "title": document.title, "items": items, "gone": gone, "state": p.state(feature, name) if feature != PRODUCT_FOLDER else "", "version": short(p.version(feature, name)),
                    "clashes": [c for c in work.desk.clashes(feature) if c["document"] == name], "tasks": self._phases(document), "first_time": seen is None}

    @staticmethod
    def _phases(document) -> list[dict]:
        found: dict[str, list[int]] = {}
        for item in document.items:
            if item.kind == "task":
                count = found.setdefault(item.parent or "Tasks", [0, 0])
                count[1] += 1
                count[0] += bool(item.done)
        return [{"name": name, "done": done, "total": total} for name, (done, total) in found.items()]

    def mark_read(self, project: str, feature: str, name: str) -> dict:
        p = self.work(project).project
        self.store.put(f"read:{p.path}:{feature}:{name}", {i.key: i.body for i in p.document(feature, name).items if i.spoken})
        return {}

    def check_words(self, project: str, text: str, requirement: bool = True) -> list[dict]:
        """The fixed wording rules, while somebody types. Nothing is saved and no agent is asked."""
        return [f.as_dict() for f in wording.check_text(text, requirement=requirement)]

    # Changing and talking

    def edit(self, project: str, feature: str, name: str, key: str, old: str, new: str, sure: bool = False) -> dict:
        from .lists import refuse_secrets

        refuse_secrets(new, sure)
        return {"record": self.work(project).desk.edit(feature, name, key, old, new)["id"]}

    def add_item(self, project: str, feature: str, name: str, kind: str, text: str, near: str = "", sure: bool = False) -> dict:
        from .lists import refuse_secrets

        if not text.strip():
            raise Problem("Write something first.")
        refuse_secrets(text, sure)
        return {"record": self.work(project).desk.add(feature, name, kind, text, near)["id"]}

    def undo(self, project: str, feature: str, record: str) -> dict:
        self.work(project).desk.undo(feature, record)
        return {}

    def tick(self, project: str, feature: str, key: str, done: bool) -> dict:
        self.work(project).desk.tick(feature, key, done)
        return {}

    def talk(self, project: str, feature: str, record: str) -> dict:
        """One conversation with what is agreed so far."""
        work = self.work(project)
        found = work.project.record(feature, record)
        item = None
        if found["words"]:
            try:
                item = work.project.document(feature, found["document"]).find(found["key"])
            except Problem:
                item = None
        state = next((c.state for c in work.project.changes(feature, found["document"]) if c.record and c.record["id"] == record), found["state"])
        return {**found, "state": state, "here": bool(item), "thinking": work.desk.thinking.get((feature, record), ""),
                "marked": _marked(found.get("was") or found["before"], found["wording"] or found["words"]),
                "members": [m for m in work.project.people.seen() if m != work.project.people.me], "me": work.project.people.me}

    def open_talk(self, project: str, feature: str, name: str, key: str) -> dict:
        return {"record": self.work(project).desk.open_talk(feature, name, key)["id"]}

    def say(self, project: str, feature: str, record: str, text: str, sure: bool = False) -> dict:
        from .lists import refuse_secrets

        refuse_secrets(text, sure)
        self.work(project).desk.say(feature, record, text)
        return {}

    def try_again(self, project: str, feature: str, record: str) -> dict:
        self.work(project).desk.try_again(feature, record)
        return {}

    def use_word(self, project: str, feature: str, record: str, word: str) -> dict:
        self.work(project).desk.use_word(feature, record, word)
        return {}

    def agree(self, project: str, feature: str, record: str, wording: str, example: str) -> dict:
        self.work(project).desk.agree(feature, record, wording, example)
        return {}

    def keep_words(self, project: str, feature: str, record: str, example: str) -> dict:
        self.work(project).desk.keep_words(feature, record, example)
        return {}

    def ask_teammate(self, project: str, feature: str, record: str, to: str, text: str) -> dict:
        self.work(project).desk.ask_teammate(feature, record, to, text)
        return {}

    def read_differently(self, project: str, feature: str, name: str, key: str, text: str) -> dict:
        return {"record": self.work(project).desk.read_differently(feature, name, key, text)["id"]}

    # Questions

    def questions(self, project: str, feature: str) -> dict:
        work = self.work(project)
        with work.project.lock:
            return work.desk.questions(feature)

    def new_sitting(self, project: str, feature: str) -> dict:
        self.work(project).desk.new_sitting(feature)
        return self.questions(project, feature)

    def preview_answer(self, project: str, feature: str, question: str, choice: int | str, own: str = "") -> dict:
        shown = self.work(project).desk.preview(feature, question, choice, own)
        return {**shown, "marked": _marked(shown["old"], shown["new"]), "others": [{**o, "marked": _marked(o["old"], o["new"])} for o in shown["others"]]}

    def answer(self, project: str, feature: str, question: str, choice: int | str, own: str = "", others: list[str] = (), sure: bool = False) -> dict:
        from .lists import refuse_secrets

        refuse_secrets(own, sure)
        return self.work(project).desk.answer(feature, question, choice, own, list(others))

    def look_closer(self, project: str, feature: str) -> dict:
        return {"found": self.work(project).desk.look_closer(feature)}

    def words(self, project: str) -> list[dict]:
        work = self.work(project)
        return [{**w, "uses": len(work.desk.word_uses(w["word"]))} for w in work.project.glossary()]

    def word_uses(self, project: str, word: str) -> list[dict]:
        return self.work(project).desk.word_uses(word)

    def change_word(self, project: str, word: str, meaning: str) -> dict:
        return {"items": self.work(project).desk.change_word(word, meaning)}

    def clash(self, project: str, feature: str, clash: str, choice: int | str, own: str = "") -> dict:
        self.work(project).desk.choose(feature, clash, choice, own)
        return {}

    # Approving

    def approval(self, project: str, feature: str, name: str) -> dict:
        work = self.work(project)
        p, desk = work.project, work.desk
        with p.lock:
            if not p.has(feature, name):
                return {"name": name, "state": "missing", "in_the_way": desk.in_the_way(feature, name), "documents": self._documents(p, feature)}
            may, why = desk.may_approve(feature, name)
            request = desk.request_of(feature, name)
            first = desk.to_read_before(feature, name)
            for one in first["changed"]:
                one["marked"] = _marked(one["old"], one["new"])
            past = [{"index": i, "document": a.document, "version": short(a.version), "asked_by": a.asked_by, "approved_by": a.approved_by, "at": a.at, "counts": p.counts(feature, a),
                     "elsewhere": not a.known or a.project not in ("", p.identity)} for i, a in enumerate(p.approvals(feature))]
            ready = not desk.in_the_way(feature, name)
            return {"name": name, "state": p.state(feature, name), "version": p.version(feature, name), "short": short(p.version(feature, name)), "in_the_way": desk.in_the_way(feature, name),
                    "may_approve": may, "why_not": why, "request": request, "me": p.people.me, "alone": p.people.alone(), "members": p.people.seen(),
                    "can_ask": ready and not request and not p.people.alone() and p.state(feature, name) != "approved", "read": first, "past": past[::-1],
                    "documents": self._documents(p, feature), "text": [{"id": i.id, "kind": i.kind, "level": i.level, "pieces": pieces(i.body)} for i in p.document(feature, name).items]}

    @staticmethod
    def _documents(p: Project, feature: str) -> list[dict]:
        return [{"name": n, "label": NAMES[n], "state": p.state(feature, n)} for n in ("spec.md", "plan.md", "tasks.md")]

    def ask_for_approval(self, project: str, feature: str, name: str) -> dict:
        self.work(project).desk.ask_for_approval(feature, name)
        return {}

    def take_back(self, project: str, feature: str, name: str) -> dict:
        self.work(project).desk.take_back(feature, name)
        return {}

    def approve(self, project: str, feature: str, name: str, version: str) -> dict:
        self.work(project).desk.approve(feature, name, version)
        return {}

    def check_approval(self, project: str, feature: str, index: int) -> dict:
        import difflib

        shown = self.work(project).desk.check_approval(feature, index)
        old, new = shown.pop("text"), shown.pop("now")
        lines = []
        if old:
            for line in difflib.ndiff(old.split("\n"), new.split("\n")):
                if line[:2] in ("- ", "+ ") and line[2:].strip():
                    lines.append({"what": "approved" if line[0] == "-" else "now", "text": line[2:]})
        return {**shown, "differences": lines[:200], "approved_text": old}

    def history(self, project: str, feature: str) -> list[dict]:
        return self.work(project).desk.history(feature)

    # Team

    def team(self, project: str) -> dict:
        p = self.work(project).project
        about = p.people.about()
        return {"me": p.people.me, "members": p.people.seen(), "on_github": about["count"], "can_write": about["can_write"], "repository": p.people.github.repository, "sharing": vars(p.share.status),
                "branch": "spec-desk", "remote": p.git.remote, "starters": {p.title(f): p.starter(f) for f in p.features()}}

    def sync(self, project: str) -> dict:
        work = self.work(project)
        work.sync()
        return vars(work.project.share.status)

    def go_on_with_branch(self, project: str) -> dict:
        work = self.work(project)
        status = work.project.share.go_on_with_branch()
        work.project.forget()
        return vars(status)

    # Agents

    def suggestions(self, project: str, feature: str = "") -> dict:
        work = self.work(project)
        found = []
        for one in [feature] if feature else work.project.features():
            for suggestion in work.desk.suggestions(one):
                found.append({**suggestion, "feature": one, "feature_name": work.project.title(one), "marked": _marked(suggestion["old"], suggestion["new"])})
        refused = [h for h in self.store.logged(project) if "cannot do" in h["what"]][:10]
        return {"suggestions": found, "refused": refused, "connected": (work.project.folder / ".mcp.json").exists() and "spec-desk" in (work.project.folder / ".mcp.json").read_text("utf-8", "replace"),
                "starter": {f: work.project.starter(f) for f in work.project.features()}}

    def settle_suggestion(self, project: str, feature: str, suggestion: str, accept: bool) -> dict:
        self.work(project).desk.settle_suggestion(feature, suggestion, accept)
        return {}

    # Ideas

    def ideas(self, project: str) -> list[dict]:
        return [{"id": i["id"], "text": one_line(i["text"])[:160], "at": i["at"], "points": len(i["points"]), "added": len(i["added"])} for i in self.work(project).ideas.all()]

    def idea(self, project: str, idea: str) -> dict:
        work = self.work(project)
        return {**work.ideas.get(idea), "thinking": work.desk.thinking.get(("idea", idea), "")}

    def start_idea(self, project: str, text: str, sure: bool = False) -> dict:
        return {"idea": self.work(project).ideas.start(text, sure)["id"]}

    def remove_idea(self, project: str, idea: str) -> dict:
        self.work(project).ideas.remove(idea)
        return {}

    def say_idea(self, project: str, idea: str, text: str, about: str = "") -> dict:
        self.work(project).ideas.say(idea, text, about)
        return {}

    def again_idea(self, project: str, idea: str) -> dict:
        self.work(project).ideas.try_again(idea)
        return {}

    def mark_point(self, project: str, idea: str, point: str, answer: str) -> dict:
        self.work(project).ideas.mark(idea, point, answer)
        return {}

    def check_idea(self, project: str, idea: str) -> dict:
        self.work(project).ideas.check(idea)
        return {}

    def add_idea(self, project: str, idea: str) -> dict:
        return {"made": self.work(project).ideas.add_to_project(idea)}

    def find_words(self, project: str, idea: str, problem: str = "") -> dict:
        ideas = self.work(project).ideas
        ideas.choose_problem(idea, problem) if problem else ideas.find_words(idea)
        return {}

    def rewrite_idea(self, project: str, idea: str, marked: list[str]) -> dict:
        self.work(project).ideas.rewrite(idea, marked)
        return {}

    def accept_rewrite(self, project: str, idea: str) -> dict:
        self.work(project).ideas.accept_rewrite(idea)
        return {}

    def words_for_group(self, project: str, requirements: list[str]) -> dict:
        """Better words for several requirements at once."""
        work = self.work(project)
        texts = [r["words"] for r in work.requirements.all() if r["id"] in requirements]
        if not texts:
            raise Problem("Choose at least one requirement.")
        return work.ideas.better_words("\n".join(texts))

    # Lists, requirements and features

    def lists(self, project: str) -> list[dict]:
        work = self.work(project)
        return [{"id": r["id"], "name": r["name"], "by": r["by"], "at": r["at"], "total": len(r["lines"]), "counts": work.lists.counts(r)} for r in work.lists.all()]

    def bring_in(self, project: str, name: str, text: str, kind: str = "text", sure: bool = False, part: int = 0) -> dict:
        work = self.work(project)
        record = work.lists.bring_in(name, text, kind, sure, part)
        work.lists.sort(record["id"])
        return {"list": record["id"], "total": len(record["lines"])}

    def list(self, project: str, list: str) -> dict:
        work = self.work(project)
        return {**work.lists.view(list), "thinking": work.desk.thinking.get((PRODUCT_FOLDER, list), "")}

    def sort_list(self, project: str, list: str) -> dict:
        self.work(project).lists.sort(list)
        return {}

    def choose_pair(self, project: str, list: str, pair: str, choice: str) -> dict:
        self.work(project).lists.choose_pair(list, pair, choice)
        return {}

    def answer_list(self, project: str, list: str, question: str, choice: int | str, leave_out: list[str] = (), own: str = "") -> dict:
        self.work(project).lists.answer(list, question, choice, leave_out, own)
        return {}

    def list_sitting(self, project: str, list: str) -> dict:
        self.work(project).lists.new_sitting(list)
        return {}

    def keep_lines(self, project: str, list: str, drafts: list[str]) -> dict:
        self.work(project).lists.keep(list, drafts)
        return {}

    def put_lines(self, project: str, list: str, drafts: list[str], where: str) -> dict:
        self.work(project).lists.put(list, drafts, where)
        return {}

    def requirements(self, project: str) -> dict:
        work = self.work(project)
        found = [{**r, "pieces": pieces(r["words"]), "code": work.code.view(r["id"]) if r["code"] else None} for r in work.requirements.all()]
        return {"requirements": found, "thinking": work.desk.thinking.get((PRODUCT_FOLDER, "compare"), ""), "has_code": work.code.exists()}

    def compare_code(self, project: str, requirements: list[str]) -> dict:
        self.work(project).code.compare(requirements)
        return {}

    def confirm_part(self, project: str, requirement: str, body: str) -> dict:
        self.work(project).code.confirm(requirement, body)
        return {}

    def correct_part(self, project: str, requirement: str, key: str, old: str, new: str) -> dict:
        return self.work(project).code.correct(requirement, key, old, new)

    def settle_odd(self, project: str, requirement: str, choice: str) -> dict:
        self.work(project).code.settle_odd(requirement, choice)
        return {}

    def make_spec(self, project: str, title: str, requirements: list[str]) -> dict:
        if not title.strip():
            raise Problem("Give the spec a short name.")
        return {"feature": self.work(project).features.make_spec(title, "", requirements)}

    def features(self, project: str) -> dict:
        work = self.work(project)
        return {"features": work.features.all(), "brief": work.features.brief(), "broken": work.features.broken_needs(), "everywhere": work.features.for_constitution(), "has_code": work.code.exists(),
                "free": [r["id"] for r in work.features._free()], "words": {r["id"]: r["words"] for r in work.requirements.all()}, "thinking": work.desk.thinking.get((PRODUCT_FOLDER, "features"), "")}

    def write_brief(self, project: str, text: str, sure: bool = False) -> dict:
        self.work(project).features.write_brief(text, sure)
        return {}

    def confirm_brief(self, project: str) -> dict:
        self.work(project).features.confirm_brief()
        return {}

    def propose_features(self, project: str) -> dict:
        self.work(project).features.propose()
        return {}

    def move_requirement(self, project: str, requirement: str, to: str) -> dict:
        return {"broken": self.work(project).features.move(requirement, to)}

    def order_feature(self, project: str, feature: str, place: int) -> dict:
        return {"broken": self.work(project).features.order(feature, place)}

    def join_features(self, project: str, first: str, second: str) -> dict:
        return {"broken": self.work(project).features.join(first, second)}

    def halves(self, project: str, feature: str) -> dict:
        return {"halves": self.work(project).features.halves(feature)}

    def split_feature(self, project: str, feature: str, second: list[str], name: str) -> dict:
        return {"broken": self.work(project).features.split(feature, second, name)}

    def rename_feature(self, project: str, feature: str, name: str, result: str) -> dict:
        return self.work(project).features.rename(feature, name, result)

    def start_feature(self, project: str, feature: str) -> dict:
        return {"feature": self.work(project).features.start(feature)}

    # Jira

    def jira(self, project: str, feature: str = "") -> dict:
        work = self.work(project)
        if feature:
            view = work.jira.view(feature)
            return {**view, "open": [{**d, "marked": _marked(d["base"], d["jira"]), "marked_spec": _marked(d["base"], d["spec"])} for d in view["open"]]}
        return {"account": work.jira.account(), "items": [], "open": []}

    def connect_jira(self, project: str, site: str, email: str, token: str) -> dict:
        return {"name": self.work(project).jira.connect(site, email, token)}

    def disconnect_jira(self, project: str) -> dict:
        self.work(project).jira.disconnect()
        return {}

    def pull_jira(self, project: str, key: str) -> dict:
        return {"feature": self.work(project).jira.pull(key)}

    def compare_jira(self, project: str, feature: str) -> dict:
        return {"open": len(self.work(project).jira.compare(feature))}

    def settle_jira(self, project: str, feature: str, difference: str, choice: str, own: str = "") -> dict:
        self.work(project).jira.settle(feature, difference, choice, own)
        return {}

    def unlink_jira(self, project: str, feature: str, key: str) -> dict:
        self.work(project).jira.unlink(feature, key)
        return {}

    def preview_jira(self, project: str, feature: str, into: str = "") -> dict:
        return self.work(project).jira.preview(feature, into)

    def send_jira(self, project: str, feature: str, mark: str, into: str = "") -> dict:
        return self.work(project).jira.send(feature, into, mark)

    def search_jira(self, project: str, query: str, sure: bool = False) -> dict:
        work = self.work(project)
        return self.bring_in(project, f"Jira: {one_line(query)}", work.jira.search_lines(query), "text", sure)


#: Everything that the page may call. A name that is not here does not exist for it.
OPEN_TO_THE_PAGE = {name for name in vars(Api) if not name.startswith("_") and name not in ("work", "works")}


def answer_of(api: Api, name: str, arguments: dict) -> tuple[int, dict]:
    """Run one request and turn problems into words for the owner."""
    if name not in OPEN_TO_THE_PAGE:
        return 404, {"problem": "The page asked for something that does not exist."}
    from .git import GitError
    from .agent import AgentUnavailable

    call = getattr(api, name)
    try:
        inspect.signature(call).bind(**arguments)
    except TypeError:
        return 400, {"problem": "The page sent something that the app does not understand. Load the page again."}
    try:
        return 200, {"result": call(**arguments)}
    except NeedsYes as error:
        return 409, {"problem": str(error), "needs_yes": True}
    except (Problem, JiraError, AgentUnavailable) as error:
        return 422, {"problem": str(error)}
    except GitError as error:
        return 422, {"problem": f"Git could not do this, and nothing was shared. It said: {error.output[:300]}"}


def _marked(old: str, new: str) -> list[dict]:
    """The new words in pieces, with the ones that changed marked, and the ones that went away."""
    import difflib
    import re

    one, two = re.findall(r"\s+|[\w'-]+|[^\w\s]", old or ""), re.findall(r"\s+|[\w'-]+|[^\w\s]", new or "")
    found: list[dict] = []
    if not old:
        return [{"t": new}] if new else []
    for what, a1, a2, b1, b2 in difflib.SequenceMatcher(None, one, two, autojunk=False).get_opcodes():
        if what in ("replace", "delete") and "".join(one[a1:a2]):
            found.append({"t": "".join(one[a1:a2]), "k": "out"})
        if what in ("replace", "insert"):
            found.append({"t": "".join(two[b1:b2]), "k": "in"})
        elif what == "equal":
            found.append({"t": "".join(two[b1:b2])})
    return found


