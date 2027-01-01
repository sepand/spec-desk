"""Made-up projects for the tests: a small parking app, and a team that shares a bare repository."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from spec_desk.demo_agent import DemoAgent
from spec_desk.desk import Desk, at_once
from spec_desk.people import GitHub, People
from spec_desk.project import Project
from spec_desk.store import Store

SPEC = """# Feature Specification: Visitor parking passes

**Feature Branch**: `001-visitor-passes`

**Created**: 2026-12-01

**Status**: Draft

**Input**: User description: "Visitors need parking passes."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Make a visitor pass (Priority: P1)

A resident makes a pass for a visitor and sees when it ends.

**Acceptance Scenarios**:

1. **Given** a signed-in resident, **When** they enter a plate number and a date, **Then** a visitor pass is created and shown.
2. **Given** a visitor pass, **When** 12 hours have gone by, **Then** the pass is not valid any more.

---

### User Story 2 - Check a plate (Priority: P1)

A guard looks up a plate.

**Acceptance Scenarios**:

1. **Given** a guard at the gate, **When** they look up a plate, **Then** they see one answer: valid, expired or not found.

### Edge Cases

- A home asks for more passes than the limit allows: the pass is refused.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Residents MUST be able to create a visitor pass with a plate number and a date.
- **FR-002**: The system MUST issue a visitor pass quickly.
- **FR-003**: The system MUST limit passes per home.
- **FR-004**: Guards MUST be able to look up a plate and see one answer: valid, expired or not found.
- **FR-005**: A visitor pass MUST stay valid for 12 hours.

## Success Criteria *(mandatory)*

- **SC-001**: 9 of 10 residents make their first pass without help.

## Notes from the workshop

| Topic | Said by |
|---|---|
| Paper passes | The office |

## Assumptions

- Every home has at least 1 resident with a phone.
"""
CLEAR = SPEC.replace("issue a visitor pass quickly", "show a visitor pass within 5 seconds").replace(
    "The system MUST limit passes per home.", "The system MUST refuse a new pass when a home already has 2 open passes.")
PLAN = """# Implementation Plan: Visitor parking passes

## Summary

A web page for residents and one lookup page for guards.

## Technical approach

Passes are kept in one table. It serves FR-001.

- The lookup page shows one answer. It serves FR-004.
"""
TASKS = """# Tasks: Visitor parking passes

## Phase 1: Setup

- [ ] T001 Create the project folder

## Phase 2: User Story 1

- [ ] T002 [US1] Make the pass form in src/form.py (FR-001)
- [ ] T003 [US1] Refuse a third open pass (FR-003)
"""


class NoGitHub(GitHub):
    """A project that GitHub says nothing about, so the team comes from Git."""

    def team(self):
        return None


def git(folder: Path, *arguments: str) -> str:
    return subprocess.run(["git", *arguments], cwd=folder, check=True, capture_output=True, text=True, encoding="utf-8").stdout


def write_project(folder: Path, spec: str = SPEC, plan: str = "", tasks: str = "", feature: str = "001-visitor-passes") -> None:
    target = folder / "specs" / feature
    target.mkdir(parents=True, exist_ok=True)
    for name, text in (("spec.md", spec), ("plan.md", plan), ("tasks.md", tasks)):
        if text:
            (target / name).write_bytes(text.encode("utf-8"))


@pytest.fixture(autouse=True)
def quiet_git(monkeypatch, tmp_path_factory):
    """Git settings of their own, so that the tests behave the same on every computer."""
    settings = tmp_path_factory.mktemp("git") / "config"
    settings.write_text("[init]\n\tdefaultBranch = main\n[core]\n\tautocrlf = false\n[commit]\n\tgpgsign = false\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(settings))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)
    for name in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        monkeypatch.delenv(name, raising=False)


class Person:
    """One person with their own computer: a clone, a database and an agent."""

    def __init__(self, name: str, folder: Path, home: Path, agent=None):
        self.name = name
        git(folder, "config", "user.name", name)
        git(folder, "config", "user.email", f"{name.lower()}@example.com")
        self.folder = folder
        self.store = Store(home)
        self.agent = agent or DemoAgent()
        probe = Project(folder, self.store, self.agent)
        people = People(probe.git, self.store, NoGitHub(probe.git))
        self.project = Project(folder, self.store, self.agent, people)
        self.desk = Desk(self.project, run=at_once)

    def sync(self):
        status = self.project.share.sync()
        self.project.forget()
        return status


@pytest.fixture
def person(tmp_path):
    """Makes one person with a project on their own."""
    made = []

    def make(name: str = "Alex", agent=None, **documents) -> Person:
        folder = tmp_path / name.lower()
        folder.mkdir()
        git(folder, "init", "-q")
        write_project(folder, **documents)
        one = Person(name, folder, tmp_path / f"home-{name.lower()}", agent)
        git(folder, "add", ".")
        git(folder, "commit", "-qm", "Start")
        made.append(one)
        return one

    yield make
    for one in made:
        one.store.close()


@pytest.fixture
def team(tmp_path):
    """Makes people who share one repository, each with their own clone."""
    made = []

    def make(*names: str, **documents) -> list[Person]:
        names = names or ("Alex", "Priya")
        server = tmp_path / "server.git"
        git(tmp_path, "init", "-q", "--bare", str(server))
        for number, name in enumerate(names):
            folder = tmp_path / name.lower()
            git(tmp_path, "clone", "-q", str(server), str(folder))
            one = Person(name, folder, tmp_path / f"home-{name.lower()}")
            if number == 0:
                write_project(folder, **documents)
                git(folder, "add", ".")
                git(folder, "commit", "-qm", "Start")
                git(folder, "push", "-q", "origin", "main")
            one.sync()
            made.append(one)
        for one in made:
            one.sync()
        return made

    yield make
    for one in made:
        one.store.close()
