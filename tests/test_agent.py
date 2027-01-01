"""The coding agent runs without tools, in an empty folder, and only answers in the shape that was asked for."""

import json
import os
import stat
import sys
import time

import pytest

from spec_desk.agent import AgentUnavailable, ClaudeCode, NoAgent, agent_from
from spec_desk.prompts import KINDS

KIND = "check"


def stand_in(folder, answer, code=0, wait=0):
    """A program that is called like Claude Code. It writes down how it was called and gives a recorded answer."""
    folder.mkdir(exist_ok=True)
    script = folder / "stand_in.py"
    script.write_text(
        "import json, os, sys, time\n"
        f"json.dump({{'arguments': sys.argv[1:], 'input': sys.stdin.buffer.read().decode('utf-8'), 'files': os.listdir('.')}}, open({str(folder / 'seen.json')!r}, 'w'))\n"
        f"time.sleep({wait})\nsys.stdout.buffer.write({answer!r}.encode('utf-8'))\nsys.exit({code})\n", encoding="utf-8")
    if os.name == "nt":
        command = folder / "claude.cmd"
        command.write_text(f'@"{sys.executable}" "{script}" %*\n', encoding="utf-8")
    else:
        command = folder / "claude"
        command.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
        command.chmod(command.stat().st_mode | stat.S_IXUSR)
    return str(command), folder / "seen.json"


def example(schema):
    if schema["type"] == "object":
        return {name: example(part) for name, part in schema["properties"].items()}
    return {"array": [], "string": schema.get("enum", ["ein Wört"])[0], "boolean": True, "integer": 1}[schema["type"]]


def result(**more):
    return json.dumps({"type": "result", "is_error": False, **more}, ensure_ascii=False)


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_every_kind_of_question_comes_back_in_its_shape(kind, tmp_path):
    answer = example(KINDS[kind][1])
    command, seen = stand_in(tmp_path / "bin", result(structured_output=answer))
    assert ClaudeCode(command).ask(kind, {"wording": "Grüße & 100% \"sure\""}) == answer
    call = json.loads(seen.read_text("utf-8"))
    assert call["files"] == []  # an empty folder, so no settings of a project are loaded
    assert json.loads(call["arguments"][call["arguments"].index("--json-schema") + 1]) == KINDS[kind][1]
    assert call["arguments"][call["arguments"].index("--tools") + 1] == ""
    assert "--strict-mcp-config" in call["arguments"]
    assert "Grüße & 100%" in call["input"]  # a person's words travel as input, never as an argument
    assert not any("Grüße" in argument for argument in call["arguments"])


@pytest.mark.parametrize("output, words", [
    ("", "no output"),
    ("not json", "not json"),
    (json.dumps({"type": "result", "is_error": True, "result": "Please sign in"}), "Please sign in"),
    (result(), "without the part"),
    (result(structured_output={"surprise": 1}), "left out"),
])
def test_an_answer_that_cannot_be_used_becomes_a_sentence(output, words, tmp_path):
    command, _ = stand_in(tmp_path / "bin", output, code=0 if output.startswith("{") else 1)
    with pytest.raises(AgentUnavailable, match=words):
        ClaudeCode(command).ask(KIND, {})


def test_a_slow_or_missing_agent_does_not_hold_the_person_up(tmp_path):
    with pytest.raises(AgentUnavailable, match="not found"):
        ClaudeCode(str(tmp_path / "nowhere")).ask(KIND, {})
    command, _ = stand_in(tmp_path / "bin", "{}", wait=6)
    started = time.monotonic()
    with pytest.raises(AgentUnavailable, match="in time"):
        ClaudeCode(command, timeout=1).ask(KIND, {})
    assert time.monotonic() - started < 15


def test_which_agent_is_used():
    assert isinstance(agent_from("claude"), ClaudeCode) and isinstance(agent_from("none"), NoAgent)
    assert "no AI" in agent_from("demo").name
