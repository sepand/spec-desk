"""Cut the list of requirements into features, put them in order, and start the next one."""

from __future__ import annotations


from .agent import AgentUnavailable
from .codebase import Codebase
from .desk import Desk
from .document import one_line
from .drafts import draft_spec
from .lists import Requirements, refuse_secrets
from .project import PRODUCT_FOLDER, Problem
from .records import new_id
from .store import now
from .tables import FEATURES, REQUIREMENTS
from .textfile import write_text
from .versions import version_of
from .wording import key_words

BRIEF = "brief.md"
MOST_IN_ONE = 15
BRIEF_PARTS = [("For whom", "who"), ("The problem", "problem"), ("How we know it works", "how_we_know"), ("Left out on purpose", "left_out")]


class Features:
    def __init__(self, desk: Desk, requirements: Requirements, code: Codebase):
        self.desk = desk
        self.project = desk.project
        self.requirements = requirements
        self.code = code

    # The brief of a new project

    def write_brief(self, text: str, sure: bool = False) -> None:
        """A one-page brief from the owner's words. It counts once the owner confirmed it."""
        if not text.strip():
            raise Problem("Write a few sentences first: for whom it is, the problem, and how you will know that it works.")
        refuse_secrets(text, sure)
        if self.requirements.has(BRIEF):
            raise Problem("There is a brief already. Change its lines on the page.")
        answer = self.project.agent.ask("brief", {"words": text})
        lines = ["# Brief", "", *[part for title, name in BRIEF_PARTS for part in (f"## {title}", "", one_line(answer[name]) or "Not said yet", "")],
                 "## The original words", "", "~~~text", text.replace("~~~", "- - -"), "~~~"]
        with self.project.lock:
            write_text(self.project.document_path(PRODUCT_FOLDER, BRIEF), "\n".join(lines) + "\n")
            self.project.forget()
            self.project.start_of(PRODUCT_FOLDER, BRIEF)
            self.desk.saved()

    def brief(self) -> dict:
        if not self.requirements.has(BRIEF):
            return {"there": False, "confirmed": False, "parts": []}
        document = self.project.document(PRODUCT_FOLDER, BRIEF)
        states = {c.key: c for c in self.project.changes(PRODUCT_FOLDER, BRIEF)}
        parts, title = [], ""
        for item in document.items:
            if item.kind == "heading" and item.level == 2:
                title = item.body
            elif item.kind == "text" and title and title != "The original words":
                change = states.get(item.key)
                parts.append({"title": title, "key": item.key, "text": item.body, "state": change.state if change else "",
                              "record": change.record["id"] if change and change.record else ""})
        confirmed = next((r for r in self.project.records(PRODUCT_FOLDER, "brief")), None)
        return {"there": True, "parts": parts, "confirmed": bool(confirmed and confirmed["version"] == version_of(document.text)),
                "confirmed_by": confirmed["by"] if confirmed else ""}

    def confirm_brief(self) -> None:
        with self.project.lock:
            brief = self.brief()
            if not brief["there"]:
                raise Problem("There is no brief yet.")
            if any(part["state"] == "not agreed" for part in brief["parts"]):
                raise Problem("A part of the brief is not agreed yet. Talk it through first.")
            if any(part["text"] == "Not said yet" for part in brief["parts"]):
                raise Problem("A part of the brief says \"Not said yet\". Fill it in first.")
            self.project.save(PRODUCT_FOLDER, {"id": "brief", "kind": "brief", "by": self.project.me, "at": now(),
                                               "version": version_of(self.project.document(PRODUCT_FOLDER, BRIEF).text)})
            self.desk.saved()

    # Proposing

    def _free(self) -> list[dict]:
        return [r for r in self.requirements.all() if not r["feature"] and not r["everywhere"]]

    def propose(self) -> None:
        if not self.code.exists() and not self.brief()["confirmed"]:
            raise Problem("This project has no code yet, so start with the brief. Features come after you confirmed it.")
        free = self._free()
        if not free:
            raise Problem("Every requirement is in a feature already.")
        mark = (PRODUCT_FOLDER, "features")
        self.desk.thinking[mark] = "dividing the list"

        def work() -> None:
            try:
                self._propose(free)
            finally:
                self.desk.thinking.pop(mark, None)

        self.desk.run(work)

    def _propose(self, free: list[dict]) -> None:
        existing = self.all()
        try:
            answer = self.project.agent.ask("features", {
                "requirements": [{"id": r["id"], "text": r["words"]} for r in free], "features_so_far": [f["name"] for f in existing]})
        except AgentUnavailable:
            answer = {"features": [{"name": "Everything so far", "result": "Divide this by hand, because no agent is connected.",
                                    "requirements": [r["id"] for r in free], "needs": []}], "everywhere": []}
        with self.project.lock:
            left = {r["id"] for r in free}
            names = {f["name"].lower(): f["id"] for f in existing}
            order = max([f["order"] for f in existing], default=0)
            wanted: list[tuple[str, list[str]]] = []
            for identity in answer["everywhere"]:
                if identity in left:
                    left.discard(identity)
                    self.requirements.update(REQUIREMENTS, identity, everywhere=True)
            for feature in answer["features"]:
                mine = [r for r in dict.fromkeys(feature["requirements"]) if r in left]
                left -= set(mine)
                if not mine:
                    continue
                order += 1
                identity = self._make(feature["name"], feature["result"], mine, order)
                names[feature["name"].lower()] = identity
                wanted.append((identity, feature["needs"]))
            if left:  # the agent forgot some, and none may disappear
                order += 1
                self._make("Not placed yet", "The agent did not know where these belong.", sorted(left), order)
            for identity, needs in wanted:
                self.requirements.update(FEATURES, identity, needs=[names[n.lower()] for n in needs if n.lower() in names and names[n.lower()] != identity])

    def _make(self, name: str, result: str, requirements: list[str], order: int) -> str:
        body = f"{one_line(name).replace(':', ',')}: {one_line(result)}"
        identity = self.requirements.add_item(
            FEATURES, body, agreed={"id": new_id(), "at": now(), "by": self.project.me, "words": body, "example": "", "read_back": "Proposed by the agent.",
                                    "agent": self.project.agent.name}, requirements=requirements, needs=[], order=order, started="", wording=body)
        for one in requirements:
            self.requirements.update(REQUIREMENTS, one, feature=identity)
        return identity

    def all(self) -> list[dict]:
        if not self.requirements.has(FEATURES):
            return []
        states = {c.key: c.state for c in self.project.changes(PRODUCT_FOLDER, FEATURES)}
        found = []
        for item in self.project.document(PRODUCT_FOLDER, FEATURES).items:
            if item.kind == "feature":
                record = self.requirements.record_of(FEATURES, item.id)
                name, _, result = item.body.partition(": ")
                found.append({"id": item.id, "key": item.key, "name": name, "result": result, "body": item.body, "state": states.get(item.key, "agreed"),
                              "requirements": record.get("requirements", []), "needs": record.get("needs", []), "order": record.get("order", 999),
                              "started": record.get("started", ""), "record": record["id"], "too_big": len(record.get("requirements", [])) > MOST_IN_ONE})
        return sorted(found, key=lambda f: (f["order"], f["id"]))

    def _one(self, identity: str) -> dict:
        found = next((f for f in self.all() if f["id"] == identity), None)
        if not found:
            raise Problem("This feature is not there any more. Load the page again.")
        return found

    def _not_started(self, *features: dict) -> None:
        for feature in features:
            if feature["started"]:
                raise Problem(f"{feature['name']} has a spec already. Change the spec instead, so that its approval stays true.")

    # Changing the split

    def broken_needs(self) -> list[str]:
        """Sentences about features that come before something they need."""
        place = {f["id"]: n for n, f in enumerate(self.all())}
        names = {f["id"]: f["name"] for f in self.all()}
        return [f"{f['name']} needs {names[need]}, which comes later." for f in self.all() for need in f["needs"]
                if need in place and place[need] > place[f["id"]]]

    def move(self, requirement: str, to: str) -> list[str]:
        with self.project.lock:
            source = next((f for f in self.all() if requirement in f["requirements"]), None)
            target = self._one(to) if to else None
            self._not_started(*[f for f in (source, target) if f])
            if source:
                self.requirements.update(FEATURES, source["id"], requirements=[r for r in source["requirements"] if r != requirement])
            if target:
                self.requirements.update(FEATURES, to, requirements=[*target["requirements"], requirement] if requirement not in target["requirements"] or target is source else target["requirements"])
            self.requirements.update(REQUIREMENTS, requirement, feature=to, everywhere=False)
        return self.broken_needs()

    def order(self, identity: str, place: int) -> list[str]:
        with self.project.lock:
            features = self.all()
            one = self._one(identity)
            rest = [f for f in features if f["id"] != identity]
            rest.insert(max(0, min(place, len(rest))), one)
            for number, feature in enumerate(rest, 1):
                if feature["order"] != number:
                    self.requirements.update(FEATURES, feature["id"], order=number)
        return self.broken_needs()

    def join(self, first: str, second: str) -> list[str]:
        """Put everything of the second feature into the first one."""
        with self.project.lock:
            one, two = self._one(first), self._one(second)
            self._not_started(one, two)
            if first == second:
                raise Problem("Choose two different features.")
            for requirement in two["requirements"]:
                self.requirements.update(REQUIREMENTS, requirement, feature=first)
            needs = [n for n in dict.fromkeys([*one["needs"], *two["needs"]]) if n not in (first, second)]
            self.requirements.update(FEATURES, first, requirements=[*one["requirements"], *two["requirements"]], needs=needs)
            for feature in self.all():
                if second in feature["needs"]:
                    self.requirements.update(FEATURES, feature["id"], needs=[n for n in dict.fromkeys(first if n == second else n for n in feature["needs"])
                                                                            if n != feature["id"]])
            self._take_out(second)
        return self.broken_needs()

    def _take_out(self, identity: str) -> None:
        document = self.project.fresh(PRODUCT_FOLDER, FEATURES)
        item = document.by_id(identity)
        record = self.requirements.record_of(FEATURES, identity)
        document.change(item, "")
        self.project.write(PRODUCT_FOLDER, FEATURES, document)
        record.update(words="", state="agreed", requirements=[], needs=[])
        record["agreements"].append({"id": new_id(), "at": now(), "by": self.project.me, "words": "", "example": "", "read_back": "", "agent": ""})
        self.project.save(PRODUCT_FOLDER, record)
        self.requirements.rebuild(FEATURES)

    def halves(self, identity: str) -> list[list[str]]:
        """A way to split a feature: two groups that each talk about similar things."""
        feature = self._one(identity)
        texts = {r["id"]: key_words(r["words"]) for r in self.requirements.all() if r["id"] in feature["requirements"]}
        names = list(texts)
        if len(names) < 2:
            raise Problem("There is only one requirement in this feature.")
        seed = names[0]
        far = min(names[1:], key=lambda n: (len(texts[n] & texts[seed]), names.index(n)))
        groups: list[list[str]] = [[seed], [far]]
        for name in names:
            if name not in (seed, far):
                near = [max(len(texts[name] & texts[m]) for m in group) for group in groups]
                smaller = 0 if len(groups[0]) <= len(groups[1]) else 1
                at = smaller if near[0] == near[1] or len(groups[0 if near[0] > near[1] else 1]) >= MOST_IN_ONE else (0 if near[0] > near[1] else 1)
                groups[at].append(name)
        return groups

    def split(self, identity: str, second: list[str], name: str) -> list[str]:
        """Move some requirements of a feature into a new one that comes right after it."""
        with self.project.lock:
            feature = self._one(identity)
            self._not_started(feature)
            second = [r for r in second if r in feature["requirements"]]
            if not second or len(second) == len(feature["requirements"]):
                raise Problem("Leave at least one requirement in each half.")
            self.requirements.update(FEATURES, identity, requirements=[r for r in feature["requirements"] if r not in second])
            new = self._make(name or f"{feature['name']}, part 2", feature["result"], second, feature["order"])
            self.requirements.update(FEATURES, new, needs=feature["needs"])
            self.order(new, next(n for n, f in enumerate([f for f in self.all() if f["id"] != new]) if f["id"] == identity) + 1)
        return self.broken_needs()

    def rename(self, identity: str, name: str, result: str) -> dict:
        """Change the words of a feature. They are talked through like every other line."""
        feature = self._one(identity)
        body = f"{one_line(name).replace(':', ',')}: {one_line(result)}"
        record = self.desk.edit(PRODUCT_FOLDER, FEATURES, feature["key"], feature["body"], body)
        mine = key_words(body)
        texts = {r["id"]: r["words"] for r in self.requirements.all()}
        return {"record": record["id"], "no_longer_fit": [r for r in feature["requirements"] if r in texts and not mine & key_words(texts[r])]}

    def for_constitution(self) -> list[dict]:
        """Requirements that belong to every feature, as a text for Spec Kit's constitution command."""
        return [{"id": r["id"], "words": r["words"]} for r in self.requirements.all() if r["everywhere"]]

    # Starting one

    def start(self, identity: str) -> str:
        """Make the draft spec of one feature. The others stay short entries."""
        with self.project.lock:
            feature = self._one(identity)
            self._not_started(feature)
            if feature["state"] == "not agreed":
                raise Problem("The name of this feature is not agreed yet.")
            mine = [r for r in self.requirements.all() if r["id"] in feature["requirements"]]
            folder = self.make_spec(feature["name"], feature["result"], [r["id"] for r in mine])
            self.requirements.update(FEATURES, identity, started=folder)
        return folder

    def make_spec(self, title: str, result: str, identities: list[str]) -> str:
        """A draft spec from requirements that were picked. Each one has to be agreed first."""
        mine = [r for r in self.requirements.all() if r["id"] in identities]
        open_ones = [r["id"] for r in mine if r["state"] == "not agreed"]
        if open_ones:
            raise Problem(f"No spec was made. These are not agreed yet: {', '.join(open_ones)}.")
        for requirement in mine:
            view = self.code.view(requirement["id"])
            if view["parts"] and not all(part["confirmed"] for part in view["parts"]):
                raise Problem(f"No spec was made. {requirement['id']} changes something that exists. First confirm today, after and what must stay the same.")
        folder = draft_spec(self.project, title, result, mine, stays=self.code.stays([r["id"] for r in mine]),
                            source="requirements from the list: " + ", ".join(r["id"] for r in mine))
        with self.project.lock:
            for requirement in mine:
                self.requirements.update(REQUIREMENTS, requirement["id"], spec=folder)
            self.project.log(folder, "started a spec", ", ".join(r["id"] for r in mine))
        self.desk.saved()
        return folder


