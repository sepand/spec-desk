"""The small files that hold what belongs to one item, and how two versions of them are joined."""

from __future__ import annotations

import hashlib
import json
import uuid

Record = dict


def short_id(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:10]


def new_id() -> str:
    return uuid.uuid4().hex[:10]


def dump(record: Record) -> str:
    return json.dumps(record, ensure_ascii=False, indent=2) + "\n"


def clash_record(path: str, base: list[str], ours: list[str], theirs: list[str], before: str,
                 people: tuple[str, str]) -> Record:
    texts = sorted([("\n".join(ours), people[0]), ("\n".join(theirs), people[1])])
    return {
        "id": short_id(path, "\n".join(base), *[text for text, _ in texts]), "kind": "clash",
        "document": path.rsplit("/", 1)[-1], "state": "open", "base": "\n".join(base), "before": before,
        "versions": [{"text": text, "by": who} for text, who in texts],
    }


def merge_rows(base: str, mine: str, other: str) -> str:
    """Approvals only ever grow. Every row of both sides stays, in the order of time."""
    def rows(text: str) -> tuple[list[str], list[str]]:
        lines = text.rstrip("\n").split("\n")
        at = next((i for i, line in enumerate(lines) if line.startswith("|--") or line.startswith("| --")), None)
        return (lines, []) if at is None else (lines[: at + 1], lines[at + 1:])

    head, mine_rows = rows(mine)
    other_head, other_rows = rows(other)
    joined = list(dict.fromkeys([*mine_rows, *other_rows]))
    in_time = sorted([row for row in joined if row.startswith("|")], key=lambda row: row.rstrip("| ").rsplit("|", 1)[-1])
    return "\n".join([*(head or other_head), *in_time, *[row for row in joined if not row.startswith("|")]]) + "\n"


def merge_json(base: str, mine: str, other: str) -> str:
    """Join two versions of a record. Lists of things with an ID keep all of them, and newer fields count."""
    try:
        b = json.loads(base) if base.strip() else {}
        m, o = json.loads(mine), json.loads(other)
    except ValueError:
        return mine
    if not (isinstance(m, dict) and isinstance(o, dict)):
        return mine
    return dump(_join(b if isinstance(b, dict) else {}, m, o))


def _join(base: dict, mine: dict, other: dict) -> dict:
    newer, older = (mine, other) if mine.get("changed", "") >= other.get("changed", "") else (other, mine)
    result = {}
    for name in [*mine, *[name for name in other if name not in mine]]:
        b, m, o = base.get(name), mine.get(name), other.get(name)
        if m == o or o == b:
            value = m
        elif m == b:
            value = o
        elif isinstance(m, list) and isinstance(o, list) and all(isinstance(x, dict) and "id" in x for x in m + o):
            value = _join_lists(b if isinstance(b, list) else [], m, o)
        elif isinstance(m, dict) and isinstance(o, dict):
            value = _join(b if isinstance(b, dict) else {}, m, o)
        else:
            value = newer.get(name) if name in newer else older.get(name)
        if value is not None:
            result[name] = value
    # Two people who talk about one line at the same time: it is agreed only when both sides say so.
    if "messages" in result and {mine.get("state"), other.get("state")} & {"not agreed"} and mine.get("words") != other.get("words"):
        result["state"] = "not agreed"
    return result


def _join_lists(base: list[dict], mine: list[dict], other: list[dict]) -> list[dict]:
    b, m, o = ({one["id"]: one for one in side} for side in (base, mine, other))
    gone = {i for i in b if i not in m or i not in o}
    order = [one["id"] for one in mine] + [one["id"] for one in other if one["id"] not in m]
    joined = []
    for i in order:
        if i in gone and (m.get(i, b.get(i)) == b.get(i)) and (o.get(i, b.get(i)) == b.get(i)):
            continue
        if i in m and i in o:
            joined.append(_join(b.get(i, {}), m[i], o[i]) if m[i] != o[i] else m[i])
        else:
            joined.append(m.get(i) or o[i])
    if all("at" in one for one in joined):
        joined.sort(key=lambda one: one["at"])
    return joined
