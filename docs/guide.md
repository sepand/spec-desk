# How to use Spec Desk

Every picture shows the real app with the made-up data of `spec-desk demo`.

## The short version

| When | Open | What happens |
|---|---|---|
| You start your day | **Inbox** | Everything that waits on you, from all projects |
| You have a thought | **New idea** | You talk until it is clear, then it becomes a requirement |
| You have a long list | **Long list** | Each line gets a place, repeats and conflicts show up |
| You have requirements | **Features** | They become features in an order, and one becomes a spec |
| You read a spec | **Read and edit** | Unclear words are marked, and a change is a conversation |
| Something is unclear | **Questions** | One question at a time, with answers to pick |
| You are done | **Approve** | One click asks the team, one click says yes |
| Jira has to know | **Jira** | You see each change before it is written |

## Your inbox

![The inbox with four entries](media/inbox.png)

Nobody sends you these. The app looks at all your projects and finds what waits on you:

| Entry | Who gets it |
|---|---|
| Unclear words, or a change that is not agreed | The person who wrote the line |
| Two versions of one line, a suggestion of an agent, a Jira difference | The person who started the feature |
| A request for approval | Everybody except the person who asked |
| A question from a teammate | The person who was asked |

What keeps somebody else waiting comes first.

## Read and change a document

![A spec with marked words](media/read.png)

- A marked word can be built in two ways. Press **Settle it** to answer.
- Press **Change** to write a line in any words. An empty text deletes the line.
- After **I have read it**, the page marks only what changed since then.

When you save, the agent does not ask first. It says what it would build now, gives one example with names and numbers,
and says what is different from before. Then it asks at most one question at a time, and at most five.

![A conversation about one line](media/conversation.png)

When the words are right, press **I agree to these exact words**. A new session, which has not seen the conversation,
reads only these words. The line is agreed when it would build the same.

![The read-back](media/read-back.png)

| Also there | For |
|---|---|
| **I want to keep my words** | You give an example, and it stays with the line |
| **Ask a teammate** | The line waits until they answer |
| **I read this differently** | You did not write the line, but you understand something else |
| **Undo the last change** | The earlier words and the earlier agreement come back |

## Questions

![One question with answers](media/questions.png)

You see two things that somebody could build, and the exact change before you save. "Not sure yet" uses the suggested
answer and writes it under Assumptions. Answers go into the spec under Clarifications, where Spec Kit puts them too.

## Two versions of one line

![Two versions of a line](media/clash.png)

When two people change different lines, the app joins them. When they change the same line, the last agreed words stay,
and the person who started the feature chooses.

## Approve

![A request for approval](media/approve.png)

1. Settle what is **In the way**.
2. Press **Ask for approval**. Everybody else gets it in the inbox.
3. One of them reads what changed and presses **Approve these exact words**.

The approval belongs to these exact words. When one of them changes, it stops counting. Ticking a task changes nothing.
The order is spec, plan, tasks.

## From an idea to requirements

![A rough idea as points](media/idea.png)

Write or dictate anything. On Windows, press the Windows key and H to dictate. The agent splits it into points and says
what it understood, guessed or did not understand. Only points that you confirm become requirements. Until you add
them, only you can see the idea.

**Find better words** looks for the names that experts use for what you describe. Each one comes with a source. Only
general terms leave your computer for that, never your text.

## Long lists

![A list with a repeat and a conflict](media/list.png)

Paste up to 500 lines, or open a text, Markdown or CSV file. Every line is saved as it is. At the top you see that every
line is in exactly one place. Bring in the same list again later, and only what is new or changed shows up.

## Features

![Requirements and features](media/features.png)

- For a new project, write one page about it first. The agent reads it back to you.
- **Compare all with the code** says for each requirement: new, already there, changes something, conflicts, or can't
  tell. It always names the file and the line.
- Move, join, split, rename and reorder as you like. The page says when a feature comes before one that it needs.
- **Start** makes a draft spec for one feature. The others stay short.

## Jira

![What would be written to Jira](media/jira.png)

One feature is an epic, and each user story is a story below it. Only approved words go there, and only after you saw
each change. If somebody edits that text in Jira, you see three texts: last agreed, Jira now, spec now. You choose.

To start from Jira, enter a key such as `PARK-12`. To bring in many, use a Jira search under **Long list**.

## Agents

After `spec-desk connect`, Claude Code can use these in your project:

```text
Is the spec of 001-visitor-passes approved?
Read FR-006 in Spec Desk and suggest a clearer wording.
Report in Spec Desk which words in the spec you can't build from.
```

A suggestion waits under **Agents** until a person takes it. An agent has no way to approve.
