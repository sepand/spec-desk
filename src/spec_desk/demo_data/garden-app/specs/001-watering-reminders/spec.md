# Feature Specification: Watering reminders

**Feature Branch**: `001-watering-reminders`

**Created**: 2026-12-20

**Status**: Draft

**Input**: User description: "People share a garden and forget whose turn it is to water."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Hear about my turn (Priority: P1)

A gardener gets a reminder on the day when it is their turn to water.

**Why this priority**: Plants die when two people each think it was the other one's turn.

**Independent Test**: Set a turn for today and get one reminder.

**Acceptance Scenarios**:

1. **Given** a plan with a turn for Ana today, **When** it is 7 AM, **Then** Ana gets one reminder with the name of the bed.
2. **Given** a reminder for a turn, **When** Ana marks the bed as watered, **Then** the others see who watered it and when.

### Edge Cases

- It rained more than 5 mm in the night: the reminder says that watering is not needed.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST send one reminder at 7 AM to the gardener whose turn it is.
- **FR-002**: The reminder MUST show the name of the bed and the date of the last watering.
- **FR-003**: Gardeners MUST be able to mark a bed as watered, and the others MUST see who watered it and when.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In 30 days, no bed stays dry for more than 3 days.

## Assumptions

- Every gardener has a phone with a mail app.
