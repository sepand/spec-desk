# What is built and what is tested

This table compares the six specs with version 0.1.0, as of January 1, 2027. It is meant to be honest, not pretty.

| Word | Means |
|---|---|
| Tested | A test goes through it. The names are in `tests/` |
| Stand-in | Tested, but only with a made-up Jira or the demo agent |
| Partly | Something from the requirement is missing. The next column says what |
| Not measured | Needs real people or a real agent, and nobody has done that yet |

## Three things to know first

1. **No conversation with a real Claude Code has been tried.** The commands, the answer shapes and every error are tested
   with a program that answers like Claude Code. How good the real questions and read-backs are is open.
2. **No real Jira has been used.** The tests talk to a small copy of the few Jira requests that the app needs.
3. **Real GitHub has not been used for sharing between two people.** The tests use real Git with a shared repository on
   one computer. Nobody has tried it on two computers yet.

## Where the tests ran

| System | Tests without a browser | Stories in a real browser (Chromium) |
|---|---|---|
| Windows (GitHub's `windows-latest`), Python 3.12 | Pass | Pass |
| Linux (GitHub's `ubuntu-latest`), Python 3.12 | Pass | Pass |
| A Windows 11 computer of a person | Not tried | Not tried |
| macOS | Not tried | Not tried |

## 001 Read, clarify and approve

Tests: `test_001_review.py`, `test_server.py`, `test_agent.py`, `test_browser.py`

| Requirement | State | Note |
|---|---|---|
| FR-001, 002, 003, 004 | Tested | States, items with IDs and links, inbox with sources, what changed since you read it |
| FR-005 | Tested | Measurable words, open choices, missing numbers, missing scenarios, two words for one thing and conflicts have fixed rules. Anything subtler needs the real agent |
| FR-006 to 009 | Tested | |
| FR-010, 011 | Tested | A changed line leaves every other byte as it was, also with Windows line endings |
| FR-012 to 017 | Tested | |
| FR-018 | Tested | |
| FR-019 | Partly | Words are saved as a draft when you press the button, not when you leave the field. Text that you typed but did not send is gone when you close the page |
| FR-020 to 033 | Stand-in | The flow is tested with the demo agent |
| FR-034 to 038 | Tested | |
| SC-003, 005, 007 | Tested | With planted wording, altered files and changes from outside |
| SC-006 | Stand-in | No planted edit became agreed or approved |
| SC-001, 002, 004, 008, 009 | Not measured | |

## 002 Small team

Tests: `test_002_team.py`, `test_browser.py`

| Requirement | State | Note |
|---|---|---|
| FR-001 to 006 | Tested | Who can write comes from the GitHub CLI when it is there, and from the shared branch |
| FR-007 | Tested | Every 30 seconds, and 1 second after a save |
| FR-008 to 012 | Tested | |
| SC-002 | Tested | |
| SC-003 | Tested | 300 random pairs of changes, and 4 longer runs with real copies. No words were lost |
| SC-001, 004, 005 | Not measured | |

## 003 Rough ideas

Tests: `test_003_ideas.py`, `test_browser.py`

| Requirement | State | Note |
|---|---|---|
| FR-001 | Tested | Dictation is the one of Windows (Windows key and H) |
| FR-002 to 012 | Stand-in | |
| FR-013 | Tested | |
| FR-014, 015, 017 | Stand-in | |
| FR-016 | Partly | The app opens the article on Wikipedia and checks that it contains the term. It can't judge if the meaning is the same |
| FR-018, 019, 020 | Tested | |
| SC-005 | Stand-in | |
| SC-001 to 004 | Not measured | |

## 004 Agent access

Tests: `test_004_agents.py`

| Requirement | State | Note |
|---|---|---|
| FR-001 to 008 | Tested | Through the real MCP protocol, with the official package |
| FR-009 | Partly | The check and the hooks are tested, and `spec-desk connect` was tried with the real Spec Kit on Linux. Whether Claude Code always stops was not tried |
| SC-001, 003 | Tested | |
| SC-002 | Tested | With planted instructions, on fewer than 20 documents |

## 005 Long lists

Tests: `test_005_lists.py`, `test_browser.py`

| Requirement | State | Note |
|---|---|---|
| FR-001, 002, 003, 007, 008 | Tested | More than 500 lines come in parts |
| FR-004, 005, 006 | Stand-in | |
| FR-009 to 015 | Stand-in | |
| FR-016 to 025 | Stand-in | Each file and line that the agent names is checked against the real code |
| FR-023 | Partly | Lines that you paste are talked through one after another, not in one conversation |
| FR-026, 027 | Tested | |
| SC-001, 003 | Stand-in | 4 random lists, and a list of 200 lines with planted repeats and conflicts |
| SC-002, 004, 005, 006 | Not measured | |

## 006 Jira

Tests: `test_006_jira.py`, `test_browser.py`

| Requirement | State | Note |
|---|---|---|
| FR-001 to 009 | Stand-in | |
| FR-010 | Tested | The real key store of a computer was not tried |
| FR-011, 013, 014 | Tested | |
| FR-012, 015 | Stand-in | |
| SC-001, 002 | Stand-in | SC-001 with a few runs, not 100 |
| SC-003 | Not measured | It needs a real Jira item |

## Known limits

- When two people add a requirement to the list in the same half minute, both can get the same number. Nothing is lost,
  but one of them has to be changed.
- Somebody who can write to the repository can change `approvals.md` by hand. The app shows a row that does not fit the
  words, but it can't prove who wrote it.
- The fixed wording rules know English only.
- The app reads Spec Kit's own format. Headings in other languages are shown, but not understood.
