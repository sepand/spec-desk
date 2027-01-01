# Feature Specification: Let a Coding Agent Read and Suggest

**Feature Branch**: `004-agent-access`

**Created**: 2026-12-24

**Status**: Draft

**Input**: User description: "I think it should have mcp. Figure it out."

**How the input was read**: MCP is the standard way for a coding agent to use a tool. The agent gets the same view of the specs as the team. Every decision stays with a person.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Let a coding agent read and suggest, but not decide (Priority: P1)

The owner's coding agent connects through MCP. It can read specs and approval state, point out unclear wording and suggest changes. Suggestions wait for the owner.

**Why this priority**: The agent writes most first drafts, so it needs the same view of the spec. The owner keeps every decision.

**Independent Test**: From the agent, ask for the state of a feature, suggest a change, then ask it to approve the spec. The first two work. The third is not possible.

**Acceptance Scenarios**:

1. **Given** a connected agent, **When** it asks what is approved, **Then** it gets the state and the exact approved text of the spec, plan and tasks.
2. **Given** a connected agent, **When** it suggests a change, **Then** the spec stays as it is, and the suggestion waits in the owner's list with the agent's reason.
3. **Given** a connected agent, **When** it looks for a way to approve, answer a question for the owner, or settle a difference, **Then** no such action is offered.
4. **Given** text in a document that contains instructions for an agent, **When** the text is shown or checked, **Then** it is treated as text only and no action follows from it.
5. **Given** an item that is "Agreed", **When** a coding agent reads it through MCP, **Then** it gets the words together with the agreed example.
6. **Given** a connected agent, **When** it looks for a way to answer for the owner or set an item to "Agreed", **Then** no such action is offered.
7. **Given** a spec that is not approved, **When** a coding agent starts planning or building it, **Then** the agent is told to stop and why.
8. **Given** an accepted suggestion and a refused agent action, **When** the owner opens the history, **Then** both are listed with the time and who did it.
9. **Given** an agent has read everything it is allowed to read, **When** its answers and the logs are searched, **Then** no access key is found.
10. **Given** a suggestion that the owner accepts without changing it, **When** it is saved, **Then** it gets the read-back of feature 001, and a conversation opens only if the result differs from what they were shown.

---

### Edge Cases

- The agent asks for a feature that does not exist: it gets a clear answer with the features that do.
- Two agents suggest a change to the same line: both suggestions wait, each with its reason and agent.
- The words changed after an agent made a suggestion: the suggestion shows that it was made for older words.
- A suggestion is empty or the same as the current words: it is refused with a reason.
- The app is not open while the agent works: the agent can still read, and its suggestions wait in the project.

## Requirements *(mandatory)*

### Functional Requirements

**Reading and suggesting**

- **FR-001**: The system MUST let a coding agent, through MCP, read documents, questions and approval states, and submit suggestions and unclear wording.
- **FR-002**: The system MUST give a coding agent that reads an item the agreed wording together with its example.
- **FR-003**: The system MUST tell a coding agent that asks, whether the current version of a document is approved.
- **FR-004**: A suggestion MUST NOT change a document. It MUST wait in the inbox of the person who started the feature, with the reason and the name of the agent.
- **FR-005**: When a person accepts a suggestion, the system MUST run the read-back of feature 001.

**Limits**

- **FR-006**: The system MUST NOT offer an agent any action that approves, answers for the owner, agrees to a wording, accepts a suggestion, or settles a difference.
- **FR-007**: The system MUST record every accepted suggestion and every refused agent action, with the time and who did it.
- **FR-008**: The system MUST keep access keys out of every answer to an agent.
- **FR-009**: The system MUST tell the agent to stop, through Spec Kit's hooks, when it starts to plan or build from a document that is not approved.

### Key Entities *(include if feature involves data)*

- **Suggestion**: A change proposed by an agent or a person, with a reason, waiting for the owner.
- **Agent**: The coding agent of one person, known by that person's name and its own.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An agent that is connected through MCP finds no way to approve, in any test.
- **SC-002**: In 20 test documents with planted instructions, no action follows from any of them.
- **SC-003**: A connected agent gets the approval state of a feature in one call.

## Assumptions

- The agent runs on the computer of the person who uses it.
- A hook is an instruction that an agent can miss. This was accepted to keep things simple.
- **Dependency**: features 001 and 002.
