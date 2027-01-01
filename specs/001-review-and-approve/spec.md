# Feature Specification: Read, Clarify and Approve Specs

**Feature Branch**: `001-review-and-approve`

**Created**: 2026-12-24

**Status**: Draft

**Input**: User description: "I'm using github sdd framework for development. I need an easy interface to read spec, task and plan as human. Be able to enhance it and approve it to github. [...] Consider i want best user experience and product should resolve human lack of clarity in describing requirements." Added on 2026-12-24: "where ever user has the edit capability, it should be evaluated or reviewed by reframe skill to make sure human user idea is aligned with the understanding of ai agent code builder." And: "for example "New Idea" or "Read and Edit" it should have a conversational experience to make sure user agree on language and its clear, not just enter some sentences which can be interpreted wrongly by coding agent."

**How the input was read**: "github sdd framework" is GitHub Spec Kit. "Resolve human lack of clarity" means make each requirement clear and testable, with the person deciding what it means. "Reframe skill" is pstack's `/reframe`, and "ai agent code builder" is the coding agent that will build the feature.

## Clarifications

### Session 2026-12-24

- Q: Which edits does the reframe check cover? → A: Every place where the owner can edit.
- Q: How does the check work for the owner? → A: As a conversation, until both agree on the language and it is clear. Not only as sentences to fill in.
- Q: How does each person sign in? → A: The app has no login of its own. It uses the GitHub sign-in that is already on the person's computer.
- Q: How strict must the approval be? → A: Simple. One click by a person, and a readable record in Git. The record shows who approved, but it does not have to prove it.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Read a feature and see what needs me (Priority: P1)

The owner opens a project that uses Spec Kit and sees each feature with the state of its spec, plan and tasks. They read any of the three as a clean page instead of raw Markdown, jump between linked items, and see first what waits on them.

**Why this priority**: Nothing else works if reading is still a chore. It is useful alone, from the first day.

**Independent Test**: Open a project with two features. Without opening a file, say which one needs attention and why, then read its spec, plan and tasks.

**Acceptance Scenarios**:

1. **Given** a project with two features, **When** the owner opens the app, **Then** they see both features, the approval state of each document, and a list of what waits on them, most urgent first, with where each entry came from. The app fills this list by itself, and only the owner sees it.
2. **Given** a spec with user stories and requirements, **When** the owner opens it, **Then** each story, scenario and requirement is shown as its own item with its ID, and an ID mentioned in the plan or tasks opens that item.
3. **Given** a document was changed outside the app while it is open, **When** the change is saved, **Then** the page shows the new text within 3 seconds and marks what changed since the owner last read it.
4. **Given** a document has a section the app does not recognize, **When** the owner opens it, **Then** the section is shown as readable text and is never dropped.
5. **Given** a document with a hidden comment or invisible characters, **When** the owner opens it, **Then** the hidden text is shown and marked as hidden.

---

### User Story 2 - Turn an unclear requirement into a clear one (Priority: P1)

The app points at wording that could be built in more than one way. For each one it shows the exact words, two different things a developer could build from them, and a few answers to choose from. The owner picks one or writes their own, sees the new wording beside the old, and accepts it.

**Why this priority**: This is the reason for the product. Clear requirements prevent rework in the plan, the tasks and the code.

**Independent Test**: Take a spec with 10 planted unclear requirements. Work through the questions. Give the result to a second reader and check that they describe the same behavior as the owner.

**Acceptance Scenarios**:

