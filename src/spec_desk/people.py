"""Who uses the app and who is on the team. Names come from Git and GitHub, never from the page."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import time

from .git import Git, GitError
from .textfile import TextFile


class GitHub:
    """The GitHub command line tool of this person, when it is installed. The app works without it."""

    def __init__(self, git: Git, program: str = "gh"):
        self.git = git
        self.program = program

    @property
    def repository(self) -> str:
        address = self.git.look("remote", "get-url", self.git.remote) if self.git.remote else ""
        match = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$", address)
        return match.group(1) if match else ""

    def _ask(self, path: str):
        program = shutil.which(self.program)
        if not program or not self.repository:
            return None
        try:
            done = subprocess.run([program, "api", path], capture_output=True, text=True, encoding="utf-8", timeout=15,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return json.loads(done.stdout) if done.returncode == 0 else None
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None

    def team(self) -> dict | None:
        """Who can write to the repository, by GitHub name, or None when GitHub does not say."""
        people = self._ask(f"repos/{self.repository}/collaborators?permission=push&per_page=100")
        about = self._ask(f"repos/{self.repository}")
        if about is None:
            return None
        return {"count": len(people) if isinstance(people, list) else None,
                "can_write": bool(about.get("permissions", {}).get("push", True))}


class People:
    def __init__(self, git: Git, store, github: GitHub | None = None):
        self.git = git
        self.store = store
        self.github = github or GitHub(git)
        self._blame: dict[tuple, list[str]] = {}
        self._seen: dict[tuple, list[str]] = {}
        self._started: dict[tuple, str] = {}

    @property
    def me(self) -> str:
        return self.git.name

    def seen(self) -> list[str]:
        """Everybody whose name stands in the shared history of the specs, with this person first."""
        names = [self.me] if self.me else []
        remote = self.git.remote
        refs = [self.git.seen_commit(ref) for ref in ("refs/spec-desk/team", f"refs/remotes/{remote}/spec-desk", "HEAD")]
        key = (*refs, names[0] if names else "")
        if key in self._seen:
            return self._seen[key]
        for commit in dict.fromkeys([*refs, self.git.main_commit(remote)]):
            if commit:
                names += self.git.ask("log", "--no-merges", "--format=%an", "-n", "500", commit, "--", "specs", "product").split("\n")
                # Somebody who opened the project and has not written anything yet has a commit that says so.
                names += self.git.ask("log", "--format=%an", "--grep=^Spec Desk: .* joined", "-n", "100", commit).split("\n")
        self._seen = {key: [name for name in dict.fromkeys(names) if name]}
        return self._seen[key]

    def about(self) -> dict:
        """The team as GitHub sees it. Asked at most every 10 minutes."""
        key = f"team:{self.git.folder}"
        kept = self.store.get(key)
        if not kept or time.time() - kept["asked"] > 600:
            kept = {"asked": time.time(), "team": self.github.team()}
            self.store.put(key, kept)
        return kept["team"] or {"count": None, "can_write": True}

    def alone(self) -> bool:
        """True when nobody else can write to the project, so that this person may approve alone."""
        count = self.about()["count"]
        others = len(self.seen()) > 1
        return not others if count is None else count <= 1 and not others

    def writers(self, path: str) -> list[str]:
        """Who wrote each line of a file in the working folder. Lines that are not shared yet are this person's."""
        commit = self.git.seen_commit("refs/spec-desk/folder") or self.git.seen_commit("HEAD")
        target = self.git.folder / path
        if not commit or not target.exists():
            return []
        key = (commit, path, target.stat().st_mtime_ns)
        if key not in self._blame:
            if len(self._blame) > 200:
                self._blame.clear()
            try:
                text = TextFile.read(target).text  # with line feeds, so that Windows line endings are no change
                out = self.git.run("blame", "--line-porcelain", "--contents", "-", commit, "--", path, send=text)
            except GitError:
                out = ""
            names = [line[7:] for line in out.split("\n") if line.startswith("author ")]
            self._blame[key] = [self.me if name in ("External file (--contents)", "Not Committed Yet") else name for name in names]
        return self._blame[key]

    def starter(self, path: str) -> str:
        """Who created a document."""
        for ref in ("refs/spec-desk/team", "HEAD"):
            commit = self.git.seen_commit(ref)
            if commit and (commit, path) not in self._started:
                self._started[commit, path] = self.git.ask("log", "--no-merges", "--diff-filter=A", "--format=%an", commit, "--", path).split("\n")[-1]
            if commit and self._started[commit, path]:
                return self._started[commit, path]
        return self.me
