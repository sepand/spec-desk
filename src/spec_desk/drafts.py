"""Make a draft spec in Spec Kit's format from agreed requirements."""

from __future__ import annotations

import re

from .agent import AgentUnavailable
from .document import one_line
from .project import Problem, Project
from .store import now
from .textfile import write_text


def next_folder(project: Project, title: str) -> str:
    from .lists import slug

    taken = [int(m.group(1)) for name in project.features() if (m := re.match(r"(\d+)-", name))]
    return f"{max(taken, default=0) + 1:03d}-{slug(title, 36)}"


def _scenarios(project: Project, requirements: list[dict]) -> dict[str, tuple[str, str, str]]:
    """Given, when and then for each requirement, from its agreed example."""
    with_example = [r for r in requirements if r["example"]]
    found = {}
    try:
        answer = project.agent.ask("scenarios", {"requirements": [
            {"id": r["id"], "text": r["words"], "example": r["example"]} for r in with_example]}) if with_example else {"scenarios": []}
        for one in answer["scenarios"]:
            if all(one[name].strip() for name in ("given", "when", "then")):
                found[one["id"]] = tuple(one_line(one[name]).rstrip(".") for name in ("given", "when", "then"))
    except AgentUnavailable:
        pass  # without an agent, the example itself becomes the scenario
    for r in requirements:
        if r["id"] not in found:
            found[r["id"]] = ("the normal case", "this is tried", one_line(r["example"] or r["words"]).rstrip("."))
    return found


def draft_spec(project: Project, title: str, result: str, requirements: list[dict], *, stays: list[dict] = (), original: str = "",
               source: str = "", folder: str = "", stories: list[dict] = ()) -> str:
    """Write specs/NNN-title/spec.md. Each requirement: id, words, example, origins. Returns the folder name."""
    if not requirements and not stories:
        raise Problem("Choose at least one requirement first.")
    folder = folder or next_folder(project, title)
    path = project.folder / "specs" / folder / "spec.md"
    if path.exists():
        raise Problem(f"specs/{folder} exists already. Nothing was written.")
    scenarios = _scenarios(project, requirements)
    day = now()[:10]
    lines = [f"# Feature Specification: {one_line(title)}", "", f"**Feature Branch**: `{folder}`", "", f"**Created**: {day}", "", "**Status**: Draft", "",
             f"**Input**: {source or 'Requirements that were talked through in Spec Desk'}", "", "## User Scenarios & Testing *(mandatory)*", ""]
    if stories:
        for number, story in enumerate(stories, 1):
            lines += [f"### User Story {number} - {one_line(story['title'])} (Priority: P{min(number, 3)})", "", one_line(story["text"] or story["title"]), ""]
            if story.get("scenarios"):
                lines += ["**Acceptance Scenarios**:", "", *[f"{n}. {one_line(s)}" for n, s in enumerate(story["scenarios"], 1)], ""]
    if requirements:
        number = len(stories) + 1
        lines += [f"### User Story {number} - {one_line(title)} (Priority: P1)", "", one_line(result) or one_line(title), "",
                  "**Why this priority**: It was chosen as the next feature.", "", "**Independent Test**: Go through the scenarios below with made-up data.", "",
                  "**Acceptance Scenarios**:", ""]
        for at, r in enumerate(requirements, 1):
            given, when, then = scenarios[r["id"]]
            lines.append(f"{at}. **Given** {given}, **When** {when}, **Then** {then}.")
        lines.append("")
    if stays:
        lines += [f"### User Story {len(stories) + 2} - What must stay the same (Priority: P1)", "", "This feature changes a program that is in use. These things keep working.", "",
                  "**Acceptance Scenarios**:", ""]
        for at, one in enumerate(stays, 1):
            note = "" if one["tested"] else " (Not covered by a test yet.)"
            lines.append(f"{at}. **Given** the program as it is today, **When** this feature is in use, **Then** {_lower(one['text'])}.{note}")
        lines.append("")
    lines += ["## Requirements *(mandatory)*", "", "### Functional Requirements", ""]
    for at, r in enumerate(requirements, 1):
        lines.append(f"- **FR-{at:03d}**: {one_line(r['words'])}")
    if requirements and any(r["origins"] for r in requirements):
        lines += ["", "## Where These Requirements Come From", "", "| Requirement | In the list | Original words | From |", "|---|---|---|---|"]
        for at, r in enumerate(requirements, 1):
            for origin in r["origins"] or [{"text": "", "source": "", "line": 0}]:
                place = origin["source"] + (f", line {origin['line']}" if origin.get("line") else "")
                if origin["source"].startswith("ideas/"):
                    place = f"[{origin['source']}](../../product/{origin['source']})"
                quote = one_line(origin["text"]).replace("|", "\\|")
                lines.append(f"| FR-{at:03d} | {r['id']} | \"{quote}\" | {place} |")
    if original:
        fence = "~" * max(3, max((len(m) for m in re.findall(r"~+", original)), default=0) + 1)
        lines += ["", "## Original Words", "", f"Exactly as they came in from {source}.", "", fence + "text", *original.split("\n"), fence]
    lines += ["", "## Success Criteria *(mandatory)*", "", "### Measurable Outcomes", "",
              "- **SC-001**: Every acceptance scenario above passes.", "", "## Assumptions", "", "- Nothing was assumed yet."]
    write_text(path, "\n".join(lines) + "\n")
    project.forget()
    project.start_of(folder, "spec.md")
    return folder


def _lower(text: str) -> str:
    text = one_line(text).rstrip(".")
    return text[:1].lower() + text[1:]