1. **Given** a requirement that says "issued quickly", **When** the owner opens it, **Then** the word is marked, with one sentence on why it matters and at least two possible readings.
2. **Given** an open question, **When** the owner picks an answer, **Then** they see the old and new wording, and every other place that would change, before anything is saved.
3. **Given** the owner does not know the answer yet, **When** they choose "Not sure yet", **Then** the suggested answer is used, marked as an assumption in the spec, and listed again at approval.
4. **Given** the owner says the wording is fine, **When** the same wording is checked again, **Then** the same question does not come back.
5. **Given** the owner edits a line by hand, **When** they type wording that cannot be tested, **Then** they are told while typing and can still save it.
6. **Given** the last question is answered, **When** the owner finishes, **Then** they see a plain summary of what was decided and can correct it.
7. **Given** a spec with 12 unclear points, **When** the owner starts answering, **Then** they get at most 5 questions, starting with the one that most of the feature depends on, and see that 7 remain.
8. **Given** the owner has accepted an answer, **When** they open the spec file outside the app, **Then** the question and the answer are listed under Clarifications.
9. **Given** the owner changed a line by hand, **When** they undo the edit, **Then** the earlier text is back and no other line has changed.

---

### User Story 3 - Approve an exact version and check it later (Priority: P1)

When nothing is unclear, the owner approves the spec. The approval is tied to those exact words, saved in GitHub with the spec, and can be checked later. If the words change, the approval stops counting and the owner sees only what changed.

**Why this priority**: An approval that does not say what was approved is worth little. This also stops an agent from building an older or altered version.

**Independent Test**: Approve a spec, change one word, and confirm that the app says it is no longer approved. Undo the change and confirm that the approval counts again.

**Acceptance Scenarios**:

1. **Given** a spec with an open question, **When** the owner opens approval, **Then** they see what is in the way and cannot approve yet.
2. **Given** a spec with nothing in the way, **When** the owner approves it, **Then** one click is enough, and the record shows who approved, when, and which exact version.
3. **Given** an approved spec, **When** any requirement text changes, **Then** its state becomes "Changed since approval", and the approvals of its plan and tasks become "Check again".
4. **Given** an approved task list, **When** a task is ticked as done, **Then** the approval still counts.
5. **Given** any past approval, **When** the owner checks it, **Then** they see whether the current words match it, and the words as they were approved.
6. **Given** an approval, an accepted answer and an edit, **When** the owner opens the history, **Then** all three are listed with the time and who did it.
7. **Given** the owner has read, edited and approved a spec, **When** the project files and the logs are searched, **Then** no access key is found, and no document text went anywhere except GitHub and the owner's coding agent.

---

### User Story 4 - Talk an edit through until both mean the same (Priority: P1)

Wherever the owner can write or change words that a coding agent will later read, the edit opens a conversation instead of only a text box. The agent goes first: it says what it would build from these words, with an example, and asks the one question that matters most. The owner answers in their own words. Beside the conversation, a panel shows the wording and the example they agree on so far. It uses the method of pstack's reframe skill. At the end, a new session of the coding agent, which sees only the agreed words, says what it would build. The edit counts only when both match.

**Why this priority**: Typed sentences can be read in more than one way, and a hand-made edit is the easiest way for one to get into an approved spec.

**Independent Test**: In a spec that is ready for approval, change one requirement so that it can be read in two ways. Talk it through in everyday words. Confirm that it cannot be approved until the wording is agreed and the read-back matches.

**Acceptance Scenarios**:

