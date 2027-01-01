"""The person's own Git, called as a command. No password or key passes through the app."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path


class GitError(Exception):
    def __init__(self, command: list[str], output: str):
        self.output = output.strip()
        super().__init__(f"git {command[0] if command else ''}: {self.output}")


class Git:
    #: How long an answer to `look` may be reused, in seconds.
    FRESH = 2.0

    def __init__(self, folder: Path | str):
        self.folder = Path(folder)
        self._kept: dict[tuple, tuple[float, str]] = {}

    def bytes(self, *arguments: str, send: bytes | None = None, extra: dict | None = None, timeout: int = 60) -> bytes:
        environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C", **(extra or {})}
        try:
            done = subprocess.run(
                ["git", "-c", "core.quotepath=off", "-c", "core.longpaths=true", *arguments], cwd=self.folder, input=send,
                stdin=subprocess.DEVNULL if send is None else None, capture_output=True, env=environment, timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            raise GitError(list(arguments), "it took too long") from None
        except FileNotFoundError:
            raise GitError(list(arguments), "Git is not installed, or the folder is gone") from None
        if done.returncode:
            raise GitError(list(arguments), (done.stderr or done.stdout).decode("utf-8", "replace"))
        return done.stdout

    def run(self, *arguments: str, send: str | None = None, extra: dict | None = None, timeout: int = 60) -> str:
        sent = None if send is None else send.encode("utf-8")
        return self.bytes(*arguments, send=sent, extra=extra, timeout=timeout).decode("utf-8", "replace")

    def ask(self, *arguments: str, otherwise: str = "") -> str:
        """Like run, for a question that may have no answer."""
        try:
            return self.run(*arguments).strip()
        except GitError:
            return otherwise

    def look(self, *arguments: str) -> str:
        """Like ask, for showing a page. Starting Git is slow on Windows, so an answer is used again for 2 seconds."""
        at, answer = self._kept.get(arguments, (0.0, ""))
        if time.monotonic() - at > self.FRESH:
            answer = self.ask(*arguments)
            self._kept[arguments] = (time.monotonic(), answer)
        return answer

    def look_again(self) -> None:
        """Forget what `look` kept, because something has changed."""
        self._kept.clear()

    def seen_commit(self, ref: str) -> str:
        return self.look("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")

    def commit_of(self, ref: str) -> str:
        return self.ask("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")

    def file_at(self, commit: str, path: str) -> bytes | None:
        try:
            return self.bytes("cat-file", "blob", f"{commit}:{path}")
        except GitError:
            return None

    def files_at(self, commit: str) -> dict[str, str]:
        """Path and blob ID of every file in a commit."""
        found = {}
        for line in self.run("ls-tree", "-r", "-z", commit).split("\0"):
            if line:
                about, path = line.split("\t", 1)
                found[path] = about.split()[2]
        return found

    def blobs(self, names: list[str]) -> dict[str, bytes]:
        """Read many blobs in one go."""
        names = list(dict.fromkeys(names))
        if not names:
            return {}
        out = self.bytes("cat-file", "--batch", send=("\n".join(names) + "\n").encode())
        found, at = {}, 0
        for name in names:
            end = out.index(b"\n", at)
            size = int(out[at:end].split()[2])
            found[name] = out[end + 1 : end + 1 + size]
            at = end + size + 2
        return found

    @property
    def name(self) -> str:
        return self.look("config", "user.name")

    @property
    def email(self) -> str:
        return self.ask("config", "user.email")

    @property
    def remote(self) -> str:
        """The remote that the team shares: origin, or the only one there is."""
        remotes = self.look("remote").split()
        return "origin" if "origin" in remotes else (remotes[0] if len(remotes) == 1 else "")

    @property
    def branch(self) -> str:
        return self.ask("symbolic-ref", "--short", "-q", "HEAD") or self.ask("rev-parse", "HEAD")[:12]

    def main_commit(self, remote: str) -> str:
        """The newest commit of the remote's main branch that this computer knows."""
        if not remote:
            return ""
        head = self.ask("symbolic-ref", "-q", f"refs/remotes/{remote}/HEAD")
        for ref in [head, f"refs/remotes/{remote}/main", f"refs/remotes/{remote}/master"]:
            if ref and self.commit_of(ref):
                return self.commit_of(ref)
        return ""
