"""Share the documents and the app's own files with the team, through one extra branch on GitHub.

The team's branch is called `spec-desk`. The app never switches the person's branch, never touches what they
staged, never force-pushes and never puts one of their code files into a commit. It builds its commits beside the
working folder, with a separate index.

Two hidden refs on this computer remember where things stand:
- refs/spec-desk/team    the newest state this computer knows, including what was not pushed yet
- refs/spec-desk/folder  the state whose files are in the working folder now
"""

from __future__ import annotations

import fnmatch
import json
import os
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path

from .git import Git, GitError
from .merge import Clash, merge_text
from .records import Record, clash_record, merge_json, merge_rows
from .textfile import TextFile, write_text

BRANCH = "spec-desk"
TEAM = "refs/spec-desk/team"
FOLDER = "refs/spec-desk/folder"
DOCUMENTS = ("specs/*/spec.md", "specs/*/plan.md", "specs/*/tasks.md")
OWN_FILES = ("specs/*/approvals.md", "specs/*/links.json", "specs/*/desk/*.json", "product/requirements.md",
             "product/features.md", "product/brief.md", "product/changes.md", "product/ideas/*.md", "product/desk/*.json", "GLOSSARY.md")


GENERATED = ("product/requirements.md", "product/features.md")
TABLE = "<!-- Spec Desk writes the part below this line. Change it on the page. -->"


def _without_table(text: str) -> str:
    return text.split(TABLE)[0].rstrip("\n") + "\n"


def is_shared(path: str) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) and path.count("/") == pattern.count("/")
               for pattern in DOCUMENTS + OWN_FILES)


@dataclass
class Status:
    """What the page says about sharing."""

    state: str = "local"  # local, shared, waiting, paused, read-only
    message: str = ""
    at: str = ""
    changed: list[str] = field(default_factory=list)