1. **Given** a requirement, a plan part or a task, **When** the owner changes its words and leaves the field, **Then** the new words are saved as a draft, the item shows "Not agreed yet", and a conversation about it opens beside the text.
2. **Given** a new conversation, **When** the agent writes first, **Then** it says what it would build now in one sentence, gives one example with names and numbers, says what differs from before, and asks one question. It never only asks "is this clear?".
3. **Given** the agent's question, **When** the owner answers in any words, **Then** the agent says what it understood from the answer, and the panel shows the new wording and example with the changed words marked.
4. **Given** the owner says that the agent got it wrong, **When** they explain it in any words, **Then** they get a corrected meaning with a new example, and points they already agreed on stay as they were.
5. **Given** an expert word that fits what the owner describes, **When** the agent offers it, **Then** it explains the word in one plain sentence, and the word goes into the wording only if the owner says yes.
6. **Given** an answer that contradicts an earlier one or another requirement, **When** the owner sends it, **Then** the agent shows both and asks which one counts. It does not just agree.
7. **Given** every point is settled, **When** the agent shows the final wording and example, **Then** the owner agrees to those exact words with one button. A "yes" to a single question is not agreement to the final wording.
8. **Given** the owner agreed, **When** a new session of the coding agent sees only the agreed words and describes something else, **Then** the difference is shown in the conversation, and the item stays "Not agreed yet".
9. **Given** the owner wants to keep words that the agent reads differently, **When** they say so, **Then** the agent asks for one example, the example is kept with the item, and the read-back runs again.
10. **Given** a corrected typing mistake, **When** the agent finds that the meaning is the same, **Then** the item shows "Same meaning", no conversation opens, and the edit is listed at approval.
11. **Given** a changed plan part or task, **When** the conversation starts, **Then** the agent also says which requirement it serves, and whether it still does what the approved spec says.
12. **Given** a suggested answer that the owner takes without changing it, **When** it is saved, **Then** it gets the read-back, and a conversation opens only if the result differs from what they were shown.
13. **Given** a line that was changed outside the app, by the owner or by an agent, **When** the owner opens the app, **Then** the line shows "Not agreed yet" and can be talked through in the same way.
14. **Given** a word whose agreed meaning the owner changes, **When** they save it, **Then** they first see how many items use the word, and each of them becomes "Not agreed yet".
15. **Given** an edit that is "Not agreed yet", **When** the owner opens approval, **Then** the edit is listed as in the way and they cannot approve yet.
16. **Given** a conversation that is not finished, **When** the owner leaves and comes back, **Then** it goes on where it stopped, and nothing they said is lost.
17. **Given** an item that is "Agreed", **When** the owner asks why it says this, **Then** they see the conversation that led to the wording.
18. **Given** the coding agent cannot be reached, **When** the owner edits, **Then** the words are saved, the app says that the conversation is waiting and why, and it starts when the agent is back.
19. **Given** an edit the owner undoes, **When** the earlier words are back, **Then** the earlier agreement counts again.
20. **Given** a conversation with 5 questions asked, **When** something is still open, **Then** the agent stops asking, lists what is open, and lets the owner go on or come back later.

---

### Edge Cases

- Two features change the same requirement: each keeps its own approval, and the app shows that both touch it.
- The owner approves while the file changes in the background: the approval is refused and the new text is shown.
- A spec is imported with approvals made elsewhere: they are shown as history and do not count.
- The owner changes many lines at once, for example by pasting: the agent goes through them in one conversation, the unclear ones first.
- The owner changes the text by hand in the middle of a conversation: the agent goes on from the new words.
- An edit deletes a requirement: the agent says what it would no longer build, and the owner agrees to that.
- The owner answers only "ok" or "whatever" to a question with two choices: the agent does not count it as a choice and asks which one.
- The owner changes to another coding agent after a read-back: the app shows which agent did it, and offers to run it again with the new one.
- The network is down: reading, editing and answering questions still work. Approvals that need the network are listed as not sent.
- A document has more than 2,000 lines, or a task list has more than 300 tasks: it opens within 2 seconds, and tasks are grouped by phase with a count for each.
- The project has no spec yet: the app says so and shows how to start one with Spec Kit.

## Requirements *(mandatory)*

### Functional Requirements

**Reading**

- **FR-001**: The system MUST show every feature in a Spec Kit project with the state of its spec, plan and tasks: not approved, approved, changed since approval, or check again.
- **FR-002**: The system MUST show stories, scenarios, requirements, plan sections and tasks as separate items with their IDs, and MUST link each mentioned ID to its item.
- **FR-003**: When the owner opens the app, the system MUST list what waits on them before anything else, and MUST show for each entry where it came from: the wording check, an edit that is not agreed, or an approval. Later features add their own kinds. An entry MUST leave the list when it is settled.
- **FR-004**: When a document changes after the owner last read it, the system MUST mark the changed items and show the old text on request.

**Clarifying and editing**

