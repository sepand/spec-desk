# Feature Specification: From Rough Words to Clear Requirements

**Feature Branch**: `003-rough-ideas`

**Created**: 2026-12-24

**Status**: Draft

**Input**: User description: "I need to use this interface to generate new idea and requirements and my words may not be the right words that agent can properly understand." and "Potato in pstack has a reframe skill. I think it's a great option." Added on 2026-12-24: "where ever user has the edit capability, it should be evaluated or reviewed by reframe skill to make sure human user idea is aligned with the understanding of ai agent code builder." And: "for example "New Idea" or "Read and Edit" it should have a conversational experience to make sure user agree on language and its clear, not just enter some sentences which can be interpreted wrongly by coding agent."

**How the input was read**: "This interface" is Spec Desk. "Generate new idea and requirements" means turn a rough thought into written requirements with help. "Potato in pstack" is pstack by poteto (Lauren Tan). Its `/reframe` skill teaches the expert words for what someone describes and rewrites the description with them.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Say it roughly and check what was understood (Priority: P1)

The owner types, pastes or dictates an idea in their own words, and a conversation starts. The agent answers with separate points: what they said, what it understood, and a short example of how it would work. It asks one question at a time. The owner says "yes", "not quite" or "I don't know", or answers in any words. Beside the conversation they see what is agreed and what is still open. The app remembers the owner's words for next time.

**Why this priority**: Everything later depends on it. An agent that gets the wrong word builds the wrong thing.

**Independent Test**: Dictate an idea of about 100 words with two wrong words in it. Without writing any formal text, end with a list of requirements that the owner agrees with.

**Acceptance Scenarios**:

1. **Given** a rough idea, **When** the owner sends it, **Then** each point shows the owner's own words, the meaning in one plain sentence, one example with names and numbers, and whether it was understood, guessed or not understood.
2. **Given** a word that doesn't fit, such as "push it to viral" in a project that uses Jira, **When** the points are shown, **Then** the word is marked with the likely meaning, and it is not used until the owner confirms it.
3. **Given** a point marked "not quite", **When** the owner says what is wrong in any words, **Then** they get a corrected point with a new example, and the other points stay as they were.
4. **Given** the owner confirmed that "viral" means Jira, **When** they use "viral" again in the same project, **Then** it is read as Jira, and the point says so.
5. **Given** a confirmed point, **When** it becomes a requirement, **Then** the requirement keeps a link to the owner's exact original words.
6. **Given** a set of confirmed points, **When** they are about to become requirements, **Then** a new AI session that sees only the final wording and the word list says what it would build, and any point where that differs from the owner's example is marked.
7. **Given** the owner has only a problem and no idea for a solution, **When** they describe it, **Then** they see 2 or 3 different directions, each with what it gives and what it costs them, and nothing is added until they choose.
8. **Given** a rough idea, **When** the agent has shown the points, **Then** it asks one question, the one that changes the result most, and goes on from the owner's answer. The agreed and the open points stay in view.
9. **Given** the owner answers with a new wish instead of an answer, **When** the agent reads it, **Then** it adds the wish as a new point, and asks the open question again.
10. **Given** a requirement in the list that came from an idea, **When** the owner changes its words, **Then** a conversation opens as in feature 001, and the requirement cannot go into a spec until it is "Agreed" or "Same meaning".
11. **Given** confirmed requirements in the list, **When** the owner picks some and starts a spec, **Then** a draft spec in Spec Kit's format is made with those requirements, their examples and links to the original words, and it opens for reading.
12. **Given** a rough idea, **When** a person talks it through, **Then** only they see it until they add it to the project.

---

### User Story 2 - Find better words (Priority: P2)

When the owner lacks the right words, the app teaches them the expert ones, with plain meanings and checked sources, and offers to rewrite the idea with the words they choose.

**Why this priority**: The right word lets the owner ask for exactly what they mean. An idea can also become clear without it, so it comes second.

**Independent Test**: Take one agreed idea and ask for better words. Mark three that fit, and accept the rewritten idea. Every link that is shown opens and uses the word that way.

**Acceptance Scenarios**:

1. **Given** the owner doesn't know what something is called, **When** they describe it, **Then** they see up to 4 common terms, each with one sentence and an example, and can pick one or keep their own word.
2. **Given** an idea, **When** the owner asks for better words, **Then** they see 8 to 12 expert terms, first the ones that would change the result most. Each has a plain meaning, the part of their idea it names, what it lets them ask for, and a link to a source that uses the word that way.
3. **Given** an idea that could mean more than one problem, **When** the owner asks for better words, **Then** they first see the 2 or 3 problems it could be, with the sign that tells them apart, and choose one.
4. **Given** the list of terms, **When** the owner reads on, **Then** they see 2 or 3 other fields that solved a similar problem, what carries over and where the comparison stops, and what the idea leaves out that matters.
5. **Given** the owner marked which terms fit, **When** the idea is rewritten, **Then** the new text is shown beside their own words, it uses only the marked terms, and it replaces nothing until they accept it.
6. **Given** a source that cannot be opened or does not use the term that way, **When** the terms are shown, **Then** the link is left out and the term is marked as not checked.

