# Architecture

How Spec Desk 0.1.0 is built. The specs say what it should do, and [coverage.md](coverage.md) says what is tested
and what is not. The reasons behind the big choices are in [adr/](adr/).

## The picture

Each person runs the whole app on their own computer. The team shares one thing: the project's Git repository.

```mermaid
flowchart LR
  subgraph one["Alex's computer"]
    direction TB
    B1["Page in the browser"] <-->|"127.0.0.1:7788"| S1["Spec Desk"]
    S1 <--> F1["Project folder"]
    S1 -->|"questions, no tools"| C1["Claude Code of Alex"]
    A1["Coding agent at work"] -->|"MCP: read, suggest"| M1["spec-desk mcp"]
    M1 --> F1
    S1 --- K1[("Key store: Jira token")]
    S1 --- D1[("SQLite: private ideas, log")]
  end
  subgraph two["Priya's computer"]
    S2["Spec Desk"] <--> F2["Project folder"]
  end
  G[("GitHub: branch spec-desk")]
  J["Jira Cloud"]
  S1 <-->|"Git of Alex"| G
  S2 <-->|"Git of Priya"| G
  S1 <-->|"token of Alex"| J
```

There is no server of its own, no account and no list of users. A person is who Git says they are on that computer.

| Choice | Taken | Why |
|---|---|---|
| Language | Python 3.12 | Same as Spec Kit, and one install command |
| Web server | `ThreadingHTTPServer` from the standard library | One user on one computer needs no framework |
| Page | Plain HTML, CSS and JavaScript, no build step | Nobody needs Node to run or change it |
| Storage | Files in the repository | A project stays complete and readable without the app |
| Private things | SQLite in the person's own folder | Ideas before they are shared, what was read, the log |
| Packages | `mcp` for the MCP server, `keyring` for the Jira token | Nothing else is needed to run it |

## Layers

Every rule lives once, in the core. The page and the MCP server are thin layers on top, so they cannot disagree.

```mermaid
flowchart TB
  subgraph surface["What people and agents touch"]
    page["page/ (HTML, CSS, JS)"] --> server["server.py: who may ask"] --> api["api.py: one function for each request"]
    mcp["mcp_server.py: 7 tools for agents"]
    cli["cli.py: open, demo, mcp, check, connect"]
  end
  subgraph decide["What a person decides"]
    desk["desk.py: edit, talk, agree, ask, approve"]
    inbox["inbox.py"]
    ideas["ideas.py"]
    lists["lists.py"]
    features["features.py, codebase.py, drafts.py"]
    jirasync["jirasync.py"]
  end
  subgraph core["What both sides read"]
    project["project.py: states and changes"]
    document["document.py, versions.py, inline.py"]
    wording["wording.py: unclear words"]
    suggest["suggest.py"]
  end
  subgraph edge["The edge"]
    share["share.py, merge.py, git.py"]
    agent["agent.py, prompts.py"]
    jira["jira.py"]
    store["store.py, textfile.py"]
  end
  api --> decide
  decide --> core
  mcp --> project & suggest
  core --> edge
  jirasync --> jira
  desk --> agent
```

`mcp_server.py` does not import anything from "What a person decides". A test checks that. So an agent does not
meet a function that says no. There is no function. ([ADR 0003](adr/0003-one-core-for-the-page-and-mcp.md))

## What lives where

| Place | Holds | Shared |
|---|---|---|
| `specs/<feature>/spec.md`, `plan.md`, `tasks.md` | The documents, in Spec Kit's format | Yes |
| `specs/<feature>/approvals.md` | One table row for each approval, with the whole version in a comment | Yes |
| `specs/<feature>/desk/*.json` | One small file for each conversation, question, suggestion, request or clash | Yes |
| `specs/<feature>/links.json` | Jira keys and the last agreed text of each line | Yes |
| `product/requirements.md`, `features.md`, `brief.md`, `changes.md` | Requirements before there is a spec, the features, the brief | Yes |
| `product/ideas/*.md`, `product/desk/*.json` | The original words, and the records of each requirement and list | Yes |
| `GLOSSARY.md` | The words of the project | Yes |
| The person's own folder (`%LOCALAPPDATA%\spec-desk` or `~/.local/share/spec-desk`) | Private ideas, which lines were read, the log, the list of projects | No |
| The key store of the system | The Jira token | No |

One file for each item means that two people who talk about different lines never write to the same file.

## A line of a document

```mermaid
stateDiagram-v2
  [*] --> Unchanged
  Unchanged --> NotAgreed: a person, a teammate or an editor changes the words
  NotAgreed --> NotAgreed: one question at a time
  NotAgreed --> Same: the agent sees no change of meaning
  NotAgreed --> ReadBack: "I agree to these exact words"
  ReadBack --> Agreed: a new session would build the same
  ReadBack --> NotAgreed: it would build something else
  Agreed --> NotAgreed: the words change, or a teammate reads them differently
  NotAgreed --> Unchanged: undo
  NotAgreed: Not agreed yet
  Same: Same meaning
  ReadBack: Read back
```

**How a changed line is noticed.** `project.py` compares the document with the last approved text, or with the text
the project started from. Every line whose words differ needs a record. A line without one is "Not agreed yet", no
matter which program changed it. Editing the file in VS Code therefore opens the same conversation.

