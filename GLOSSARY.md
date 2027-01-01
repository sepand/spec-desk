# Glossary

The words of this project. Use them the same way in specs, code, tests and on the page.

**Agreed**: The state of a changed item after a person said yes to the exact wording and the read-back showed no difference.
_Avoid_: confirmed, accepted, approved

**Agent**: A coding agent, such as Claude Code. It can read and suggest. It never decides.
_Avoid_: AI, bot, assistant

**Approval**: One person's yes to the exact words of a whole document, given with one click on the page.
_Avoid_: sign-off, review, agreement

**Changed since approval**: The state of a document whose words are no longer the approved ones.
_Avoid_: stale, outdated

**Check again**: The state of a document that was approved, but depends on one whose words have changed.

**Conversation**: The talk between a person and the agent about one changed item, until both mean the same.
_Avoid_: chat, thread, comment

**Document**: The `spec.md`, `plan.md` or `tasks.md` of a feature.
_Avoid_: file, artifact

**Entry**: One thing in the inbox that waits on a person, with where it came from.
_Avoid_: notification, alert, ticket

**Item**: A story, scenario, requirement, plan section or task inside a document.
_Avoid_: block, node

**Member**: Anyone who can write to the project's GitHub repository. All members have the same rights.
_Avoid_: user, role, approver, admin

**Not agreed yet**: The state of an item whose words changed and were not talked through to the end. It blocks approval.
_Avoid_: pending, dirty

**Owner**: The person who uses the app at that moment. In a feature with several people it is whoever is acting.
_Avoid_: user, admin

**Project**: One GitHub repository that uses Spec Kit.
_Avoid_: workspace

**Read-back**: What a new agent session says it would build when it sees only the agreed words, the example and the glossary.
_Avoid_: validation, verification

**Reframe**: pstack's method for finding the expert words for what somebody describes. Spec Desk uses a short form in each conversation.

**Request**: A question to the other members to approve one document.
_Avoid_: pull request, review request

**Same meaning**: The state of a changed item when the edit only corrected the writing.

**Starter of a feature**: The person who created the feature. Jira differences, two versions of a line and suggestions go to them.
_Avoid_: lead, assignee

**Suggestion**: A change that an agent proposes. It changes nothing until a person accepts it.
_Avoid_: edit, patch

**Version**: A short code made from the words of a document. The app uses it only to notice that words changed. Also called a fingerprint.
_Avoid_: revision, commit

## Words the owner has used

| They say | It means |
|---|---|
| viral | Jira |
| Potato | poteto, who made pstack |
| SDD, sdd framework | GitHub Spec Kit |
| brown field, green field | A project that already has code, a project that starts from nothing |