class Share:
    def __init__(self, git: Git, lock: threading.RLock, remember, recall, rebuild=None):
        self.git = git
        self.lock = lock
        self.remember = remember  # keeps small notes of this computer
        self.recall = recall
        self.rebuild = rebuild  # makes the files again that the app builds from other files
        self.status = Status()
        self._read: dict[str, dict[str, str]] = {}

    # Files

    def read_folder(self) -> dict[str, str]:
        """The shared files in the working folder, with line feeds."""
        found = {}
        root = self.git.folder
        for pattern in DOCUMENTS + OWN_FILES:
            for path in root.glob(pattern):
                name = path.relative_to(root).as_posix()
                if path.is_file() and not path.is_symlink() and is_shared(name):
                    try:
                        found[name] = TextFile.read(path).text
                    except (UnicodeDecodeError, OSError):
                        continue  # a file that cannot be read is left alone and not shared
        return found

    def read_commit(self, commit: str) -> dict[str, str]:
        if not commit:
            return {}
        if commit in self._read:
            return dict(self._read[commit])
        names = {path: blob for path, blob in self.git.files_at(commit).items() if is_shared(path)}
        blobs = self.git.blobs(list(names.values()))
        found = {}
        for path, blob in names.items():
            try:
                found[path] = blobs[blob].decode("utf-8").lstrip("\ufeff").replace("\r\n", "\n")
            except UnicodeDecodeError:
                continue
        if len(self._read) > 8:
            self._read.clear()
        self._read[commit] = found
        return dict(found)

    def _commit(self, parents: list[str], files: dict[str, str], old: dict[str, str], message: str) -> str:
        """Make a commit from the first parent with these shared files. Nothing in the folder or its index changes."""
        handle, index = tempfile.mkstemp(prefix="spec-desk-index-")
        os.close(handle)
        os.unlink(index)
        extra = {"GIT_INDEX_FILE": index}
        try:
            if parents:
                self.git.run("read-tree", parents[0], extra=extra)
            else:
                self.git.run("read-tree", "--empty", extra=extra)
            lines = []
            for path, text in files.items():
                if old.get(path) != text:
                    blob = self.git.run("hash-object", "-w", "--stdin", send=text).strip()
                    lines.append(f"100644 {blob}\t{path}")
            for path in old.keys() - files.keys():
                lines.append(f"0 {'0' * 40}\t{path}")
            if lines:
                self.git.run("update-index", "-z", "--index-info", send="\0".join(lines) + "\0", extra=extra)
            tree = self.git.run("write-tree", extra=extra).strip()
        finally:
            for name in (index, index + ".lock"):
                if os.path.exists(name):
                    os.unlink(name)
        arguments = ["commit-tree", tree]
        for parent in parents:
            arguments += ["-p", parent]
        return self.git.run(*arguments, send=message).strip()

    def _message(self, files: dict[str, str], old: dict[str, str]) -> str:
        names = sorted(path for path in files.keys() | old.keys() if files.get(path) != old.get(path))
        documents = [name for name in names if name.endswith(".md")] or names
        shown = ", ".join(documents[:3]) + (f" and {len(documents) - 3} more" if len(documents) > 3 else "")
        return f"Spec Desk: save {shown}\n\nSaved by Spec Desk for {self.git.name or 'somebody'}.\n"

    # Sharing

    def sync(self, push: bool = True) -> Status:
        """Save what changed here, join it with what others changed, and share it."""
        with self.lock:
            try:
                self._sync(push)
            except GitError as error:
                self.status.state = "waiting"
                self.status.message = f"Saved on this computer. Sharing did not work: {_plain(error)}"
            return self.status

    def _sync(self, push: bool) -> None:
        branch = self.git.branch
        before = self.recall("branch")
        if before and before != branch and self._moved():
            self.status.state = "paused"
            self.status.message = (f"This folder went from the branch {before} to {branch}, and the specs there are "
                                   "different. Sharing is paused so that nothing is mixed up.")
            return
        self.remember("branch", branch)
        remote, online = self.git.remote, True
        if remote:
            online = self._fetch(remote)
        for _ in range(6):
            team = self._join(self.git.commit_of(f"refs/remotes/{remote}/{BRANCH}") if remote else "")
            if not remote:
                self.status.state, self.status.message = "local", "This project has no remote, so it is saved on this computer only."
                return
            if not online:
                self.status.state = "waiting"
                self.status.message = "No connection to GitHub. Everything is saved here and is shared later."
                return
            if not push or team == self.git.commit_of(f"refs/remotes/{remote}/{BRANCH}"):
                break
            refused = self._push(remote, team)
            if not refused:
                break
            if refused == "read-only":
                self.status.state = "read-only"
                self.status.message = "You can read this project, but GitHub does not let you write to it."
                return
            if not self._fetch(remote):
                online = False
        else:
            self.status.state, self.status.message = "waiting", "Others are saving at the same time. Trying again soon."
            return
        self.status.state, self.status.message = "shared", "Everything is shared with the team."

    def _fetch(self, remote: str) -> bool:
        refs = f"+refs/heads/{BRANCH}:refs/remotes/{remote}/{BRANCH}"
        try:
            self.git.run("fetch", "--quiet", "--no-tags", "--no-write-fetch-head", remote, refs, timeout=60)
            return True
        except GitError as error:
            return "couldn't find remote ref" in error.output.lower() or "no such ref" in error.output.lower()

    def _push(self, remote: str, commit: str) -> str:
        try:
            self.git.run("push", "--quiet", remote, f"{commit}:refs/heads/{BRANCH}", timeout=60)
        except GitError as error:
            text = error.output.lower()
            if "non-fast-forward" in text or "fetch first" in text or "cannot lock ref" in text or "stale info" in text:
                return "behind"
            if "403" in text or "permission" in text or "denied" in text or "read-only" in text or "protected" in text:
                return "read-only"
            raise
        self.git.run("update-ref", f"refs/remotes/{remote}/{BRANCH}", commit)
        return ""

    def _moved(self) -> bool:
        return self.read_folder() != self.read_commit(self.git.commit_of(FOLDER))

    def go_on_with_branch(self) -> Status:
        """After a switch of branches: files that are clean on the new branch take the team's words."""
        with self.lock:
            head, folder = self.read_commit(self.git.commit_of("HEAD")), self.read_folder()
            team = self.read_commit(self.git.commit_of(TEAM))
            for path, text in team.items():
                if folder.get(path) != text and folder.get(path) == head.get(path):
                    write_text(self.git.folder / path, text)
            self.remember("branch", self.git.branch)
            return self.sync()

    def _join(self, theirs: str) -> str:
        """Bring the folder, this computer's commits and the team's commits together. Returns the joined commit."""
        folder_at, team = self.git.commit_of(FOLDER), self.git.commit_of(TEAM)
        for _ in range(5):
            now = self.read_folder()
            known = self.read_commit(folder_at)
            first = not folder_at
            clashes: list[dict] = []
            if first:
                known, now_team = self._first(now, theirs)
                mine = now_team
            elif now != known:
                mine = self._commit([folder_at], now, known, self._message(now, known))
            else:
                mine = folder_at
            if team and team != folder_at and not self._contains(mine, team):
                mine = self._merge(mine, team, clashes)
            if theirs and not self._contains(mine, theirs):
                mine = theirs if self._contains(theirs, mine) else self._merge(mine, theirs, clashes)
            mine = self._say_hello(mine)
            result = self.read_commit(mine)
            if self.read_folder() != now:
                continue  # somebody saved in the meantime: look again before writing anything
            self.status.changed = sorted(p for p in result.keys() | now.keys() if result.get(p) != now.get(p))
            for path in self.status.changed:
                target = self.git.folder / path
                if path in result:
                    write_text(target, result[path])
                elif target.exists():
                    target.unlink()
            self.git.run("update-ref", TEAM, mine)
            self.git.run("update-ref", FOLDER, mine)
            return mine
        raise GitError(["join"], "the files keep changing, trying again soon")

    def _say_hello(self, commit: str) -> str:
        """The first time a person opens a shared project, an empty commit tells the others that they are there."""
        name = self.git.name
        if not name or not self.git.remote or self.recall("hello") == name:
            return commit
        if name not in self.git.ask("log", "--format=%an", "-n", "500", commit, "--", "specs", "product").split("\n"):
            commit = self.git.run("commit-tree", f"{commit}^{{tree}}", "-p", commit, send=f"Spec Desk: {name} joined\n").strip()
        self.remember("hello", name)
        return commit

    def _contains(self, commit: str, older: str) -> bool:
        if commit == older:
            return True
        try:
            self.git.run("merge-base", "--is-ancestor", older, commit)
            return True
        except GitError:
            return False

    def _first(self, now: dict[str, str], theirs: str) -> tuple[dict[str, str], str]:
        """The first time in this folder. Older words here are not a change, they just have not been updated yet."""
        if not theirs:
            start = self.git.main_commit(self.git.remote)
            old = self.read_commit(start)
            return old, self._commit([start] if start else [], now, old, "Spec Desk: start\n\n" + self._message(now, old))
        team = self.read_commit(theirs)
        head = self.git.commit_of("HEAD")
        both = self.git.ask("merge-base", head, theirs) if head else ""
        base = self.read_commit(both)
        for path, text in now.items():
            if path in team and team[path] != text and self._was_once(theirs, path, text):
                base[path] = text
        known = {path: base.get(path, team.get(path, "")) for path in team}
        merged = dict(team)
        found: list[dict] = []
        for path, text in now.items():
            if path not in team:
                merged[path] = text
            elif team[path] != text and known[path] != text:
                merged.update(self._merge_file(path, base.get(path, ""), text, team[path], ("here", "the team"), found))
        merged.update(_records(found))
        merged = self._rebuilt(merged)
        if merged == team:
            return team, theirs
        return team, self._commit([theirs], merged, team, self._message(merged, team))

    def _was_once(self, commit: str, path: str, text: str) -> bool:
        """True when the team's branch had exactly these words earlier."""
        commits = self.git.ask("log", "--format=%H", "-n", "200", commit, "--", path).split()
        return any((self.git.file_at(c, path) or b"").decode("utf-8", "replace").replace("\r\n", "\n") == text for c in commits)

    def _merge(self, ours: str, theirs: str, clashes: list[dict]) -> str:
        base_at = self.git.ask("merge-base", ours, theirs)
        base, mine, other = self.read_commit(base_at), self.read_commit(ours), self.read_commit(theirs)
        merged: dict[str, str] = {}
        for path in sorted(base.keys() | mine.keys() | other.keys()):
            b, m, o = base.get(path), mine.get(path), other.get(path)
            if m == o or o == b:
                text = m
            elif m == b:
                text = o
            elif m is None or o is None:
                text = m if m is not None else o  # one side deleted what the other changed: the words stay
            else:
                people = (self._who(ours, base_at, path), self._who(theirs, base_at, path))
                merged.update(self._merge_file(path, b or "", m, o, people, clashes))
                continue
            if text is not None:
                merged[path] = text
        merged.update({path: text for path, text in _records(clashes).items() if path not in merged})
        merged = self._rebuilt(merged)
        # The commit starts from the team's tree, so that files outside the shared ones come from there.
        commit = self._commit([theirs, ours], merged, other, "Spec Desk: join changes\n")
        return commit

    def _who(self, commit: str, since: str, path: str) -> str:
        scope = f"{since}..{commit}" if since else commit
        return self.git.ask("log", "-1", "--no-merges", "--format=%an", scope, "--", path) or "somebody"

    def _merge_file(self, path: str, base: str, mine: str, other: str, people: tuple[str, str],
                    found: list[dict]) -> dict[str, str]:
        if path.endswith("approvals.md"):
            return {path: merge_rows(base, mine, other)}
        if path.endswith(".json"):
            return {path: merge_json(base, mine, other)}
        if path in GENERATED:  # the tables at the end are made again from the records, so they never clash
            base, mine, other = (_without_table(text) for text in (base, mine, other))
        text, clashes = merge_text(base, mine, other)
        for clash in clashes:
            found.append({"path": path, "clash": clash, "people": people})
        return {path: text}

    def _rebuilt(self, files: dict[str, str]) -> dict[str, str]:
        return self.rebuild(files) if self.rebuild else files


def _records(found: list[dict]) -> dict[str, str]:
    """A file for each line with two versions, so that nothing is lost and somebody can choose."""
    files = {}
    for one in found:
        clash: Clash = one["clash"]
        record: Record = clash_record(one["path"], clash.base, clash.ours, clash.theirs, clash.before, one["people"])
        folder = one["path"].rsplit("/", 1)[0] if one["path"].startswith("specs/") else "product"
        files[f"{folder}/desk/clash-{record['id']}.json"] = json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    return files


def _plain(error: GitError) -> str:
    text = error.output.splitlines()
    shown = next((line for line in text if line.lower().startswith(("fatal", "error", "remote"))), text[0] if text else "")
    return shown[:240] or "Git gave no reason"
