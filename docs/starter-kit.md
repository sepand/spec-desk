# The starter kit

The kit this project started from, on December 24, 2026. The app exists now, so this page is only the record. To use
the app, read the [README](../README.md). To add a feature, go to "Build a feature" below.

This is the starter kit for building Spec Desk with GitHub Spec Kit and your Spec Kit Plus extensions. The
specs and the rules are written. You start at the plan, so skip `/speckit-constitution` and
`/speckit-specify`.

## What is in the kit

| File | What it is for | Who reads it |
|---|---|---|
| `specs/001` to `006`, each with `spec.md` | What to build, one feature for each phase | Every Spec Kit command |
| `.specify/memory/constitution.md` | The rules that every plan and task is checked against | `/speckit-plan`, `/speckit-analyze`, the deep review |
| `CLAUDE.md` | Where things are, and what is easy to get wrong here | Claude Code, in every session |
| `GLOSSARY.md` | What each word means in this project | The deep interview, and you |
| `docs/adr/` | Seven decisions that are hard to undo, with the reason | The deep interview and design options |
| `docs/plan-input.md` | Technical starting point for the plans | You pass it to `/speckit-plan` |
| `docs/mockup.html` | How the screens look and work. Open it in a browser | The plan and the page work |
| `product/brief.md`, `product/features.md` | Who it is for, and the build order | You, and the start of each feature |
| `.specify/feature.json` | Says which feature is being worked on. It starts at 001 | Spec Kit's scripts |
| `pyproject.toml`, `tests/`, `src/` | An empty project with one passing test, so that the test-first setup has something to run | `/speckit-tdd-setup` |

## Set up, once

You need Python 3.12 or later, uv, Git, PowerShell 7 or later and Claude Code. Run these in PowerShell:

```powershell
uv tool install specify-cli
specify init spec-desk --integration claude
git clone https://github.com/sepand/spec-kit-plus.git
python spec-kit-plus/install.py spec-desk
```

Then copy everything in this kit into the `spec-desk` folder, **after** the commands above. Say yes when it
asks to replace `constitution.md`: the one there is still an empty template. Copy the hidden `.specify` folder
too. Then:

```powershell
cd spec-desk
uv run pytest
git init
git add .
git commit -m "Add the specs, the rules and the starting point"
```

The test must pass before you go on. Then open Claude Code in the folder and run:

```text
/speckit-tdd-setup
/speckit-plus-quality-bar-setup
```

If the first one offers to add a testing rule to the constitution, say no. Principle VI already has it.

## Build a feature

Do this for 001 first, and then for each feature in the order of `product/features.md`.

1. **Make a branch:** `git switch -c 001-review-and-approve`
2. **Read the spec and approve it.** Change what you don't agree with. Then tell Claude Code "I approve this
   spec". The constitution asks for that before the plan, before the tasks and before the code.
3. **Optional:** `/speckit-plus-deep-interview-run` asks about anything that is still assumed.
4. **Plan.** Run `/speckit-plan` with this text:

   ```text
   Use docs/plan-input.md as the technical input: "For every feature" and the part for this feature. Follow
   docs/adr/. Use docs/mockup.html for the screens, and the constitution where they differ. Settle each point
   under "Decide in the plan" in research.md.
   ```

5. **Optional, and worth it for 001 and 002:** `/speckit-plus-design-options-run` compares two designs.
6. **Tasks:** `/speckit-tasks`, then `/speckit-tdd-plan`, then `/speckit-analyze`. Fix what it finds.
7. **Build:** `/speckit-implement`. Tests come first, and the quality bar runs by itself.
8. **Check:** `/speckit-converge`. When nothing is left, the deep review starts.
9. **Merge.** You or a teammate merges the pull request. The agent never does.

## Go to the next feature

Point Spec Kit at the next folder, and make its branch:

```powershell
'{"feature_directory":"specs/002-small-team"}' | Set-Content .specify/feature.json
git switch -c 002-small-team
```

Spec Kit keeps this file out of Git on purpose, so each person sets it on their own computer.

## Good to know

- Feature 001 is the biggest one. After stories 1 to 3 you can already read, clarify and approve. Story 4 is
  the conversation about each edit.
- Once 001 works, use Spec Desk to read and approve the specs of the features after it.
- Guesses that nobody has confirmed are listed under Assumptions in each spec.
