# Feature Specification: Keep Jira and the Approved Spec in Step

**Feature Branch**: `006-jira-sync`

**Created**: 2026-12-24

**Status**: Draft

**Input**: User description: "i'd like to use jira to track my work, should be able to pull and push requirements to viral. [...] It should be able to pull from jira, fix it push it to jira and github, track my approvals."

**How the input was read**: "Viral" is Jira, misheard by dictation. "Fix it" means make the requirement clear and testable, with the person deciding what it means.

## Clarifications

### Session 2026-12-24

- Q: How should features show up in Jira? → A: One epic for each feature, with a story for each user story.
- Q: How does each person sign in to Jira? → A: With their own Jira API token, kept on their own computer. The owner confirmed that the team can create these tokens.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Bring in a Jira item and send it back clear (Priority: P1)

The owner pulls a Jira item, turns it into a clear spec, and sends the approved text back. When both sides changed, they choose, line by line. Jira stays the place for status, sprint and assignee.

**Why this priority**: Everything else works without Jira. This removes double entry and closes the loop the owner asked for.

**Independent Test**: Pull one Jira item, clarify and approve it, send it back, then change the same line on both sides and settle the difference.

**Acceptance Scenarios**:

1. **Given** a Jira item, **When** the owner pulls it, **Then** a draft spec is started from it, its original words are kept unchanged in the spec, and the two are linked.
2. **Given** an approved spec linked to Jira, **When** the owner sends it, **Then** they first see exactly what will be written to which items, and nothing is written until they confirm.
3. **Given** the same line changed in Jira and in the spec, **When** the owner compares them, **Then** they see the last agreed text and both new versions, and neither is overwritten before they choose.
4. **Given** nothing changed on either side, **When** the owner syncs again, **Then** nothing is written.
5. **Given** Jira cannot be reached or refuses access, **When** the owner sends or pulls, **Then** they are told what failed and what was not written, and all other work continues.
6. **Given** an approved feature with three user stories and no Jira link, **When** the owner sends it, **Then** Jira has one epic with three stories under it, and the app has not set their assignee, sprint, rank or due date.
7. **Given** a new approval of a spec linked to Jira, **When** the owner adds it to the Jira item, **Then** the item shows who approved, when, and a link to that exact version in GitHub.
8. **Given** Jira text that contains instructions for an agent, **When** it is shown or checked, **Then** it is treated as text only and no action follows from it.
9. **Given** a Jira text that the owner takes without changing it, **When** it is saved, **Then** it gets the read-back of feature 001, and a conversation opens only if the result differs from what they were shown.
10. **Given** a Jira difference that is not settled, **When** somebody asks for approval, **Then** the difference is listed as in the way.
11. **Given** a Jira search, **When** the owner brings it in as a list, **Then** its items go through feature 005 like any other list.
12. **Given** a Jira description with text that somebody wrote outside the app's own section, **When** the owner sends an approved spec, **Then** that text is unchanged.
13. **Given** a Jira text with a hidden comment or invisible characters, **When** it is shown, **Then** the hidden text is shown and marked as hidden.
14. **Given** a person has connected Jira, **When** the project files, the logs and everything sent to an agent are searched, **Then** their token is not found.
15. **Given** a write to Jira, **When** the owner opens the history, **Then** it is listed with the time and who did it.
16. **Given** a connected agent, **When** it looks for a way to settle a Jira difference or write to Jira, **Then** no such action is offered.

---

### Edge Cases

- A story is renumbered or renamed: its Jira link follows it. If the app cannot tell which story it was, it asks.
- The linked Jira item is deleted, closed or moved to another project: the link is shown as broken, and nothing new is created without the owner's yes.
- A person's Jira token has run out: the app says so, says how to make a new one, and all other work continues.
- A person can see an item in Jira but not change it: sending says which items were refused, and what was written.
- Jira cannot be read completely: nothing is written.

## Requirements *(mandatory)*

### Functional Requirements

**Pull and send**

- **FR-001**: The owner MUST be able to start a spec from a Jira item, and the system MUST keep the item's original words unchanged in the spec.
- **FR-002**: The system MUST map each feature to one Jira epic, and each user story to one story under that epic.
- **FR-003**: The system MUST keep requirement text and approvals in GitHub, and status, assignee, sprint, rank and due date in Jira, and MUST NOT overwrite a field that the other side owns.
- **FR-004**: When the same text changed on both sides, the system MUST show the last agreed text and both versions, and MUST wait for the owner's choice.
- **FR-005**: Before each write to Jira, the system MUST show exactly what will be written, and MUST write it only after the owner confirms.
- **FR-006**: After an approval, the owner MUST be able to add it to the linked Jira item, with a link to the exact version in GitHub.
- **FR-007**: The system MUST read each item again just before it writes, and MUST write nothing when a read fails or is incomplete.
- **FR-008**: The system MUST change only its own marked section of a Jira description, and MUST leave the rest as it is.
- **FR-009**: The system MUST NOT write when nothing changed since the last sync.

**Safety and limits**

- **FR-010**: The system MUST use each person's own Jira token, MUST keep it in the key store of the operating system, and MUST NOT write it to project files, logs or anything sent to an agent.
- **FR-011**: The system MUST treat text from Jira as untrusted, and MUST show text that is hidden in it.
- **FR-012**: The system MUST record every Jira write with the time and who did it.
- **FR-013**: The system MUST NOT offer an agent any action that settles a Jira difference or writes to Jira.
- **FR-014**: The system MUST NOT allow approval while a Jira difference is open.
- **FR-015**: The system MUST be able to bring in the results of a Jira search as a list for feature 005.

### Key Entities *(include if feature involves data)*

- **Jira link**: The connection between a feature or story and a Jira item, with the last text both sides agreed on.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Syncing twice with no changes writes nothing to Jira, in 100 of 100 runs.
- **SC-002**: No Jira text or spec text is lost or overwritten without the owner's choice in any test where both sides changed.
- **SC-003**: One real item goes to the app, is clarified and approved, and comes back to Jira with nothing lost.

## Assumptions

- Tasks stay in the task list and do not become Jira items. The epic shows how many are done.
- When the owner pulls a single Jira story, it stays one item and lists the user stories inside it.
- Requirement text goes to Jira after approval, not while it is a draft.
- Jira is updated when the owner presses a button. Automatic updates come in a later version.
- **Dependency**: a working Jira Cloud site.
- **Dependency**: each person can create a Jira API token. The owner confirmed this on December 24, 2026.
- Jira holds a readable copy of the approved text. GitHub holds the approved truth.
- Trackers other than Jira are out of scope.
- **Dependency**: features 001, 002 and 005.
