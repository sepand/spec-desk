# How version 0.1.0 was built

The constitution asks for a certain way of working. This page says where the first build followed it and where not, so
that nobody takes it for more than it is.

| Date | What happened |
|---|---|
| December 23 and 24, 2026 | The owner described the product, chose between options and corrected the design. The six specs, the constitution and the decisions come from that |
| January 1, 2027 | The owner asked to build the app and push it to this repository, with architecture documents, instructions, a visual README and a short film |
| January 1, 2027 | A coding agent built all six features in one go, in the order of `product/features.md` |

## Where the build went another way

| The constitution says | What happened |
|---|---|
| A member approves the spec before planning, the plan before tasks, and the tasks before code | The owner asked for the whole app. **Nobody has approved the six specs one by one**, so there is no `approvals.md` in this repository |
| Each feature gets a plan and tasks | There are none for this build. [architecture.md](architecture.md) says how it works, and [coverage.md](coverage.md) what is tested |
| One feature is finished before the next one starts | They were built in order, but reviewed together in one pull request |
| A test fails before the code is written, and a log keeps that | Tests were written together with the code. There is no `cycle-log.md`. Every scenario that a test names was still checked against the spec |
| The deep review runs before the pull request | The Spec Kit Plus review was not run. The automatic checks on Windows and Linux were |
| An agent does not merge | Followed. A person merges |

## A good next step

1. Open this repository in Spec Desk itself and read spec 001. It is the first real use.
2. Settle what it finds, and approve the specs that say what you want.
3. Try one conversation with your own Claude Code and one Jira item, because those two have only met stand-ins.

From then on, each new feature can follow the constitution from its first line.
