"""What an agent may hand in: a suggestion or a hint at unclear words. Neither changes a document."""

from __future__ import annotations

import re

from .document import one_line, words
from .project import NAMES, Problem, Project
from .records import new_id
from .secrets_check import find_secret
from .store import now


def _find(project: Project, feature: str, name: str, item: str):
    document = project.document(feature, name)
    found = document.by_id(item) or document.find(item.lower())
    if not found or not found.spoken:
        known = ", ".join(i.id for i in document.items if i.id)[:600]
        raise Problem(f'There is no item "{item}" in {name} of {feature}. These exist: {known}.')
    return found


def suggest(project: Project, agent: str, feature: str, name: str, item: str, new_words: str, reason: str) -> dict:
    """Keep a suggested change until a person accepts or declines it."""
    found = _find(project, feature, name, item)
    new_words, reason = new_words.strip(), one_line(reason)[:600]
    prefix = re.match(rf"^\s*(?:[-*]\s+)?(?:\[[ xX]\]\s+)?\**{re.escape(found.id)}\**\s*:?\s*", new_words) if found.id else None
    if prefix:
        new_words = new_words[prefix.end():]
    if not new_words:
        raise Problem("The suggestion is empty. Nothing was saved.")
    if words(new_words) == words(found.body):
        raise Problem("The suggestion is the same as the current words. Nothing was saved.")
    if not reason:
        raise Problem("Give a reason, so that a person can decide. Nothing was saved.")
    if find_secret(new_words + " " + reason):
        raise Problem("The suggestion looks like it holds a key or a password. Nothing was saved.")
    if len(new_words) > 4000:
        raise Problem("The suggestion is too long. Suggest a change for one item at a time. Nothing was saved.")
    record = {"id": new_id(), "kind": "suggestion", "state": "open", "document": name if name.endswith(".md") else f"{name}.md", "key": found.key, "item_id": found.id,
              "old": found.body, "new": new_words, "reason": reason, "agent": one_line(agent)[:80] or "An agent", "by": project.me, "at": now()}
    with project.lock:
        project.save(feature, record)
    return record


def report_unclear(project: Project, agent: str, feature: str, item: str, phrase: str, readings: list[str], why: str) -> dict:
    """Keep a hint at words that can be read in two ways. It becomes a question for the writer of the line."""
    found = _find(project, feature, "spec.md", item)
    readings = [one_line(r)[:300] for r in readings if r.strip()][:3]
    if not phrase.strip() or phrase not in found.body:
        raise Problem("Quote the exact words from the item. Nothing was saved.")
    if len(readings) < 2:
        raise Problem("Give at least two things that somebody could build from these words. Nothing was saved.")
    body = found.body
    one = {"item_id": found.id, "line": words(body), "rule": "open choice", "phrase": phrase, "why": one_line(why)[:300] or "An agent can read this in two ways.",
           "readings": readings, "weight": 2,
           "answers": [{"label": r, "why": "One of the two readings. Change the words in the next step if you like.", "wording": f"{body.rstrip('.')}. This means: {r.rstrip('.')}."} for r in readings]}
    record = {"id": new_id(), "kind": "findings", "agent": one_line(agent)[:80] or "An agent", "by": project.me, "at": now(), "items": [one]}
    with project.lock:
        project.save(feature, record)
    return record


STATES = {name: NAMES[name] for name in ("spec.md", "plan.md", "tasks.md")}
