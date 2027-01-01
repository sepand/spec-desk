# Features, in the order to build them

Each feature is one spec folder. Finish one before you start the next. All six were built together on January 1, 2027:
[docs/build-notes.md](../docs/build-notes.md) says how, and [docs/coverage.md](../docs/coverage.md) what is tested.

| Order | Feature | What you can do when it is done | Needs | State |
|---|---|---|---|---|
| 1 | [001 Read, clarify and approve](../specs/001-review-and-approve/spec.md) | Approve this app's own specs with it | Nothing | Built, spec not approved |
| 2 | [002 Small team](../specs/002-small-team/spec.md) | Two people change and approve one spec, and no words are lost | 001 | Built, spec not approved |
| 3 | [003 Rough ideas](../specs/003-rough-ideas/spec.md) | A dictated idea becomes requirements and a draft spec | 001, 002 | Built, spec not approved |
| 4 | [004 Agent access](../specs/004-agent-access/spec.md) | Claude Code reads specs and suggests changes, but can't approve | 001, 002 | Built, spec not approved |
| 5 | [005 Long lists](../specs/005-long-lists/spec.md) | 200 lines become ordered features, also for a project with code | 001, 002, 003 | Built, spec not approved |
| 6 | [006 Jira](../specs/006-jira-sync/spec.md) | One real item goes to the app and back to Jira | 001, 002, 005 | Built, spec not approved |

Later, without a spec: a phone version, and automatic updates from Jira.

If Jira is urgent, 006 can come right after 002. Only its requirement FR-015, a Jira search as a list, then has
to wait for 005.
