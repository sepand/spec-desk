"""The command `spec-desk`. Nothing here approves, answers or agrees: that is only possible on the page."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__
from .git import GitError
from .project import Problem
from .store import Store


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="spec-desk", description="Read, clarify and approve Spec Kit documents. Without a command it opens the page in your browser.")
    parser.add_argument("--version", action="version", version=f"spec-desk {__version__}")
    commands = parser.add_subparsers(dest="command")

    opened = commands.add_parser("open", help="open the page (this also happens without a command)")
    for one in (parser, opened):
        one.add_argument("--project", type=Path, default=None, help="the folder of a project, by default the one you are in")
        one.add_argument("--port", type=int, default=7788, help="the port on this computer, by default 7788")
        one.add_argument("--no-browser", action="store_true", help="only print the link")
        one.add_argument("--agent", choices=["claude", "demo", "none"], default=os.environ.get("SPEC_DESK_AGENT", "claude"), help="who answers in conversations")

    demo = commands.add_parser("demo", help="try the app with a made-up team, a made-up project and a stand-in for Jira")
    demo.add_argument("--port", type=int, default=7788)
    demo.add_argument("--no-browser", action="store_true")
    demo.add_argument("--folder", type=Path, default=None, help="where to put the made-up project, by default a new temporary folder")

    agent = commands.add_parser("mcp", help="let a coding agent read and suggest, over standard input and output")
    agent.add_argument("--project", type=Path, default=None)

    check = commands.add_parser("check", help="say whether a step of Spec Kit may start, for a hook")
    check.add_argument("--before", choices=["plan", "tasks", "implement"], required=True)
    check.add_argument("--feature", default="", help="the feature, by default the one that Spec Kit works on")
    check.add_argument("--project", type=Path, default=None)

    connect = commands.add_parser("connect", help="add Spec Desk to Claude Code and Spec Kit in a project")
    connect.add_argument("--project", type=Path, default=None)

    chosen = parser.parse_args(arguments)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and chosen.command != "mcp":
            stream.reconfigure(encoding="utf-8", errors="replace")
    folder = getattr(chosen, "project", None) or Path.cwd()
    try:
        if chosen.command == "mcp":
            from .mcp_server import make_server

            make_server(folder).run()
            return 0
        if chosen.command == "check":
            return _check(folder, chosen.feature, chosen.before)
        if chosen.command == "connect":
            return _connect(folder)
        if chosen.command == "demo":
            from .demo import run_demo

            return run_demo(chosen.port, not chosen.no_browser, chosen.folder)
        from .server import run

        return run(folder, chosen.port, not chosen.no_browser, chosen.agent, explicit=getattr(chosen, "project", None) is not None)
    except (Problem, GitError) as error:
        print(f"Spec Desk: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 0


def active_feature(folder: Path) -> str:
    """The feature that Spec Kit works on now: from its variable, its own file or the name of the branch."""
    for name in ("SPECIFY_FEATURE_DIRECTORY", "SPECIFY_FEATURE"):
        if os.environ.get(name):
            return Path(os.environ[name]).name
    path = folder / ".specify" / "feature.json"
    try:
        return Path(json.loads(path.read_text("utf-8-sig"))["feature_directory"].replace("\\", "/")).name
    except (OSError, ValueError, KeyError, TypeError):
        from .git import Git

        return Git(folder).branch.split("/")[-1]


def _check(folder: Path, feature: str, step: str) -> int:
    from .mcp_server import Reader, gate

    reader = Reader(folder, Store())
    name = feature or active_feature(reader.project.folder)
    try:
        good, text = gate(reader, reader._feature(name), step)
    except Problem as error:
        good, text = False, f"STOP. Spec Desk cannot tell which feature this is. {error}"
    print(text)
    return 0 if good else 1


def _connect(folder: Path) -> int:
    """Add the MCP server to .mcp.json and the hooks to Spec Kit. Other entries stay as they are."""
    from .git import Git
    from .textfile import write_text

    top = Git(folder).ask("rev-parse", "--show-toplevel")
    if not top:
        raise Problem(f"{folder} is not a Git repository.")
    root = Path(top)
    path = root / ".mcp.json"
    try:
        settings = json.loads(path.read_text("utf-8-sig")) if path.exists() else {}
        servers = settings.setdefault("mcpServers", {})
    except (ValueError, AttributeError):
        raise Problem(f"{path} is not valid JSON, so nothing was changed. Repair it first.") from None
    servers["spec-desk"] = {"command": "spec-desk", "args": ["mcp"]}
    write_text(path, json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    print(f"Added Spec Desk to {path}. Claude Code asks once whether it may use it.")
    if not (root / ".specify").is_dir():
        print('This project has no Spec Kit yet. Run "specify init . --integration claude" first, then run this again for the hooks.')
        return 0
    extension = Path(__file__).parent / "extension"
    program = shutil.which("specify")
    shown = f'specify extension add --dev "{extension}"'
    if not program:
        print(f"Spec Kit's command was not found. When it is installed, run this in the project for the hooks:\n  {shown}")
        return 0
    done = subprocess.run([program, "extension", "add", "--dev", str(extension)], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        print(f"Spec Kit did not add the hooks. It said: {(done.stderr or done.stdout).strip()[:400]}\nYou can try it yourself:\n  {shown}")
        return 1
    print("Added the hooks to Spec Kit. An agent is now told to stop before plan, tasks and implement when something is not approved.")
    return 0
