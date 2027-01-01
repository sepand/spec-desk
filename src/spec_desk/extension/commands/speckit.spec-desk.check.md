---
description: "Ask Spec Desk whether this step may start"
---

# Is this step approved?

Find out which step of Spec Kit called you: `plan`, `tasks` or `implement`. Then run this command in the root of
the project, with that step in the place of STEP:

```text
spec-desk check --before STEP
```

- When it prints **OK**, go on with the step.
- When it prints **STOP**, or when the command fails or is not found, **end here**. Do not start the step and do
  not write any file for it. Tell the owner what the command printed. Only a person can approve, on the page of
  Spec Desk. Wait for the owner.

Never approve anything yourself, never edit `approvals.md`, and never work around this check.
