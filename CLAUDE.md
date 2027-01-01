# Spec Desk

A local web app and MCP server where a small team reads, clarifies and approves Spec Kit documents and
keeps them in step with Jira. Each person runs it on their own computer. GitHub is what they share.

The rules for all work here, also outside the Spec Kit commands: @.specify/memory/constitution.md

## Where to look

- What to build: `specs/<feature>/spec.md`. How: `plan.md` in the same folder. Read both before you
  change code for that feature.
- Tests: `uv run pytest -n 4`. In a real browser: `uv run pytest -m browser`. Which module does what, and where to
  change it: `docs/development.md`.
- What was built, with diagrams: `docs/architecture.md`. What is tested and what is not: `docs/coverage.md`. Update
  both in the same pull request as the code.
- What a term means: `GLOSSARY.md`. The owner's own words for a term stand there too, so look a word up
  before you guess. Why something was decided: `docs/adr/`.
- What was suggested before the build: `docs/plan-input.md`. How the screens were meant to look: `docs/mockup.html`. The
  mockup is made-up data in one file. Take its look and its flow, not its code.
- Who it is for and what is left out: `product/brief.md`. Which feature comes next: `product/features.md`.

## Easy to get wrong here

- This project edits Spec Kit files and is also built with them. Run the app and its tests on a copy in
  a temporary folder, so that this repo's own `specs/` stays untouched.
- `approvals.md` and `links.json` are written only by the app. To change what they say, change the
  code or go through the page.
- Every place where the owner can type opens the one shared conversation (feature 001, story 4). A new text
  field without it is a bug. A line changed outside the app gets the same treatment.
- When the owner changes a spec, plan or task by hand, talk it through before you build on it: say what you
  would now build, with one example, and ask one question at a time until the owner agrees to the wording.
- Every record has the name of a person: who wrote, who agreed, who approved, who has the open point. Take
  it from Git, never from what the page sends.
- Test everything that is shared with at least two people who work at the same time.
- Tests use a fake Jira and a fake GitHub. A live site is only for a check the owner asked for.
- The app uses port 7788. Port 7777 belongs to the Spec Kit Plus progress dashboard.
- The owner works on Windows. Handle CRLF line endings, backslash paths and UTF-8 in every file read,
  file write and fingerprint.
- `specify init` and the Spec Kit extensions own the other files in `.specify/` and `.claude/skills/`.
  Update them with their own commands.

## Keep this file short

When the owner corrects the same thing twice, add one line here. When a rule is about what the product
must do, propose it for the constitution instead.
