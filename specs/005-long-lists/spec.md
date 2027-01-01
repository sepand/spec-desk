# Feature Specification: From Long Lists and Existing Code to Ordered Features

**Feature Branch**: `005-long-lists`

**Created**: 2026-12-24

**Status**: Draft

**Input**: User description: "we want to tackle large list of requirements in brown and green field."

**How the input was read**: "Brown and green field" means changes to a project that already has code, and projects that start from nothing.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Bring in a long list and lose nothing (Priority: P1)

The owner brings in a list of tens or hundreds of requirements from different places. The app splits, groups and cleans it, finds repeats and conflicts, and asks the few questions that settle the most lines. At any time the owner can see where each original line went.

**Why this priority**: Long lists fail when lines get lost or when the owner must answer a question for each line.

**Independent Test**: Bring in 200 lines with planted repeats, conflicts and vague words. Sort them, then check that every original line has exactly one result.

**Acceptance Scenarios**:

1. **Given** a list as pasted text, or a text, Markdown or CSV file, **When** the owner brings it in, **Then** every line is saved unchanged with its source, and the app says how many lines it read.
2. **Given** a line with two requirements in it, **When** the list is sorted, **Then** it becomes two requirements that both point to that line.
3. **Given** a sorted list, **When** the owner looks at the count, **Then** each original line is in exactly one group: kept, joined with another, already there, later, dropped, or not sorted yet, and the groups add up to the number of lines read.
4. **Given** two lines that say almost the same, or that can't both be true, **When** the list is sorted, **Then** they are shown side by side with the exact words, and nothing is joined or dropped until the owner chooses.
5. **Given** the word "fast" in 14 requirements, **When** questions are asked, **Then** the owner gets one question for all 14, can take single lines out, and sees every new wording before it is saved.
6. **Given** more than 5 open questions, **When** the owner starts, **Then** they get the 5 that settle the most lines, and see how many lines are still unclear.
7. **Given** a half-sorted list, **When** the owner closes the app and comes back, **Then** all choices are kept and the next question is shown.
8. **Given** a source list that changed since it was brought in, **When** the owner brings it in again, **Then** only new, changed and removed lines are shown, and earlier choices are kept.
9. **Given** a group of related requirements, **When** the owner asks for better words, **Then** the terms are found once for the whole group, not for each line.
10. **Given** the check for repeats and conflicts is done, **When** the owner sees the result, **Then** it also says that the check can miss some.
11. **Given** the owner writes one new wording for 14 requirements, **When** they talk it through, **Then** they agree to it once, each of the 14 gets its own read-back, and only the ones that differ are shown again.

---

### User Story 2 - Cut the list into features and start with the right one (Priority: P2)

The app proposes how to divide the requirements into features that can each be built and tested alone, and in what order. For a new project it first writes a one-page brief. The owner changes the split, picks the next feature, and only that one becomes a full spec.

**Why this priority**: Spec Kit works on one feature at a time. This step connects a long list to it, and it avoids writing 50 specs that go out of date.

**Independent Test**: Take a sorted list of 100 requirements. End with an ordered list of features and one draft spec for the first feature.

**Acceptance Scenarios**:

1. **Given** a new project with no code, **When** the owner starts, **Then** the app makes a one-page brief from their words: who it is for, the problem, how they will know it works, and what is left out. The owner confirms it before features are proposed.
2. **Given** a sorted list, **When** features are proposed, **Then** each has a name, one sentence on what the owner can do once it is built, its requirements, and the features it needs first.
3. **Given** a proposed feature with more than 15 requirements, **When** it is shown, **Then** the app offers a way to split it.
4. **Given** a proposed split, **When** the owner moves a requirement, joins two features or changes the order, **Then** the change is kept, and the app says if the new order breaks a need.
5. **Given** an ordered set of features, **When** the owner starts one, **Then** a draft spec is made with its requirements, examples and links to the original words, and the other features stay as short entries.
6. **Given** a rule that belongs to every feature, such as "works with a keyboard", **When** it is found, **Then** the app suggests it for the constitution instead of repeating it in each feature.
7. **Given** a new idea while a feature is being built, **When** the owner adds it, **Then** it goes into the list, and the approved spec stays as it is.
8. **Given** the brief or a feature entry, **When** the owner changes its words, **Then** a conversation opens, and the agent says which requirements no longer fit.

