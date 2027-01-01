"""The readable tables in product/requirements.md and product/features.md. They are made from the small records."""

from __future__ import annotations

import json

from .document import Document, one_line
from .records import Record

TABLE = "<!-- Spec Desk writes the part below this line. Change it on the page. -->"
REQUIREMENTS = "requirements.md"
FEATURES = "features.md"
HEADS = {
    REQUIREMENTS: "# Requirements\n\nWhat the team wants and has agreed on. Spec Desk keeps this list. Each line is talked through on the "
                  "page.\n\n## The list\n",
    FEATURES: "# Features\n\nEach feature can be built and tested alone. Only the next one becomes a full spec.\n\n## The list\n",
    "changes.md": "# What changes in the existing program\n\nFor each requirement that changes something: today, after, and what must "
                  "stay the same.\n",
}


def _cell(text: str, most: int = 200) -> str:
    text = one_line(text).replace("|", "\\|").replace("<", "&lt;")
    return text if len(text) <= most else text[: most - 3] + "..."


def _table(name: str, records: dict[str, Record], document: Document) -> str:
    rows = []
    items = [i for i in document.items if i.kind in ("requirement", "feature")]
    if not items:
        return ""
    if name == REQUIREMENTS:
        rows += ["| ID | Original words | From | Example | Feature |", "|---|---|---|---|---|"]
        for item in items:
            record = records.get(item.key, {})
            origins = record.get("origins", [])
            quotes = "; ".join(f"\"{o['text']}\"" for o in origins)
            sources = ", ".join(dict.fromkeys(o["source"] + (f", line {o['line']}" if o.get("line") else "") for o in origins))
            rows.append(f"| {item.id} | {_cell(quotes)} | {_cell(sources)} | {_cell(record.get('example', ''))} | {record.get('feature', '')} |")
    else:
        rows += ["| Order | ID | Requirements | Needs first | State |", "|---|---|---|---|---|"]
        for at, item in enumerate(sorted(items, key=lambda i: records.get(i.key, {}).get("order", 999)), 1):
            record = records.get(item.key, {})
            rows.append(f"| {at} | {item.id} | {', '.join(record.get('requirements', []))} | {', '.join(record.get('needs', [])) or 'nothing'} "
                        f"| {'Started: specs/' + record['started'] if record.get('started') else 'Not started'} |")
    return f"\n{TABLE}\n\n## Where they come from and where they go\n\n" + "\n".join(rows) + "\n"


def with_table(name: str, text: str, records: list[Record]) -> str:
    body = text.split(TABLE)[0].rstrip("\n") + "\n"
    stem = name.removesuffix(".md")
    mine = {r["key"]: r for r in records if r.get("kind") == "item" and r.get("document") == name and r["id"].startswith(stem)}
    return body + _table(name, mine, Document.from_text(name, body))


def rebuild_files(files: dict[str, str]) -> dict[str, str]:
    """After two people's work was joined, make the tables again from the joined records."""
    records = []
    for path, text in files.items():
        if path.startswith("product/desk/"):
            try:
                records.append(json.loads(text))
            except ValueError:
                continue
    for name in (REQUIREMENTS, FEATURES):
        path = f"product/{name}"
        if path in files:
            files[path] = with_table(name, files[path], records)
    return files