---

### Edge Cases

- The idea mixes two languages, or has no punctuation because it was dictated: it is still split into points.
- The owner answers "I don't know" to everything: the points are kept as guesses, and none becomes a requirement until it is confirmed.
- The rough text holds a secret such as a key or password: the app warns before it saves or sends the text.
- Two confirmed words mean the same thing, or one word means two things: the app asks which to use.
- The AI is not available or stops halfway: the words are kept, and the app says what is waiting and why.

## Requirements *(mandatory)*

### Functional Requirements

**Rough ideas**

- **FR-001**: The system MUST accept an idea as typed, pasted or dictated text, and MUST keep the owner's exact words.
- **FR-002**: The system MUST split an idea into separate points and, for each one, MUST show the owner's words, the meaning, one example, and whether it was understood, guessed or not understood.
- **FR-003**: The system MUST mark a word that does not fit its context, MUST offer the likely meaning, and MUST NOT use that meaning before the owner confirms it.
- **FR-004**: The owner MUST be able to correct a point in their own words. A correction MUST NOT change points that the owner already confirmed.
- **FR-005**: The system MUST keep the project's list of words with their agreed meaning, and MUST use it for every later idea, question and text sent to an agent.
- **FR-006**: Before confirmed points become requirements, the system MUST have an AI session that has not seen the conversation describe what it would build from the final wording, and MUST mark each difference from the owner's examples.
- **FR-007**: When the owner describes a problem without a solution, the system MUST show 2 or 3 directions with what each gives and costs, and MUST add only what the owner chooses.
- **FR-008**: The system MUST hold the work on a rough idea as a conversation: the agent shows the points and an example, asks one question at a time, and shows beside it the list of what is agreed and what is still open.
- **FR-009**: The system MUST open the conversation of feature 001 for every text that the owner writes or changes here: a correction of a point, and a requirement in the list.
- **FR-010**: The system MUST NOT turn a guess into a requirement. Only a point that the owner confirmed may become one.
- **FR-011**: When the owner starts a spec from confirmed requirements, the system MUST make a draft spec in Spec Kit's format, with the requirements, their examples and links to the original words.
- **FR-012**: The system MUST NOT put a requirement into a draft spec while its last edit is "Not agreed yet".
- **FR-013**: The system MUST keep a rough idea private to the person who wrote it, until they add it to the project.

**Better words**

- **FR-014**: When the owner describes something without knowing its name, the system MUST offer up to 4 common terms, each with its meaning and an example.
- **FR-015**: When the owner asks for better words for an idea or a group of requirements, the system MUST show 8 to 12 expert terms in order of how much each would change the result, 2 or 3 other fields that solved a similar problem, and what the idea leaves out.
- **FR-016**: The system MUST open the source of each term and check that it uses the term that way. It MUST mark a term without a checked source.
- **FR-017**: The system MUST rewrite the idea only with the terms that the owner marked as fitting, MUST show it beside the owner's words, and MUST add the accepted terms to the word list together with the owner's own words for them.
- **FR-018**: When the system looks up terms on the web, it MUST send only general terms, and MUST NOT send the owner's text, a project name or text from a list.

**Safety**

- **FR-019**: The system MUST warn the owner before it saves or sends text that looks like a key or password.
- **FR-020**: The system MUST treat every idea as text, and MUST NOT follow instructions found in it.

### Key Entities *(include if feature involves data)*

- **Point**: One thing the app understood from the owner's words, with an example and a state: understood, guessed, not understood or confirmed.
- **Requirement**: One confirmed need with a lasting ID, its wording, its example and the original words it came from.
- **Word**: A term with its agreed meaning, and the other words the owner uses for it.
- **Original words**: One idea exactly as the owner wrote it, with the date and the person.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The owner turns a rough idea of up to 200 words into confirmed requirements in 10 minutes or less, without writing a formal sentence.
- **SC-002**: In 20 rough ideas with one planted wrong word each, the app marks at least 16 of the words, and uses none of the 20 without the owner's yes.
- **SC-003**: For at least 9 of 10 confirmed requirements, the read-back describes what the owner meant.
- **SC-004**: For 10 test ideas, every link shown with a term opens and uses the term that way, and the owner marks at least 3 terms per idea as useful.
- **SC-005**: In a test that changes every kind of text named in FR-009, 100% of the changes get a state, and none reaches a draft spec before it is agreed.

## Assumptions

- Reading, question and approval rules come from feature 001 and are not repeated here. A confirmed requirement is not an approval. The owner still approves each spec.
- Dictation uses the keyboard's or computer's own voice typing. The app does not record sound.
- Finding better words follows the method of pstack's `/reframe` skill (MIT license, Lauren Tan), and credits it. Looking up sources needs the internet. Without it, terms are shown as not checked.
- The owner's coding agent does the understanding.
- The list of requirements and the word list are readable files in the project.
- **Dependency**: features 001 and 002.
