"""One project: a Git repository that uses Spec Kit. Every rule about its documents starts here."""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass
from pathlib import Path

from . import approvals, glossary
from .agent import Agent
from .approvals import Approval
from .document import DOCUMENTS, PRODUCT, Document, Item, closest, words
from .git import Git
from .people import People
from .records import Record, dump, short_id
from .share import TEAM, Share
from .store import Store, now
from .textfile import write_text
from .versions import short, version_of

LASTING = {"requirement", "success", "story", "task", "feature"}
PRODUCT_FOLDER = "product"  # the list of requirements, the brief and the features, before there is a spec
AFTER = {"spec.md": [], "plan.md": ["spec.md"], "tasks.md": ["spec.md", "plan.md"], **{name: [] for name in PRODUCT}}
NAMES = {name: name.removesuffix(".md") for name in (*DOCUMENTS, *PRODUCT)}


class Problem(Exception):
    """Something the owner can read: what failed, what was not saved, and what to do next."""


@dataclass
class Change:
    """One item whose words are not the ones the document started with."""

    key: str
    item: Item | None
    kind: str
    item_id: str
    before: str
    words: str
    state: str  # not agreed, same, agreed
    record: Record | None


class Project:
    def __init__(self, folder: Path | str, store: Store, agent: Agent, people: People | None = None):
        self.git = Git(folder)
        top = self.git.ask("rev-parse", "--show-toplevel")
        if not top:
            raise Problem(f"{folder} is not a Git repository. Spec Desk keeps approvals in Git, so run \"git init\" there first.")
        self.folder = Path(top)
        self.git = Git(self.folder)
        self.store = store
        self.agent = agent
        self.lock = threading.RLock()
        self.people = people or People(self.git, store)
        self.path = str(self.folder)
        from .lists import rebuild_files

        self.share = Share(self.git, self.lock, lambda name, value: store.put(f"{name}:{self.path}", value),
                           lambda name: store.get(f"{name}:{self.path}"), rebuild_files)
        self._documents: dict[Path, tuple[tuple, Document]] = {}
        self._records: dict[Path, tuple[int, Record]] = {}
        self._approved_text: dict[str, str] = {}

    # Reading

    @property
    def name(self) -> str:
        repository = self.people.github.repository
        return repository.split("/")[-1] if repository else self.folder.name

    @property
    def me(self) -> str:
        name = self.people.me
        if not name:
            raise Problem('Git does not know your name yet, so nothing was saved. Run: git config --global user.name "Your name"')
        return name

    @property
    def identity(self) -> str:
        """The same for everybody who has this repository: its first commit."""
        if not hasattr(self, "_identity"):
            remote_main = self.git.main_commit(self.git.remote)
            first = self.git.ask("rev-list", "--max-parents=0", remote_main or "HEAD").split()
            self._identity = first[-1][:12] if first else ""
        return self._identity

    def features(self) -> list[str]:
        folder = self.folder / "specs"
        if not folder.is_dir():
            return []
        return sorted(p.name for p in folder.iterdir() if p.is_dir() and any((p / d).is_file() for d in DOCUMENTS))

    def feature_folder(self, feature: str) -> Path:
        if feature == PRODUCT_FOLDER:
            return self.folder / PRODUCT_FOLDER
        if feature not in self.features():
            raise Problem(f'There is no feature "{feature}". These exist: {", ".join(self.features()) or "none"}.')
        return self.folder / "specs" / feature

    @staticmethod
    def names_in(feature: str) -> tuple[str, ...]:
        return PRODUCT if feature == PRODUCT_FOLDER else DOCUMENTS

    @staticmethod
    def relative(feature: str, name: str = "") -> str:
        """The path of a document inside the repository."""
        folder = PRODUCT_FOLDER if feature == PRODUCT_FOLDER else f"specs/{feature}"
        return f"{folder}/{name}" if name else folder

    def document_path(self, feature: str, name: str) -> Path:
        name = name if name.endswith(".md") else f"{name}.md"
        if name not in self.names_in(feature):
            raise Problem(f'There is no document "{name}" here. These exist: {", ".join(self.names_in(feature))}.')
        return self.feature_folder(feature) / name

    def has(self, feature: str, name: str) -> bool:
        return self.document_path(feature, name).is_file()

    def write(self, feature: str, name: str, document: Document) -> Document:
        """Save a changed document and read it again."""
        path = self.document_path(feature, name)
        document.source.write(path)
        self.forget()
        return self.document(feature, name)

    def fresh(self, feature: str, name: str) -> Document:
        """A copy read from disk just now, for changing it."""
        path = self.document_path(feature, name)
        if not path.is_file():
            raise Problem(f"This feature has no {name} yet.")
        return Document.load(path)

    def forget(self) -> None:
        self._documents.clear()
        self._records.clear()

    def document(self, feature: str, name: str) -> Document:
        path = self.document_path(feature, name)
        if not path.is_file():
            raise Problem(f"This feature has no {name} yet.")
        about = path.stat()
        mark = (about.st_mtime_ns, about.st_size)
        kept = self._documents.get(path)
        if not kept or kept[0] != mark:
            kept = (mark, Document.load(path))
            self._documents[path] = kept
        return kept[1]

    def glossary(self) -> list[dict]:
        return glossary.read(self.folder / "GLOSSARY.md")

    def title(self, feature: str) -> str:
        if feature == PRODUCT_FOLDER:
            return "Requirements and features"
        if self.has(feature, "spec.md") and (title := self.document(feature, "spec.md").title):
            return title
        return re.sub(r"^\d+-", "", feature).replace("-", " ").capitalize()

    # Records: the small files with conversations and choices

    def desk(self, feature: str) -> Path:
        return self.feature_folder(feature) / "desk"

    def records(self, feature: str, kind: str = "") -> list[Record]:
        found = []
        folder = self.folder / self.relative(feature) / "desk"
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            mark = path.stat().st_mtime_ns
            kept = self._records.get(path)
            if not kept or kept[0] != mark:
                try:
                    kept = (mark, json.loads(path.read_text("utf-8")))
                except ValueError:
                    continue  # a file that somebody broke by hand is left alone
                self._records[path] = kept
            if isinstance(kept[1], dict) and (not kind or kept[1].get("kind") == kind):
                found.append(json.loads(json.dumps(kept[1])))
        return found

    def record(self, feature: str, identity: str) -> Record:
        for record in self.records(feature):
            if record.get("id") == identity:
                return record
        raise Problem("This is not there any more. Somebody else may have settled it. Load the page again.")

    def save(self, feature: str, record: Record) -> Record:
        name = record["id"] if record["kind"] == "item" else f"{record['kind']}-{record['id']}"
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,100}", name):
            raise Problem("This record has a name that cannot be saved.")
        record["changed"] = now()
        path = self.desk(feature) / f"{name}.json"
        write_text(path, dump(record))
        self._records.pop(path, None)
        return record

    def drop(self, feature: str, record: Record) -> None:
        name = record["id"] if record["kind"] == "item" else f"{record['kind']}-{record['id']}"
        (self.desk(feature) / f"{name}.json").unlink(missing_ok=True)

    # What changed since the document was first seen

    def start_of(self, feature: str, name: str) -> Record:
        """The items as they were when the app first saw the document. Changes are measured against this."""
        stem = NAMES[name]
        for record in self.records(feature, "start"):
            if record["id"] == stem:
                return record
        items = [{"id": item.key, "kind": item.kind, "item_id": item.id, "text": item.body}
                 for item in self.document(feature, name).items if item.spoken]
        return self.save(feature, {"id": stem, "kind": "start", "document": name, "items": items})

    def changes(self, feature: str, name: str) -> list[Change]:
        document = self.document(feature, name)
        start = self.start_of(feature, name)["items"]
        records = [r for r in self.records(feature, "item") if r["document"] == name]
        started = {words(one["text"]) for one in start}
        by_key = {item.key: item for item in document.items if item.spoken}
        taken: dict[str, Record] = {}
        loose: list[Record] = []
        for record in records:  # first the items with a lasting ID, then the ones that are found by their words
            if record["item_kind"] in LASTING and record["key"] in by_key:
                taken[record["key"]] = record
            else:
                loose.append(record)
        gone: list[Record] = []
        for record in loose:
            known = [record["words"], *[a["words"] for a in record["agreements"]], record["before"]]
            free = [item for key, item in by_key.items() if key not in taken and item.kind == record["item_kind"]]
            found = next((item for text in known for item in free if text and words(item.body) == words(text)), None)
            if not found and record["item_kind"] not in LASTING and record["words"]:
                found = closest(record["item_kind"], record["words"], [i for i in free if words(i.body) not in started])
            if found:
                taken[found.key] = record
            else:
                gone.append(record)
        changes: list[Change] = []
        present = {words(item.body) for item in by_key.values()}
        before_of_records = {words(text) for r in records for text in (r["first"], r["before"], *[a["words"] for a in r["agreements"]])}
        lost = [one for one in start if words(one["text"]) not in present and words(one["text"]) not in before_of_records
                and not (one["kind"] in LASTING and one["id"] in by_key)]
        for key, item in by_key.items():
            record, now_words = taken.get(key), words(item.body)
            if record:
                state = self._state(record, now_words, started)
                if state:
                    changes.append(Change(key, item, item.kind, item.id, record["before"], item.body, state, record))
            elif now_words not in started:
                old = next((one for one in start if one["id"] == key), None) if item.kind in LASTING else None
                if not old and lost:
                    near = closest(item.kind, item.body, [Item(o["id"], o["kind"], o["item_id"], "", o["text"], 0, 0) for o in lost])
                    old = next((o for o in lost if near and o["id"] == near.key), None)
                    if old:
                        lost.remove(old)
                changes.append(Change(key, item, item.kind, item.id, old["text"] if old else "", item.body, "not agreed", None))
        for record in gone:
            if record["first"] and record["state"] != "agreed" or record["words"]:
                changes.append(Change(record["key"], None, record["item_kind"], record["item_id"], record["before"], "",
                                      "not agreed", record))
        for one in lost:
            changes.append(Change(one["id"], None, one["kind"], one["item_id"], one["text"], "", "not agreed", None))
        return changes

    @staticmethod
    def _state(record: Record, now_words: str, started: set[str]) -> str:
        """The state of an item with a record, or nothing when it has the words it started with."""
        if record.get("question_to"):
            return "not agreed"
        if words(record["words"]) == now_words:
            return record["state"]
        if any(words(a["words"]) == now_words for a in record["agreements"]):
            return "agreed"
        return "" if now_words in started else "not agreed"

    # Versions and approvals

    def version(self, feature: str, name: str) -> str:
        return version_of(self.document(feature, name).text)

    def approvals(self, feature: str) -> list[Approval]:
        return approvals.read(self.feature_folder(feature) / "approvals.md")

    def counts(self, feature: str, approval: Approval) -> bool:
        """True when this row names exactly the words that are there now, and was given in this project."""
        return (approval.known and approval.project in ("", self.identity) and self.has(feature, approval.document)
                and approval.version == self.version(feature, approval.document))

    def state(self, feature: str, name: str) -> str:
        """not approved, approved, changed since approval, or check again."""
        if not self.has(feature, name):
            return "missing"
        rows = [a for a in self.approvals(feature) if a.document == name and a.known and a.project in ("", self.identity)]
        if not rows:
            return "not approved"
        good = [a for a in rows if self.counts(feature, a)]
        if not good:
            return "changed since approval"
        for other in AFTER[name]:
            if self.has(feature, other):
                now_version = self.version(feature, other)
                if not any(a.after.get(other) == now_version for a in good) or self.state(feature, other) != "approved":
                    return "check again"
        return "approved"

    def approved_text(self, feature: str, approval: Approval) -> str:
        """The words as they were approved, read from Git."""
        if approval.version in self._approved_text:
            return self._approved_text[approval.version]
        path = self.relative(feature, approval.document)
        for ref in (TEAM, "HEAD"):
            if not self.git.commit_of(ref):
                continue
            for commit in self.git.ask("log", "--format=%H", ref, "--", path).split():
                found = self.git.file_at(commit, path)
                if found is None:
                    continue
                text = found.decode("utf-8", "replace").replace("\r\n", "\n")
                if version_of(text) == approval.version:
                    self._approved_text[approval.version] = text
                    return text
        return ""

    def commit_with(self, feature: str, approval: Approval) -> str:
        """The commit whose document has the approved words, for a link to the exact version."""
        path = self.relative(feature, approval.document)
        for commit in self.git.ask("log", "--format=%H", TEAM, "--", path).split() if self.git.commit_of(TEAM) else []:
            found = self.git.file_at(commit, path)
            if found is not None and version_of(found.decode("utf-8", "replace")) == approval.version:
                return commit
        return ""

    def version_label(self, feature: str, name: str) -> str:
        return short(self.version(feature, name))

    # Team

    def writer(self, feature: str, name: str, item: Item | None, record: Record | None = None) -> str:
        """Who wrote the line: the last person who changed it."""
        if record and record.get("writer"):
            return record["writer"]
        if item:
            lines = self.people.writers(self.relative(feature, name))
            if item.start < len(lines):
                return lines[item.start]
        return self.starter(feature)

    def starter(self, feature: str) -> str:
        """Who started the feature. Differences, two versions of a line and suggestions go to this person."""
        first = {PRODUCT_FOLDER: "requirements.md"}.get(feature, "spec.md")
        return self.people.starter(self.relative(feature, first))

    def log(self, feature: str, what: str, detail: str = "", who: str = "") -> None:
        self.store.log(self.path, feature, who or self.me, what, detail)


def item_record(change_key: str, item: Item | None, name: str, before: str, kind: str, item_id: str) -> Record:
    """A new record for one item."""
    stem = NAMES[name]
    identity = f"{stem}-{change_key}" if kind in LASTING else f"{stem}-{re.sub(r'-?[0-9]+$', '', change_key) or kind}-{short_id(name, before or (item.body if item else ''))}"
    return {"id": identity, "kind": "item", "document": name, "key": change_key, "item_id": item_id, "item_kind": kind,
            "first": before, "before": before, "words": item.body if item else "", "state": "", "writer": "", "example": "", "wording": "",
            "messages": [], "asked": 0, "turn": None, "agreements": [], "fine": [], "edits": [], "question_to": "",
            "asked_by": "", "waiting": "", "assumed": ""}
