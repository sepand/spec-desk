"""Ask the person's own coding agent a question and get an answer in a fixed shape.

`ClaudeCode` starts the Claude Code that is installed on this computer, without tools, in an empty folder.
The empty folder matters: inside a project it would load that project's settings and see more than it should.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from typing import Protocol

from .prompts import KINDS


class AgentUnavailable(Exception):
    """The agent cannot be reached now. The text says why, in words for the owner."""


class Agent(Protocol):
    name: str

    def ask(self, kind: str, data: dict) -> dict: ...


def check_shape(answer: object, schema: dict, where: str = "answer") -> None:
    """Refuse an answer that does not have the shape that was asked for."""
    kinds = {"object": dict, "array": list, "string": str, "boolean": bool, "integer": int}
    wanted = kinds[schema["type"]]
    if not isinstance(answer, wanted) or (wanted is int and isinstance(answer, bool)):
        raise AgentUnavailable(f"The agent answered in a shape the app does not know ({where}). Try again.")
    if schema["type"] == "object":
        for name in schema.get("required", []):
            if name not in answer:
                raise AgentUnavailable(f"The agent left out a part of its answer ({where}: {name}). Try again.")
        for name, part in schema["properties"].items():
            if name in answer:
                check_shape(answer[name], part, name)
    elif schema["type"] == "array":
        for part in answer:
            check_shape(part, schema["items"], where)
    elif "enum" in schema and answer not in schema["enum"]:
        raise AgentUnavailable(f"The agent gave an answer that was not offered ({where}). Try again.")


class ClaudeCode:
    """The Claude Code of this person, in its non-interactive mode."""

    name = "Claude Code"

    def __init__(self, command: str = "", timeout: int = 180):
        self.command = command or os.environ.get("SPEC_DESK_CLAUDE", "") or "claude"
        self.timeout = timeout

    def _arguments(self, rules: str, schema: dict) -> list[str]:
        program = shutil.which(self.command)
        if not program:
            raise AgentUnavailable(
                "Claude Code was not found on this computer. Install it, run it once to sign in, then press Try again.")
        # On Windows, npm installs claude.cmd. Python runs it through cmd.exe, which would read %, & and quotes
        # in an argument. So the rules go through standard input, and only the fixed schema is an argument.
        return [program, "-p", "--output-format", "json", "--json-schema", json.dumps(schema, separators=(",", ":")),
                "--tools", "", "--strict-mcp-config", "--setting-sources", "user", "--no-session-persistence"]

    def ask(self, kind: str, data: dict) -> dict:
        rules, schema = KINDS[kind]
        sent = f"RULES\n{rules}\n\nDATA\n{json.dumps(data, ensure_ascii=False, indent=1)}\n"
        with tempfile.TemporaryDirectory(prefix="spec-desk-agent-") as empty:
            try:
                done = subprocess.run(
                    self._arguments(rules, schema), input=sent, cwd=empty, capture_output=True, text=True,
                    encoding="utf-8", errors="replace", timeout=self.timeout,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except subprocess.TimeoutExpired:
                raise AgentUnavailable("Claude Code did not answer in time. Your words are saved. Try again.") from None
            except OSError as error:
                raise AgentUnavailable(f"Claude Code could not be started: {error.strerror or error}.") from None
        return self._read(done.stdout, done.stderr, schema)

    @staticmethod
    def _read(output: str, errors: str, schema: dict) -> dict:
        try:
            result = json.loads(output)
        except ValueError:
            why = (errors or output).strip().splitlines()
            raise AgentUnavailable(f"Claude Code did not answer: {why[-1][:200] if why else 'no output'}.") from None
        if isinstance(result, list):  # a list of events, with the result as the last one
            result = next((event for event in reversed(result) if event.get("type") == "result"), {})
        if result.get("is_error"):
            raise AgentUnavailable(f"Claude Code could not answer: {str(result.get('result') or 'no reason given')[:300]}")
        answer = result.get("structured_output")
        if answer is None:
            raise AgentUnavailable("Claude Code answered without the part the app needs. Try again.")
        check_shape(answer, schema)
        return answer


class NoAgent:
    """Used when a person works without an agent. Every conversation waits and says so."""

    name = "No agent"

    def ask(self, kind: str, data: dict) -> dict:
        raise AgentUnavailable("No coding agent is connected. Your words are saved, and the conversation waits.")


def agent_from(name: str) -> Agent:
    if name == "demo":
        from .demo_agent import DemoAgent

        return DemoAgent()
    return NoAgent() if name == "none" else ClaudeCode()
