# Architecture: input for the plans

A technical starting point for `/speckit-plan`. The specs say what to build, and this file suggests how. A plan
may choose differently when it gives the reason in `research.md`. It may not go against the constitution or a
decision in `docs/adr/`.

## For every feature

### Parts

| Part | Suggested | Why |
|---|---|---|
| Core | Python 3.12 or later, package `spec_desk` under `src/` | One place for every rule, used by the page and by MCP |
| Local server | A small Python web server on 127.0.0.1, port 7788 | Port 7777 belongs to the progress dashboard |
| Page | Plain HTML, CSS and JavaScript in the package, no build step | Nobody needs Node to run it |
| Storage | Readable files in the repository. SQLite only for private ideas, the activity log and caches | The repository stays complete without the app |
| Git | The person's own Git, called as a command | Uses the sign-in and settings that are there already |
| Coding agent | The person's own Claude Code in non-interactive mode | The app holds no AI keys |
| Tests | pytest, and a real browser for the acceptance scenarios | The constitution asks for tests through the real page |
| Install | `uv tool install`, then `spec-desk` opens the browser | Same way as Spec Kit |

### Files the app writes

| File | Holds | Written |
|---|---|---|
| `specs/<feature>/spec.md`, `plan.md`, `tasks.md` | The documents, in Spec Kit's format | On a person's save or yes |
| `specs/<feature>/approvals.md` | One table row for each approval | On approval |
| `specs/<feature>/desk/<item>.json` | Conversation, agreed wording, example and state of one item | During a conversation |
| `specs/<feature>/links.json` | Jira keys and the last agreed text, from feature 006 | After a sync |
| `product/ideas/`, `product/requirements.md`, `product/features.md` | Original words, requirements and feature entries, from features 003 and 005 | On a person's yes |
| `GLOSSARY.md` | Agreed words | On a person's yes |

One small file for each item keeps two people from changing the same file when they talk about different lines.

`approvals.md` looks like this:

```text
| Document | Version  | Asked by | Approved by | When                 |
|----------|----------|----------|-------------|----------------------|
| spec.md  | 1d83c4b8 | alex     | priya       | 2026-12-24T18:05:00Z |
```

### How a version is made

1. Take the text of the document as UTF-8, with line endings turned into LF.
2. Leave out trailing spaces, the `**Status**` line and the tick in task checkboxes.
3. The version is the SHA-256 of the rest. Show the first 8 characters and compare the whole value.

`approvals.md` holds the short form, so keep the whole value where the app can compare it, for example in an
HTML comment on the same row.

### Safety that stays simple

- Listen on 127.0.0.1 only. Refuse requests with another Host or Origin. The start link carries a one-time key.
- Show all document text as text. Remove raw HTML, and send a content policy that blocks outside scripts.
- Keep keys in the system's key store (Windows Credential Manager, through the `keyring` package).
- Never put a file path, a command or an option together from document text without checking it.

### How the app talks to Claude Code

Read on December 24, 2026 in the Claude Code documentation, "Run Claude Code programmatically":

- `claude -p --output-format json --json-schema <schema>` gives an answer in a fixed format, in the field
  `structured_output`. Check `is_error` first, and that the field is there.
- `--resume <session id>` goes on with a conversation. A read-back always starts a new session.
- `--bare` does not use the person's subscription sign-in. Without it, Claude Code loads the hooks, MCP servers
  and CLAUDE.md of the folder it starts in. So start it in an empty temporary folder, without `--bare`.
- Send document text through standard input, not in the command line.

### Decide in the plan

- How to start Claude Code with no tools at all, and how to show that a read-back sees only the agreed words.
- Which web server and which Markdown reader. Markdown must go in and come out without changing other lines.

## Feature 001: Read, clarify and approve

- **Order of work**: read a project, versions and states, fixed wording rules, questions, approval, conversations.
- **The core risk** is saving one changed line without touching anything else. Test it with real Spec Kit files,
  with CRLF line endings and with sections the app does not know.
- **Fixed wording rules** (measurable words, open choices, missing numbers and actors) need no agent and run
  while typing. Two readings, conflicts and conversations need the agent.
- **Screens in the mockup**: Inbox, Read and edit, Questions, Approve, History.
- **Decide in the plan**: how a lasting identity of an item survives renumbering, and how the app notices
  changes on disk within 3 seconds.

## Feature 002: Small team

- **The core risk** is Git. The app must share its own files without touching a person's unfinished code.
- **Never**: force-push, change history, commit files the app did not write, or switch the person's branch.
- **Who is acting** comes from Git and GitHub on that computer, not from the page.
- **Screens in the mockup**: Inbox with several projects, Approve with a request, Team. Ignore "view as". It is
  only there to try the mockup.
- **Decide in the plan**: which branch carries open points, conversations and requests before a merge, and
  whether the app works in its own Git worktree. Compare two designs here.

## Feature 003: Rough ideas

- Uses the conversation from feature 001 with several points in place of one item.
- Private ideas stay in SQLite on the person's computer until they add them.
- Better words follow pstack's `/reframe` skill (MIT license, Lauren Tan). Keep the credit in the app.
- Only this feature lets the agent use the web, and then only with general terms. Use a separate session.
- **Screens in the mockup**: New idea, Find better words.

## Feature 004: Agent access

- The official MCP package for Python, over standard input and output.
- **Tools**: list features, read a document, read one item with its example, get the approval state, list
  questions, suggest a change, report unclear wording. Nothing else.
- Spec Kit hooks before plan, tasks and implement ask for the approval state and tell the agent to stop.
- **Screen in the mockup**: Agents.

## Feature 005: Long lists

- Save every original line first and sort later, so that a stop halfway loses nothing.
- Work in small groups of lines, and check after each step that every line has exactly one result.
- Reading existing code is read-only. Check that each file and line the agent names exists.
- **Screens in the mockup**: Long list, Features.

## Feature 006: Jira

- Jira Cloud REST API with each person's own API token. Compare three texts: last agreed, Jira now, spec now.
- Keep one marked section in the Jira description and leave the rest alone.
- Tests use a fake Jira. A live site only when the owner asks for it.
- **Screen in the mockup**: Jira.
- **Decide in the plan**: which token type and rights the team's Jira needs, and how Jira's text format is
  turned into Markdown and back without losing words.
