# Feature Specification: Work on Specs as a Small Team

**Feature Branch**: `002-small-team`

**Created**: 2026-12-24

**Status**: Draft

**Input**: User description: "what if i have a group of users that i work with, its not always just me who work on spec, we have a small team and working on different projects" and "i just want to be clear, we are working as a small team, there is no SSO to be integrated, make it simple though it may not be the best and most secure way"

**How the input was read**: A few people write, talk through and approve specs together, in several projects. Each project is one GitHub repository. Simple comes first: whoever can write to the repository is on the team, everyone has the same rights, and one teammate's click approves a document.

## Clarifications

### Session 2026-12-24

- Q: How does a small team share its work? → A: Through GitHub. Each person runs the app on their own computer. There is no shared server.
- Q: Who may approve? → A: Any teammate except the person who asks for the approval.
- Q: Is single sign-on needed? → A: No. The app uses the GitHub sign-in that each person already has on their computer.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See what waits on me (Priority: P1)

Each person has their own inbox. It collects what waits on them from all their projects and says where each entry came from.

**Why this priority**: With several people, "somebody should look at this" means that nobody does.

**Independent Test**: In two projects with three people, create one open point of each kind. Each point is in the inbox of the right person.

**Acceptance Scenarios**:

1. **Given** a person with three projects, **When** they open the app, **Then** they see one inbox with the entries from all three, and can show one project only.
2. **Given** unclear wording or an edit that is not agreed, **When** it is found, **Then** it goes to the person who wrote the line.
3. **Given** a Jira difference, two versions of a line, or a suggestion from an agent, **When** it is found, **Then** it goes to the person who started the feature.
4. **Given** something that somebody else has to do, **When** the person opens the inbox, **Then** they see it under "Waiting for others" with a name.

---

### User Story 2 - Get a teammate's yes (Priority: P1)

When a document is ready, somebody asks for approval. Any other person on the project reads what changed and approves the whole document with one click.

**Why this priority**: A second pair of eyes finds what the writer no longer sees.

**Independent Test**: Ask for approval as one person. Confirm that this person can't give it, and that one other person can.

**Acceptance Scenarios**:

1. **Given** a document with nothing in the way, **When** a person asks for approval, **Then** the others get it in their inbox, and the person who asked sees no approve button.
2. **Given** a request, **When** one other person approves it, **Then** the document is approved, and the request leaves the other inboxes.
3. **Given** an approved document, **When** its words change, **Then** it is "Changed since approval", and the next request shows only what changed.
4. **Given** a project with one person, **When** they approve their own document, **Then** it counts.

---

### User Story 3 - Change the same spec without losing words (Priority: P1)

People work on the same spec, each on their own computer. Changes to different lines are joined. Two versions of the same line are kept until somebody chooses.

**Why this priority**: One lost change is enough for a team to go back to sending files around.

**Independent Test**: Let two people change one spec at the same time, one line in common and one not. Nothing is lost, and only the common line needs a person.

**Acceptance Scenarios**:

1. **Given** a person saved a change, **When** a teammate has the same feature open, **Then** they see it within 1 minute, with the name of the writer.
2. **Given** two people changed different lines, **When** their changes meet, **Then** both are kept without a question.
3. **Given** two people changed the same line, **When** their changes meet, **Then** the person who started the feature sees both versions and chooses, and the line stays open until then.
4. **Given** no network, **When** a person works on, **Then** everything is saved on their computer and shared when the network is back.

---

### User Story 4 - Mean the same thing as a team (Priority: P2)

A person can ask a teammate a question in the conversation about a line. A teammate who reads a line differently can say so.

**Why this priority**: Two people can each agree with the agent and still mean different things.

**Independent Test**: Give two people the same line, and let the second one read it differently. The line can't be approved until the difference is settled.

**Acceptance Scenarios**:

1. **Given** a question that the writer can't answer, **When** they ask a teammate in the conversation, **Then** it is in the teammate's inbox, and the line waits for the answer.
2. **Given** a line that is "Agreed", **When** a teammate says "I read this differently", **Then** the line is "Not agreed yet" again, and the agent shows both readings and asks the writer.
3. **Given** a conversation with several people, **When** anyone opens it, **Then** each message shows a name.

---

### Edge Cases

- Everybody who could approve is away: the request waits. It can be taken back at any time.
- Two people send the same approved text to Jira: the second one is told that nothing has changed.
- A person changes the file in their own editor: the name comes from Git.
- A person can read the repository but not write to it: they can read everything and approve nothing.
- A person leaves the team: somebody removes them from the repository in GitHub. The person who started the feature gets their open entries.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST treat everyone who can write to a project's GitHub repository as a member with the same rights. It MUST NOT need an account, a sign-in or a team list of its own.
- **FR-002**: The system MUST give each person their own inbox for all their projects, and MUST show the project and the source of each entry.
- **FR-003**: Unclear wording and edits that are not agreed MUST go to the writer of the line. Jira differences, two versions of a line and suggestions from agents MUST go to the person who started the feature.
- **FR-004**: The system MUST show each person what they wait for, and from whom.
- **FR-005**: The system MUST let any member ask for the approval of a document, and any other member give it. In a project with one member, that member MUST be able to approve alone.
- **FR-006**: One yes MUST be enough for the whole document.
- **FR-007**: The system MUST share saved changes, conversations, open entries and approvals through the project's GitHub repository, and MUST look for changes of others at least once a minute while it is open.
- **FR-008**: The system MUST join changes to different lines. It MUST NOT choose between two versions of the same line.
- **FR-009**: Without a network, the system MUST go on working and MUST share the changes later.
- **FR-010**: A member MUST be able to ask another member a question in a conversation. The line MUST NOT become "Agreed" while the question is open.
- **FR-011**: A member MUST be able to say that they read a line differently. The line MUST then be "Not agreed yet".
- **FR-012**: The system MUST show the name of each person in a conversation, and MUST NOT let an agent agree or approve.

### Key Entities *(include if feature involves data)*

- **Project**: One GitHub repository with its features, word list and Jira site.
- **Member**: A person who can write to that repository, known by their GitHub name.
- **Entry**: One thing that waits on a person: its kind, project, line and source.
- **Request**: A question for approval of one document, with who asked and who said yes.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Each person can say within 10 seconds of opening the app what waits on them.
- **SC-002**: In a test with 3 people, 2 projects and 20 open points, each point is in the right inbox.
- **SC-003**: In 50 test runs in which two people change the same spec at the same time, no words are lost.
- **SC-004**: A teammate who gets a request approves it in 3 clicks or fewer after opening the app.
- **SC-005**: A new person with access to the repository sees their inbox within 10 minutes after starting to install the app.

## Assumptions

- A team has 2 to 10 people. Everyone has a GitHub account and installs the app.
- The team trusts each other. A simple record in Git shows who approved what. It does not prove it: somebody with write access, or an agent that uses their GitHub sign-in, could change it. This was accepted for the sake of simplicity.
- Members don't type in the same text at the same moment. For that, a shared server would be needed.
- Single sign-on, roles, a list of approvers, special approval keys and reports for audits are out of scope.
- **Dependency**: feature 001.
- Jira differences and suggestions from agents get their place in the inbox here. They appear once features 004 and 006 are built.