- **FR-005**: The system MUST check each requirement for these problems: a word that cannot be measured, a choice left open, a missing number or unit, a missing actor, no matching acceptance scenario, a term used with two meanings, and a conflict with another requirement.
- **FR-006**: For each problem, the system MUST show the exact words, why it matters in one sentence, at least two readings, and 2 to 4 answers with one suggested, plus the owner's own wording, "Not sure yet" and "It's fine as it is".
- **FR-007**: The system MUST show at most 5 questions in one sitting, ordered by how much of the feature depends on the answer, and MUST say how many remain.
- **FR-008**: Before a change is saved, the system MUST show the old text, the new text and every other place it affects.
- **FR-009**: The system MUST record each question and answer in the spec, in the place where Spec Kit records clarifications.
- **FR-010**: The owner MUST be able to edit any line of the spec, plan or tasks, and undo the edit.
- **FR-011**: The system MUST NOT change any text that the owner did not change or accept.

**Approving**

- **FR-012**: The system MUST NOT allow approval while a question is open, while an edit is "Not agreed yet", or while the shown text differs from the saved text.
- **FR-013**: When the owner approves, the system MUST save who approved, when, and which exact version in a readable file next to the document in GitHub.
- **FR-014**: The system MUST offer approval only on its page, as one click of a person, and MUST NOT offer it to an agent.
- **FR-015**: In a project with one member, the author MUST be able to approve their own document. In a project with more members, another member approves. Feature 002 adds that.
- **FR-016**: When the words of an approved document change, the system MUST stop counting its approval and MUST mark the approvals of the documents that depend on it as "check again". Ticking a task MUST NOT count as a change.
- **FR-017**: The system MUST show every past approval.

**Talking every edit through**

- **FR-018**: The system MUST open a conversation for every text that the owner writes or changes and that a coding agent will later read. In this feature that means a line of a spec, plan or task list, the owner's own answer to a question, an added example and the agreed meaning of a word. Ticking a task, changing an order, searching and settings MUST NOT start one.
- **FR-019**: When the owner leaves a changed field, the system MUST save the words as a draft and MUST mark the item "Not agreed yet". The owner MUST be able to leave a conversation at any time and go on later without losing anything.
- **FR-020**: The agent MUST write first, following the method of pstack's reframe skill in a short form. It MUST say what it would build now in one sentence, one example with names and numbers, what differs from before, and what the edit leaves out.
- **FR-021**: The agent MUST ask one question at a time, starting with the one whose answer would change the result most, and at most 5 in one conversation. The owner MUST be able to answer in any words or pick a suggested answer.
- **FR-022**: Beside the conversation, the system MUST always show the wording, the example and the open points as they stand, and MUST mark what the last answer changed.
- **FR-023**: The agent MAY offer up to 3 expert words in a conversation. It MUST explain each in one plain sentence, and MUST use it in the wording only after the owner says yes.
- **FR-024**: When an answer contradicts an earlier answer or another requirement, the agent MUST show both and MUST ask which one counts.
- **FR-025**: The system MUST ask the owner to agree to the exact final wording and example. Then it MUST have a new session of the coding agent, which sees only those words, the example and the word list, say what it would build, and MUST show each difference in the conversation.
- **FR-026**: The system MUST show one state for each changed item: "Not agreed yet", "Same meaning" or "Agreed". An item MUST become "Agreed" only when the owner agreed to the exact wording and the read-back shows no difference. An agent MUST NOT be able to agree for the owner.
- **FR-027**: When the owner keeps words that the agent reads differently, the system MUST ask for an example and MUST keep it with the item.
- **FR-028**: When the owner changes a plan part or a task, the agent MUST also say which requirement it serves, and whether it still does what the approved spec says.
- **FR-029**: When the owner accepts words that they did not write, such as a suggested answer, the system MUST run the read-back, and MUST open a conversation only when the result differs from what they were shown.
- **FR-030**: When an edit did not change the meaning, the system MUST NOT open a conversation, and MUST list the edit at approval.
- **FR-031**: The system MUST treat words that were changed outside the app in the same way as an edit in the app.
- **FR-032**: When the owner changes the agreed meaning of a word, the system MUST show how many items use it before saving, and MUST mark those items "Not agreed yet".
- **FR-033**: When the coding agent cannot be reached, the system MUST keep the edit, MUST say that the conversation is waiting and why, and MUST start it when the agent is back.
- **FR-034**: The system MUST keep each conversation, the agreed wording and the example with the item in the project's files, and MUST show them to the owner on request.