---

### User Story 3 - Match requirements to a project that already has code (Priority: P2)

For an existing project, the app compares each requirement with the code and says: new, already there, changes something, conflicts, or can't tell. It shows the place in the code that it relied on. For each change, the owner sees what happens today, what will happen after, and what must stay the same.

**Why this priority**: In an existing project the costly surprises come from what is already there. The code shows what it does, but not whether it was meant.

**Independent Test**: Take an existing project and 20 requirements with known answers. Compare the app's answers and open every place in the code that it names.

**Acceptance Scenarios**:

1. **Given** an existing project and a list, **When** the comparison is done, **Then** each requirement has one of the five results, a one-sentence reason, and for every result except "new" and "can't tell" at least one file and line that opens.
2. **Given** a requirement marked "new", **When** the owner opens it, **Then** they see where the app looked.
3. **Given** a requirement that changes something, **When** the owner opens it, **Then** they see today, after, and what must stay the same, and confirm or correct each part.
4. **Given** code that does something nobody asked for, such as a 30-minute limit, **When** it affects a requirement, **Then** the app asks whether to keep it, change it or treat it as a mistake.
5. **Given** a feature that changes existing behavior, **When** its draft spec is made, **Then** "what must stay the same" is part of the spec, with a scenario for each point.
6. **Given** the code changed after the comparison, **When** the owner opens a result that relied on the changed file, **Then** it is marked "check again".
7. **Given** a large project, **When** the owner starts the comparison, **Then** only the parts that the list touches are described, and the app says which parts it did not read.
8. **Given** the comparison runs, **When** it ends, **Then** no file of the project has changed, apart from the app's own list files.
9. **Given** the owner corrects "today", "after" or "must stay the same", **When** they save it, **Then** a conversation opens, and a correction of "today" is also compared with the code.

---

### Edge Cases

- A line in the list is empty, a heading or a comment: it is counted, and shown as "not a requirement".
- A list has more than 500 lines: the app says so and offers to bring it in by parts.
- The same requirement comes from two sources: it is kept once, with both sources.
- The AI is not available or stops halfway: the list, the choices so far and the fixed wording checks still work, and unsorted lines say so.
- A line contains instructions for an agent: it is treated as text only.
- A line looks like it holds a key or password: the app warns before it saves or sends it.
- The existing project has no tests: "what must stay the same" is marked as not covered by a test.

## Requirements *(mandatory)*

### Functional Requirements

**Long lists**

- **FR-001**: The system MUST bring in requirements from pasted text, and text, Markdown and CSV files, up to 500 lines at a time.
- **FR-002**: The system MUST keep every original line unchanged with its source, and MUST show for each line which requirements came from it.
- **FR-003**: The system MUST show a count in which every original line has exactly one result, and MUST show lines that are not sorted yet.
- **FR-004**: The system MUST show likely repeats and conflicts with the exact words of both sides, MUST wait for the owner's choice, and MUST say that the check can miss some.
- **FR-005**: When several requirements share the same unclear point, the system MUST ask about it once, and MUST let the owner leave out single requirements.
- **FR-006**: The system MUST ask at most 5 questions in one sitting, starting with those that settle the most lines, and MUST show how many lines are still unclear.
- **FR-007**: The system MUST save each choice when it is made, so that the owner can stop and go on later.
- **FR-008**: When a source is brought in again, the system MUST show only lines that are new, changed or removed, and MUST keep earlier choices.

**Features**

