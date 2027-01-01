<div align="center">

<img src="docs/media/logo.svg" width="72" alt="">

# Spec Desk

**Read, clarify and approve specs as a small team, before a coding agent builds the wrong thing.**

[![Check](https://github.com/sepand/spec-desk/actions/workflows/check.yml/badge.svg)](https://github.com/sepand/spec-desk/actions/workflows/check.yml)

[Try it](#try-it-in-two-minutes) · [Watch the film](docs/media/spec-desk.mp4) · [Guide](docs/guide.md) · [Install](docs/install.md) · [Architecture](docs/architecture.md)

<a href="docs/media/spec-desk.mp4"><img src="docs/media/preview.gif" width="860" alt="Spec Desk in use: the inbox, one question about an unclear word, a conversation about a changed line, and an approval by a teammate"></a>

*The real app with made-up data. Press the picture for the whole film, 90 seconds without sound.*

</div>

## Why

> **FR-002**: Passes MUST be issued **quickly** when a resident enters a plate number.

One person reads 5 seconds. Another reads the same day. A coding agent picks one and doesn't tell you.

Spec Desk works on the documents that [GitHub Spec Kit](https://github.com/github/spec-kit) makes. It finds words like
these, talks them through with you until you and the agent mean the same, and lets your team approve the exact words.

| Without it | With it |
|---|---|
| You read a long Markdown file and hope | The app marks what could be built in two ways |
| You change a sentence, and the agent guesses | The agent first says what it would build, with an example |
| "Looks good" in a chat | An approval of these exact words, kept in Git |
| Two people edit, and one version is gone | Both versions are kept, and a person chooses |
| Jira and the spec drift apart | Each difference shows up, and nothing is written unseen |

## How it works

```mermaid
flowchart LR
  A["A rough idea<br/>or a long list"] --> B["Clear requirements"]
  B --> C["Draft spec"]
  C --> D["Questions<br/>one at a time"]
  D --> E["A teammate<br/>approves"]
  E --> F["Claude Code<br/>builds"]
  E --> J["Jira gets<br/>a copy"]
  F -. "suggests, never decides" .-> D
```

Each person runs the app on their own computer. GitHub is what the team shares. There is no server to run, no account to
make and no single sign-on to set up.

## What it looks like

<table>
<tr>
<td width="50%" valign="top">

**Your inbox fills itself**

Everything that waits on you, from all your projects. What keeps a teammate waiting comes first.

<a href="docs/guide.md#your-inbox"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/media/inbox-dark.png"><img src="docs/media/inbox.png" alt="The inbox with four entries from two projects"></picture></a>

</td>
<td width="50%" valign="top">

**One question at a time**

Two things somebody could build, answers to pick, and the exact change before you save it.

<a href="docs/guide.md#questions"><img src="docs/media/questions.png" alt="A question about the word quickly, with two readings and answers"></a>

</td>
</tr>
<tr>
<td valign="top">

**Every change is a conversation**

The agent says what it would build. You agree to the words. Then a new session reads only those words, to see if they say it.

<a href="docs/guide.md#read-and-change-a-document"><img src="docs/media/read-back.png" alt="A conversation about a changed line that ends with a read-back and the state Agreed"></a>

</td>
<td valign="top">

**Rough ideas are welcome**

Type or dictate. "Garden" that should be "guard" gets a question, not a garden.

<a href="docs/guide.md#from-an-idea-to-requirements"><img src="docs/media/idea.png" alt="A dictated idea, split into three points, with a question about a wrong word"></a>

</td>
</tr>
<tr>
<td valign="top">

**No words get lost**

Different lines are joined. Two versions of one line wait for a person.

<a href="docs/guide.md#two-versions-of-one-line"><img src="docs/media/clash.png" alt="Two versions of one line, side by side"></a>

</td>
<td valign="top">

**One click by a teammate**

It counts for these exact words. Change one, and it stops counting.

<a href="docs/guide.md#approve"><img src="docs/media/approve.png" alt="A request for approval with one button"></a>

</td>
</tr>
<tr>
<td valign="top">

**Long lists get sorted**

Up to 500 lines at a time. Each one ends in exactly one place, and repeats and conflicts show up.

<a href="docs/guide.md#long-lists"><img src="docs/media/list.png" alt="A list of 17 lines with one repeat and one conflict"></a>

</td>
<td valign="top">

**Jira stays in step**

One epic, one story for each user story. You see every change before it is written.

<a href="docs/guide.md#jira"><img src="docs/media/jira.png" alt="A preview of what would be written to Jira"></a>

</td>
</tr>
</table>

## Try it in two minutes

You need [Python 3.12 or later](https://www.python.org/downloads/), [uv](https://docs.astral.sh/uv/getting-started/installation/)
and [Git](https://git-scm.com/downloads). In PowerShell, or any terminal:

```powershell
uv tool install git+https://github.com/sepand/spec-desk
spec-desk demo
```

The demo makes a parking app, a garden app and three made-up teammates in a temporary folder. It needs no Claude Code and
no Jira: both are stand-ins there.

**Five things to do in the demo**

1. Open **Questions** and settle "quickly".
2. Open **Read and edit** and change any line.
3. Open **New idea** and write something with a mistake in it.
4. Open **Inbox** and approve what Priya asks for.
5. Open the second link. It shows the same projects as Priya sees them.

## Use it for real

```powershell
cd C:\work\my-project
spec-desk            # opens the page for this project
spec-desk connect    # once: adds it to Claude Code and Spec Kit
```

| It uses | For | You need |
|---|---|---|
| Your Git | Sharing with your team, and your name | To be signed in to GitHub |
| Your Claude Code | The conversations | To be signed in to Claude Code |
| Your Jira token | Jira, if you want it | A token from your Atlassian account |

[Install and connect](docs/install.md) has every step, and help when something does not work.

## What an agent can do

Claude Code can read the specs and suggest changes through MCP. It can't approve, answer for you, agree to a wording or
write to Jira. There is no command for it. Before it plans, writes tasks or builds, a hook asks if the document before is
approved, and tells it to stop if not.

## What is ready

Version 0.1.0 is the first one. All six features are built.

| Feature | State |
|---|---|
| Read, clarify and approve | Tested on Windows and Linux, also in a real browser |
| Small team over Git | Tested with real Git on one computer, not yet on two |
| Rough ideas, long lists, features | Tested with a demo agent that follows fixed rules |
| Agent access through MCP | Tested with the official MCP package and the real Spec Kit |
| Jira | Tested with a stand-in, not yet with a real site |
| Conversations with a real Claude Code | Built, not tried yet |

[What is built and what is tested](docs/coverage.md) goes through every requirement, with the gaps.

## Read more

| You want to | Read |
|---|---|
| Use the app | [Guide](docs/guide.md) |
| Install it or connect something | [Install and connect](docs/install.md) |
| Understand how it is made | [Architecture](docs/architecture.md), with diagrams |
| Know why it is made this way | [Decisions](docs/adr/) |
| Change the code | [Work on Spec Desk](docs/development.md) |
| See what it should do | [The six specs](specs/) and [the order of features](product/features.md) |
| Know how the first version was built | [Build notes](docs/build-notes.md) |

## Good to know

- It is made for a small team that trusts each other. It has no roles and no sign-in of its own, by choice.
- Your text goes to GitHub, to your own Claude Code and to your Jira. Nowhere else. The app does not track you.
- The conversations follow a short form of the reframe skill of pstack by Lauren Tan (MIT license).
- No license is chosen for this repository yet.
