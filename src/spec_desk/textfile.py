"""Read and write text files without changing anything that was not asked for.

A person on Windows may have CRLF line endings, a file may mix both kinds, and a file may start with
a byte order mark. All of that stays as it is when one line changes.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

_LINE = re.compile(r"([^\r\n]*)(\r\n|\n|\r|$)")
BOM = "\ufeff"


class TextFile:
    """A text as lines and the line ending of each one."""

    def __init__(self, raw: str):
        self.bom = raw.startswith(BOM)
        if self.bom:
            raw = raw[1:]
        self.lines: list[str] = []
        self.ends: list[str] = []
        for match in _LINE.finditer(raw):
            text, end = match.groups()
            if not text and not end:
                continue
            self.lines.append(text)
            self.ends.append(end)

    @classmethod
    def read(cls, path: Path) -> "TextFile":
        return cls(path.read_bytes().decode("utf-8"))

    @property
    def text(self) -> str:
        """The text with plain line feeds, for reading and comparing."""
        return "\n".join(self.lines) + ("\n" if self.ends and self.ends[-1] else "")

    @property
    def raw(self) -> str:
        body = "".join(line + end for line, end in zip(self.lines, self.ends))
        return (BOM if self.bom else "") + body

    def usual_end(self) -> str:
        crlf = sum(1 for end in self.ends if end == "\r\n")
        return "\r\n" if crlf * 2 > len(self.ends) else "\n"

    def replace(self, start: int, stop: int, new_lines: list[str]) -> None:
        """Put new lines in the place of lines start to stop. Every other line stays byte for byte."""
        usual = self.usual_end()
        old_ends = self.ends[start:stop]
        ends = [old_ends[i] if i < len(old_ends) else usual for i in range(len(new_lines))]
        at_end = stop >= len(self.lines)
        if new_lines and not at_end:
            ends = [end or usual for end in ends]
        if new_lines and at_end and len(new_lines) > 1:
            ends = [end or usual for end in ends[:-1]] + [ends[-1]]
        if start == len(self.lines) and start and not self.ends[start - 1]:
            self.ends[start - 1] = usual
        self.lines[start:stop] = new_lines
        self.ends[start:stop] = ends

    def write(self, path: Path) -> None:
        write_bytes(path, self.raw.encode("utf-8"))


def write_bytes(path: Path, data: bytes) -> None:
    """Write a file in one step, so that a stop halfway never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=".spec-desk-")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
        for attempt in range(20):
            try:
                os.replace(name, path)
                return
            except PermissionError:  # Windows: another program has the file open for a moment
                if attempt == 19:
                    raise
                import time

                time.sleep(0.05)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def write_text(path: Path, text: str) -> None:
    """Write a whole text. An existing file keeps its kind of line ending."""
    text = text.replace("\r\n", "\n")
    if path.exists():
        old = TextFile.read(path)
        if old.text == text:
            return
        if old.usual_end() == "\r\n":
            text = text.replace("\n", "\r\n")
        if old.bom:
            text = BOM + text
    write_bytes(path, text.encode("utf-8"))
