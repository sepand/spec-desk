# Install and connect

Tested by machine on Windows Server and Ubuntu with Python 3.12. See [coverage.md](coverage.md) for what that covers.

## What you need

| Program | Why | Check |
|---|---|---|
| [Python](https://www.python.org/downloads/) 3.12 or later | Runs the app | `python --version` |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Installs it | `uv --version` |
| [Git](https://git-scm.com/downloads), signed in to GitHub | Shares the work with your team | `git fetch` works without a question |
| [Claude Code](https://code.claude.com/docs), signed in | Talks with you about each change | `claude -p "Say hello"` answers |
| [GitHub CLI](https://cli.github.com), if you like | Tells the app who else can write to the repository | `gh auth status` |

## Install

In PowerShell on Windows, or a terminal on macOS and Linux:

```powershell
uv tool install git+https://github.com/sepand/spec-desk
spec-desk --version
```

If Windows does not find `spec-desk`, run `uv tool update-shell` and open a new PowerShell window.

| You want to | Run |
|---|---|
| Try a branch that is not merged yet | `uv tool install git+https://github.com/sepand/spec-desk@build-spec-desk` |
| Get a newer version | `uv tool upgrade spec-desk` |
| Remove it | `uv tool uninstall spec-desk`. Your projects stay as they are |

## Try it with made-up data

```powershell
spec-desk demo
```

It makes a small world in a temporary folder: a parking app, a garden app and the teammates Alex, Priya and Omar. You
are Alex. It also prints a link for Priya, so you can see both sides in two windows. Jira and the agent are stand-ins.

## Use it in your own project

```powershell
cd C:\work\my-project
spec-desk
```

Your browser opens. The folder has to be a Git repository that uses Spec Kit, with documents in `specs/`. Add more
projects on the page under **Team**.

## Connect Claude Code and Spec Kit

Run this once in the project, then commit what it added:

```powershell
spec-desk connect
```

| It adds | So that |
|---|---|
| An entry in `.mcp.json` | Claude Code can read the specs and suggest changes. It asks you once if it may |
| A small Spec Kit extension | `/speckit-plan`, `/speckit-tasks` and `/speckit-implement` stop when the document before is not approved |

## Connect Jira

1. Open **Jira** on the page.
2. Enter the address of your site, such as `https://your-team.atlassian.net`, and the email of your account.
3. Make an API token at `id.atlassian.com`, under **Security**, and paste it.

The token goes into the key store of your computer, on Windows the Credential Manager. Each person uses their own.

## Your team

There is nothing to set up. Everybody who can push to the repository installs the app and opens the same project. The
first start makes one extra branch on GitHub, called `spec-desk`. Leave it alone, and don't merge it: it carries open
points and conversations. The specs themselves reach `main` with your own commits and pull requests.

If your repository only accepts some branch names, allow `spec-desk`.

## Settings

| Setting | What it does |
|---|---|
| `--port 7790` | Use another port than 7788. If 7788 is taken, the app tries the next ten |
| `--no-browser` | Only print the link |
| `--agent none` | Work without an agent. Edits are saved, and conversations wait |
| `SPEC_DESK_CLAUDE` | The full path of `claude`, if the app does not find it |
| `SPEC_DESK_HOME` | Another folder for private ideas and the log |

## When something does not work

| You see | Do this |
|---|---|
| "This start link was used already" | Run `spec-desk` again. Each link works once |
| "Claude Code was not found" | Run `claude` once in a terminal to install and sign in, then press **Try again** |
| "Saved here, shared later" | There is no connection to GitHub. Go on working. It is shared when the connection is back |
| "Sharing is paused" | You switched to a branch with other specs. Open **Team** and choose **Go on with this branch**, or switch back |
| "You can only read" | Your GitHub account can't push to this repository. Ask a teammate |
| A teammate is missing under **Team** | They appear after they opened the project once |