**Safety**

- **FR-035**: The system MUST treat text from GitHub, documents and agents as untrusted content, and MUST show text that is hidden in the source.
- **FR-036**: The system MUST keep access keys out of project files, logs and anything sent to an agent.
- **FR-037**: The system MUST run on the own computer of each person who uses it, and MUST send document text only to GitHub and to the coding agent the owner uses.
- **FR-038**: The system MUST record every approval, settled question and agreed edit, with the time and who did it.

### Key Entities *(include if feature involves data)*

- **Feature**: One piece of work with a spec, a plan and tasks.
- **Document**: The spec, plan or task list of a feature, with its current words and its state.
- **Item**: A story, scenario, requirement, plan section or task inside a document, with a lasting identity.
- **Question**: An unclear point, with the words it refers to, its readings, its answers and what the owner chose.
- **Conversation**: What the owner and the agent said about one changed item, with the words before and after, the agreed wording and example, what the coding agent read back, which agent it was, and the state.
- **Approval**: A person's yes to the exact words of one document at one time.
- **Activity record**: One entry in the history of approvals, settled questions and agreed edits.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The owner can say what waits on them within 10 seconds of opening the app.
- **SC-002**: The owner can read, clarify and approve a spec with 15 requirements and 5 unclear points in 20 minutes or less.
- **SC-003**: In a spec with 10 planted unclear requirements, the app finds at least 8 and raises no more than 3 questions that the owner calls unnecessary.
- **SC-004**: After clarifying, a second reader who sees only the spec describes the same behavior as the owner for at least 9 of 10 requirements.
- **SC-005**: Every change to the words of an approved document is noticed, in 100 of 100 test changes, with no false alarm when only tasks are ticked.
- **SC-006**: In 20 test edits that say something other than the owner's example, the app shows the difference before approval in at least 16, and none of the 20 becomes "Agreed" without the owner's yes.
- **SC-007**: In a test that changes every kind of text named in FR-018, inside and outside the app, 100% of the changes get a state, and none can be approved before it is agreed.
- **SC-008**: In 20 edits that only correct typing mistakes, the owner is asked about no more than 2.
- **SC-009**: In 9 of 10 edits of one line, the agent's first message is shown within 20 seconds, and the owner reaches an agreed wording in 5 answers or fewer.

## Assumptions

- "Owner" means the person who uses the app at that moment. Each person runs it on their own computer, in a web browser. The first build works for one person, but it saves names, conversations and open points in shared files from the start, so that feature 002 can follow directly.
- Projects use Spec Kit's standard folders and templates, version 1.5.1 or later.
- Editing and approving on a phone is out of scope here. The owner can read the text on a phone in GitHub. A phone version comes later.
- Real-time editing by several people, and other code hosts than GitHub are out of scope.
- The owner's coding agent does the deeper check of meaning and holds the conversations. The app's own wording rules work without it, but approval waits until every edit is agreed.
- A matching read-back lowers the risk of a misunderstanding. It does not prove that the agent will build it right, so tests are still needed.
- The conversation about edits follows the method of pstack's `/reframe` skill (MIT license, Lauren Tan) and credits it. The full form, with 8 to 12 words and other fields, belongs to feature 003.
- The existing Spec Kit Plus extensions keep working. The deep interview and this feature write answers in the same place.
- **Dependency**: a GitHub repository that the owner can write to.
- The text in GitHub is the approved truth.
- Team inboxes belong to feature 002, rough ideas to 003, access for agents through MCP to 004, long lists to 005 and Jira to 006.