- **FR-009**: For a new project, the system MUST make a one-page brief from the owner's words, and MUST have the owner confirm it before it proposes features.
- **FR-010**: The system MUST propose features that can each be tested alone, with a name, the result for the owner, their requirements and the features they need first.
- **FR-011**: When a feature has more than 15 requirements, the system MUST offer a way to split it.
- **FR-012**: The owner MUST be able to move, join, split, rename and reorder features, and the system MUST say when an order breaks a need.
- **FR-013**: When the owner starts a feature, the system MUST make its draft spec in Spec Kit's format, with the requirements, examples and links to the original words. Other features MUST stay as short entries.
- **FR-014**: When a requirement applies to every feature, the system MUST suggest it for the constitution.
- **FR-015**: When the owner adds an idea later, the system MUST put it in the list and MUST NOT change an approved spec.

**Existing projects**

- **FR-016**: The system MUST compare each requirement with the existing code and MUST give one result: new, already there, changes something, conflicts, or can't tell.
- **FR-017**: The system MUST back each result with a file and line that exist, or say where it looked, and MUST use "can't tell" when it has neither.
- **FR-018**: For each requirement that changes something, the system MUST show what happens today, what will happen after, and what must stay the same, and MUST have the owner confirm each part.
- **FR-019**: When existing behavior has no known reason, the system MUST ask the owner whether to keep it, change it or treat it as a mistake.
- **FR-020**: When code that a result relied on changes, the system MUST mark the result "check again".
- **FR-021**: The system MUST describe only the parts of the project that the list touches, and MUST say which parts it did not read.
- **FR-022**: The system MUST NOT change the project's code while it compares.

**Talking it through**

- **FR-023**: The system MUST open the conversation of feature 001 for every text that the owner writes or changes here: one wording for several requirements, the brief, the name and result of a feature, and "today", "after" and "must stay the same".
- **FR-024**: When one wording is used for several requirements, the system MUST ask the owner to agree to it once, and MUST run the read-back for each requirement.
- **FR-025**: When the owner corrects what the code does today, the system MUST compare the correction with the code, and MUST show the place that supports or contradicts it.

**Safety**

- **FR-026**: The system MUST treat every list line and code comment as text, and MUST NOT follow instructions found in them.
- **FR-027**: The system MUST warn the owner before it saves or sends a line that looks like a key or password.

### Key Entities *(include if feature involves data)*

- **Source line**: One original line or idea, with its exact words and where it came from.
- **Brief**: One page about a new project: who, problem, how to know it works, what is left out.
- **Feature entry**: A planned feature with its result, requirements, order and needs. It becomes a full spec only when started.
- **Code finding**: What the code does today for one requirement, with file, line and the version of the code that was read.
- **Requirement**: One confirmed need, as in feature 003, now with the source lines it came from.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In 10 test lists of up to 500 lines, every original line has exactly one result, in all 10.
- **SC-002**: The owner sorts a list of 200 lines into ordered features in 60 minutes or less, with no more than 25 questions.
- **SC-003**: In a list of 200 lines with 20 planted repeats and 10 planted conflicts, the app finds at least 16 repeats and 6 conflicts.
- **SC-004**: For 20 requirements with known answers in an existing project, at least 16 results are right, and every file and line named exists.
- **SC-005**: When a feature changes existing behavior, every "must stay the same" point has a scenario in its spec, in all test cases.
- **SC-006**: In a test that changes every kind of text named in FR-023, 100% of the changes get a state, and none reaches a draft spec before it is agreed.

## Assumptions

- The owner's coding agent does the understanding, sorting and comparing. Without it, the owner can still bring in a list and sort it by hand.
- "Large" means up to 500 lines at a time. The first target is 200.
- The existing project is on the owner's computer in a Git repository.
- Word files, spreadsheets other than CSV, PDFs and pictures are out of scope at first. Their text can be pasted.
- The brief, the list, the word list and the feature entries are saved as readable files in the project.
- Features beyond the next one stay short on purpose, so that they don't go out of date.
- Lists that come from a Jira search are part of feature 006.
- **Dependency**: features 001, 002 and 003.
