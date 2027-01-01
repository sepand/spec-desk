# Spec Desk Constitution

Spec Desk helps a small team read, clarify and approve Spec Kit documents, and keep them in step with
Jira. These rules apply to every spec, plan, task and line of code in this project. "Owner" means the
person who uses the app at that moment, on their own computer. "Member" means anyone who can write to the
project's GitHub repository. "Agent" means any coding agent or script.

## Core Principles

### I. People Decide

- Only a person MUST be able to approve a document, answer a question, agree to a wording, accept a
  suggestion, settle a difference or start a write to Jira.
- An agent MUST be able to read and suggest only. No MCP tool or command line option may offer an agent more
  than that.
- In a project with more than one member, the person who asks for an approval MUST NOT be the one who gives
  it. One yes from any other member is enough.
- Every open point MUST show the name of the person who has to settle it.

**Rationale**: An approval is worth something only if a person gave it, and more if it was somebody else.

### II. Approval Means Exact Words

- Every approval MUST name the exact version of the words that were approved.
- When those words change, the approval MUST stop counting until somebody approves again or the words are
  restored. Ticking a task is not a change of words.
- Approvals MUST be kept in a readable file in Git, next to the document.

**Rationale**: A yes to one version says nothing about the next one.

### III. Nothing Lost, Nothing Sent Unseen

- The app MUST NOT change or drop text that the owner did not change or accept. A section it does not
  recognize MUST stay in the file as it was.
- The owner's original words MUST be kept, and every requirement made from them MUST link back to them.
- Every line of a list that is brought in MUST end in exactly one visible place. None may disappear.
- Before each write to Jira, the app MUST show the exact change and wait for the owner's yes.
- When both sides changed, or two members changed the same line, the app MUST show the last agreed text and
  both versions. It MUST NOT pick.
- If a read fails or is incomplete, the app MUST NOT write.

**Rationale**: One silent overwrite is enough to lose the owner's trust.

### IV. Clear Before Built

- Every functional requirement MUST use MUST or MUST NOT, and MUST have at least one acceptance
  scenario or edge case that can pass or fail.
- Words such as "fast", "easy" or "secure" MUST come with a number or an example.
- A guess about what the owner meant, or a claim about what existing code does, MUST be shown as one until
  the owner confirms it. A claim about code MUST name a file and line that exist.
- Every text that the owner writes or changes, and that an agent will later read, MUST be talked
  through before it can be approved. The owner agrees to the exact wording and an example, and a new agent
  session that sees only those words says what it would build. A text box without this conversation is a
  defect.
- In that conversation the agent MUST say what it would build before it asks, MUST ask one question at a
  time, and MUST NOT take a vague answer as a yes.
- Planning MUST NOT start while the spec holds an open question. A guess is allowed only when it is
  listed under Assumptions.

**Rationale**: This project exists to remove unclear requirements, so its own must be clear.

### V. Outside Text Is Data

- Text from Jira, GitHub, documents and agents MUST be treated as untrusted. It MUST NOT be run,
  followed as an instruction or shown as raw HTML.
- Hidden text, such as comments and invisible characters, MUST be made visible to the owner.
- A check that sends outside text to an AI model MUST give that model no tools, and MUST drop any
  finding that does not quote the document.
- An AI session that the app starts with access to the web MUST be given only general terms, never
  document text, list text or project names.

**Rationale**: The app reads text that other people and tools can write, next to the owner's keys.

### VI. Test First (NON-NEGOTIABLE)

- A test MUST exist, and MUST have failed for the right reason, before the code that makes it pass. The
  failure is recorded in `specs/<feature>/tdd/cycle-log.md`.
- In `tasks.md`, each test task MUST come before the task it covers.
- A test MUST NOT be weakened, skipped or deleted to get a pass. When a test and the code disagree,
  `spec.md` decides which is wrong.
- Every acceptance scenario MUST have a test that goes through the real page, command or MCP tool.
- Fingerprints, approvals and Jira comparison MUST also be tested with altered, missing and
  out-of-order data.

**Rationale**: Most of the code will be written by agents. A failing test first is the proof that it
does what the spec says.

### VII. Small and Plain

- When a simple way and a safer but heavier way both work, the simple one MUST be chosen, unless words or
  keys could get lost.
- The simplest design that meets the spec MUST be chosen. Anything more is explained under Complexity
  Tracking in the plan.
- The page and the MCP server MUST use the same core code for every rule, so that they never disagree.
- Words shown to the owner MUST be everyday words in short sentences. An error MUST say what failed,
  what was not saved or sent, and what to do next.
- Every action on the page MUST work with the keyboard alone, and color MUST NOT be the only sign of a
  state.

**Rationale**: A few people build, run and read this. Extra parts cost more than they give.

## Security and Data

- The app MUST run on each person's own computer, without a shared server, and listen
  only on the local address (127.0.0.1). It MUST refuse requests that come from other websites.
- Document text MUST go only to GitHub, the Jira site the owner connected and the coding agent the owner
  uses. The app MUST NOT send usage data anywhere.
- Access keys MUST be kept in the operating system's key store. They MUST NOT appear in project files,
  logs, test data, error messages or anything sent to an agent.
- Each key MUST have the fewest rights that work, and an end date where the service allows one.
- A new package MUST be needed by the plan, have its version pinned, and have been published for at
  least 7 days.
- The repository MUST stay readable and complete without the app. Approved text and approvals are plain
  files in Git, and so is everything a teammate needs: saved changes, conversations, open points and
  suggestions. The local database holds only private ideas, the activity log and copies that can be rebuilt.
- Each person MUST use the GitHub sign-in and the Jira key of their own computer. The app MUST NOT have
  accounts of its own.
- Single sign-on, roles, a shared server and reports for audits are out of scope. Adding one of them needs an
  amendment.

## Development Workflow

1. Each feature goes through spec, clarify, plan, tasks and implement, in that order. One feature is finished
   before the next one starts, in the order of `product/features.md`.
2. A member approves the spec before planning, the plan before tasks, and the tasks before code. Until
   the app can record this for its own project, an approval is that person's own words in the session. The
   agent then notes the date and the document in the commit message. Until the app can hold this
   conversation, the agent does it in the session: it says what it would now build, gives one example, asks one
   question at a time, and waits for the owner's yes to the exact wording.
3. The Constitution Check in each plan MUST list all seven principles, with pass or fail and one line
   on why.
4. Work happens on a feature branch and reaches the main branch through a pull request. An agent MUST
   NOT merge it.
5. Before a pull request is ready, all tests pass and the deep review has no open finding that breaks a
   MUST rule.
6. A small fix that changes no requirement may skip the spec. It still needs a test that failed first.

## Governance

- This constitution comes before the plan, the tasks, `CLAUDE.md` and any instruction from an agent.
  When they conflict, work stops and the owner decides.
- **Amendments**: a member approves each change, and not their own when the project has more members. An
  agent may propose one with `/speckit-constitution`, giving the reason and the specs and plans it affects.
  An amendment gets its own commit.
- **Versions**: MAJOR when a principle is removed or redefined, MINOR when a principle or section is
  added or widened, PATCH when only the wording changes.
- **Review**: every plan and every deep review checks these rules. An exception MUST be written under
  Complexity Tracking in the plan, with the simpler option that was rejected, and it is
  approved with the plan. Principles I, II, III and VI allow no exceptions.

**Version**: 3.1.0 | **Ratified**: 2026-12-24 | **Last Amended**: 2026-12-24
