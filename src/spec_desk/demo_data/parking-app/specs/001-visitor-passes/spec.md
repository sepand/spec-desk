# Feature Specification: Visitor parking passes

**Feature Branch**: `001-visitor-passes`

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "Visitors need a parking pass without a trip to the office."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Make a visitor pass (Priority: P1)

A resident makes a pass for a visitor on their phone and sees when it ends.

**Why this priority**: The office spends its mornings writing paper passes.

**Independent Test**: Make a pass for tomorrow without calling the office.

**Acceptance Scenarios**:

1. **Given** a resident who is signed in, **When** they enter a plate number and a date, **Then** a visitor pass is made and shown.
2. **Given** a home that already has passes, **When** a resident asks for one more than the limit, **Then** the system refuses it and says why.

---

### User Story 2 - Check a plate at the gate (Priority: P1)

A guard types a plate number and knows at once whether the car may come in.

**Why this priority**: Cars wait on the street while the guard looks through a paper list.

**Independent Test**: Look up three plates and get three right answers.

**Acceptance Scenarios**:

1. **Given** a guard at the gate, **When** they look up a plate, **Then** they see one answer: valid, expired or not found.

---

### User Story 3 - Know when a pass ends (Priority: P2)

Nobody is surprised when a visitor pass ends.

**Why this priority**: Most arguments at the gate are about passes that ended an hour ago.

**Independent Test**: Let a pass end and see who hears about it.

**Acceptance Scenarios**:

1. **Given** a visitor pass, **When** it expires, **Then** the system tells the right person.
2. **Given** a visitor pass that was made at 6 AM, **When** 12 hours have gone by, **Then** the pass is not valid any more.

### Edge Cases

- A visitor changes the car: the resident makes a new pass with the other plate.
- The phone has no network: the page says that the pass was not made.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Residents MUST be able to make a visitor pass with a plate number and a date.
- **FR-002**: Passes MUST be issued quickly when a resident enters a plate number.
- **FR-003**: The system MUST limit passes per home.
- **FR-004**: When a pass expires, the system MUST notify the resident or the guard.
- **FR-005**: Guards MUST be able to look up a plate and see one answer: valid, expired or not found.
- **FR-006**: A visitor pass MUST stay valid for 12 hours.

### Key Entities

- **Pass**: A permission for one car on one day, with a plate number, a home and an end time.
- **Home**: A flat with at least one resident.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 9 of 10 residents make their first pass without calling the office.
- **SC-002**: A guard gets an answer for a plate in under 10 seconds.

## Assumptions

- Every home has at least one resident with a phone.