**How a line keeps its identity.** Items are found by their ID. Without an ID, or when IDs were renumbered, the most
similar words in the same section decide.

**What the read-back sees.** Only the agreed wording, the example and the word list. It is a separate call in a new
session. A second call compares its answer with the example.

## An approval

```mermaid
sequenceDiagram
  actor Alex
  participant A as Spec Desk of Alex
  participant G as GitHub
  participant P as Spec Desk of Priya
  actor Priya
  Alex->>A: Ask for approval
  A->>A: Anything in the way?
  A->>G: request, with the version of the words
  G->>P: within 30 seconds
  P->>Priya: first entry in the inbox
  Priya->>P: Approve these exact words
  P->>P: Is this still the version on the screen?
  P->>G: one row in approvals.md
  G->>A: the spec counts as approved
  Note over A: One changed word, and it stops counting
```

**The version** is the SHA-256 of the words. Line endings, spaces at the end of a line, the `**Status**` line and ticked
tasks are left out, so they never end an approval.

**What is in the way** of an approval: an open question, a line that is not agreed, a line with two versions, an open
question to a teammate, an open Jira difference, or a document before this one without an approval.

**Who may say yes**: anyone who can write to the repository, except the person who asked. Somebody who is alone in a
project approves alone.

## Sharing through Git

The team's branch is called `spec-desk`. A person's own branch, staged files and unfinished code stay as they are.

```mermaid
flowchart LR
  W["Files in the folder"] -->|"only specs/, product/ and GLOSSARY.md"| T["commit made beside the folder"]
  T --> J{"Did the team's branch move?"}
  J -->|no| P["push"]
  J -->|yes| M["join line by line"]
  M -->|"different lines"| P
  M -->|"same line, two versions"| C["keep the last agreed words, save both versions in a clash file"] --> P
  P --> W2["write what is new into the folder"]
```

- The commits are made with Git's own low-level commands and a separate index. Nothing is checked out.
- It runs 1 second after a save and every 30 seconds. Without a network the changes wait on the computer.
- It never force-pushes. When a push is refused because a teammate was faster, it joins again, up to 6 times.
- When somebody switches to a branch with other specs, sharing pauses and the page asks before it goes on.
- The specs reach `main` the usual way, with a person's own commits and pull request.

The design that was not taken, and why, is in [ADR 0008](adr/0008-one-extra-branch-carries-the-work.md).

## The coding agent

`agent.py` starts the Claude Code of this person for each question:

```text
claude -p --output-format json --json-schema <shape> --tools "" --strict-mcp-config
       --setting-sources user --no-session-persistence
```

- It runs in an empty temporary folder, without tools and without MCP servers.
- The rules and the text travel through standard input. Only the fixed shape of the answer is an argument.
- The answer is checked against the shape. A finding that does not quote the document is thrown away.
- Each call gets the whole conversation, so there is no session to lose. A read-back gets only the agreed words.
- When it cannot be reached, the words are saved and the conversation says what it waits for.

`prompts.py` holds every question the app asks an agent, in one place. `demo_agent.py` answers the same questions with
fixed rules and no AI. The demo and the tests use it.

**Fixed wording rules** (`wording.py`) need no agent. They find words that cannot be measured, open choices, missing
numbers, missing actors, requirements without a scenario and two requirements that cannot both be true.

## Agents that work on the code

`spec-desk mcp` offers seven tools over standard input and output:

| Tool | What it does |
|---|---|
| `list_features`, `read_document`, `read_item`, `get_approval_state`, `list_questions` | Read |
| `suggest_change` | Puts a suggestion into the inbox of the person who started the feature |
| `report_unclear_wording` | Adds a question for the writer of the line |

`spec-desk connect` also adds a small Spec Kit extension. Its hooks run `spec-desk check` before plan, tasks and
implement, and tell the agent to stop when the document before is not approved.

## Jira

```mermaid
flowchart TB
  L["Last agreed text (links.json)"] --> D{"Compare three texts"}
  J["Jira now"] --> D
  S["Approved spec now"] --> D
  D -->|"only the spec changed"| W["Shown as the next write"]
  D -->|"Jira changed"| A["A person chooses: Jira, the spec, or own words"]
  W --> Y["A person looks at each change and says yes"] --> R["Read again. Still the same?"]
  R -->|yes| P["Write"]
  R -->|no| X["Write nothing, compare again"]
```

One feature is one epic, and each user story is a story below it. The app writes only into its own section of the
description, called "Approved text from Spec Desk". Status, assignee, sprint and dates are never written.

## Safety that stays simple

| Risk | What is done |
|---|---|
| Another website talks to the app | It listens on 127.0.0.1 only, checks Host, Origin and the kind of request, and needs a cookie from a start link that works once |
| Text in a document runs as code | Everything is shown as text. The content policy allows only the app's own files |
| Hidden text tricks a reader | Comments and invisible characters are shown and named |
| Text in a document gives an agent orders | The agent has no tools, and its answer can only fill a fixed shape |
| A key ends up in a file | The Jira token lives in the key store. Text that looks like a key gets a warning before it is saved |
| A file is half written | Files are written next to the old one and then swapped |

This is made for a small team that trusts each other. It has no roles and no sign-in of its own, by choice. Anyone who
can write to the repository can also change `approvals.md` by hand. The app marks a row that does not fit the words,
but it is no proof against a teammate who means harm.
