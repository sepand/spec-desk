"""The private database of this person: open projects, ideas before they are shared, what was read, and the log."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def home() -> Path:
    """Where the app keeps its own data on this computer."""
    if os.environ.get("SPEC_DESK_HOME"):
        return Path(os.environ["SPEC_DESK_HOME"])
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "spec-desk"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "spec-desk"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "spec-desk"


class Store:
    def __init__(self, folder: Path | None = None):
        self.folder = folder or home()
        self.folder.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.folder / "spec-desk.sqlite", check_same_thread=False, timeout=15)
        with self._lock, self._db:
            self._db.executescript("""
                CREATE TABLE IF NOT EXISTS projects (path TEXT PRIMARY KEY, added TEXT);
                CREATE TABLE IF NOT EXISTS notes (name TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE IF NOT EXISTS ideas (id TEXT PRIMARY KEY, project TEXT, changed TEXT, value TEXT);
                CREATE TABLE IF NOT EXISTS log (at TEXT, project TEXT, feature TEXT, who TEXT, what TEXT, detail TEXT);
            """)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def _rows(self, query: str, *values) -> list[tuple]:
        with self._lock:
            return self._db.execute(query, values).fetchall()

    def _write(self, query: str, *values) -> None:
        with self._lock, self._db:
            self._db.execute(query, values)

    # Projects

    def projects(self) -> list[str]:
        return [row[0] for row in self._rows("SELECT path FROM projects ORDER BY added, rowid")]

    def add_project(self, path: str) -> None:
        self._write("INSERT OR IGNORE INTO projects VALUES (?, ?)", path, now())

    def remove_project(self, path: str) -> None:
        self._write("DELETE FROM projects WHERE path = ?", path)

    # Small notes, such as what was read last

    def get(self, name: str, otherwise=None):
        rows = self._rows("SELECT value FROM notes WHERE name = ?", name)
        return json.loads(rows[0][0]) if rows else otherwise

    def put(self, name: str, value) -> None:
        self._write("INSERT INTO notes VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET value = excluded.value",
                    name, json.dumps(value, ensure_ascii=False))

    # Private ideas

    def ideas(self, project: str) -> list[dict]:
        return [json.loads(row[0]) for row in
                self._rows("SELECT value FROM ideas WHERE project = ? ORDER BY changed DESC", project)]

    def idea(self, identity: str) -> dict | None:
        rows = self._rows("SELECT value FROM ideas WHERE id = ?", identity)
        return json.loads(rows[0][0]) if rows else None

    def save_idea(self, project: str, idea: dict) -> None:
        self._write("INSERT INTO ideas VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET changed = excluded.changed, "
                    "value = excluded.value", idea["id"], project, now(), json.dumps(idea, ensure_ascii=False))

    def remove_idea(self, identity: str) -> None:
        self._write("DELETE FROM ideas WHERE id = ?", identity)

    # The log of this computer

    def log(self, project: str, feature: str, who: str, what: str, detail: str = "") -> None:
        self._write("INSERT INTO log VALUES (?, ?, ?, ?, ?, ?)", now(), project, feature, who, what, detail)

    def logged(self, project: str, feature: str = "") -> list[dict]:
        rows = self._rows("SELECT at, feature, who, what, detail FROM log WHERE project = ? ORDER BY at DESC LIMIT 500",
                          project)
        return [dict(zip(("at", "feature", "who", "what", "detail"), row)) for row in rows
                if not feature or row[1] in ("", feature)]
