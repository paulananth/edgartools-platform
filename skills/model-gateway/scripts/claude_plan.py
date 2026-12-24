"""Answers one chat request with the signed-in `claude` command, so a call draws from the operator's own Claude plan.

The command holds its own sign-in: this file reads, stores and passes on no token. It runs with no tool, no project
file and none of the caller's settings. A tool the request offers is a shape of the reply: the model names the call,
the caller runs it.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

TIMEOUT_S = 120  # as long as AutoOntology waits for a model; a longer call would spend the plan on an answer nobody reads
KEPT = ("HOME", "USER", "LOGNAME", "PATH", "TMPDIR", "LANG")  # nothing else reaches the command: no key, no other sign-in
USED_UP = re.compile(r"usage limit|rate limit|hit your .{0,20}limit|\b429\b", re.IGNORECASE)


class Refused(Exception):
    """The command gave no answer. `status` is 429 where the plan's limit is reached. The message holds no reply text."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def text_of(content) -> str:
    if isinstance(content, list):
        return "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
    return content or ""


def transcript(messages: list[dict]) -> str:
    """Every message but the system's, in order. One question alone is sent as it is."""
    said = [message for message in messages if message["role"] != "system"]
    if len(said) == 1 and said[0]["role"] == "user":
        return text_of(said[0]["content"])
    lines = []
    for message in said:
        if message["role"] == "tool":
            lines.append(f"[result of call {message.get('tool_call_id', '')}]\n{text_of(message['content'])}")
            continue
        if text_of(message.get("content")):
            lines.append(f"[{message['role']}]\n{text_of(message['content'])}")
        for call in message.get("tool_calls") or []:
            function = call["function"]
            lines.append(f"[assistant called {function['name']}, call {call.get('id', '')}]\n{function['arguments']}")
    return "\n\n".join(lines) + "\n\nReply with the assistant's next turn."


def reply_shape(tools: list[dict], required: bool) -> dict:
    """The reply when tools are offered: text, and the calls asked for. A schema's `$defs` move to the root, where its
    `$ref`s point."""
    definitions: dict = {}
    calls = []
    for tool in tools:
        function = tool["function"]
        parameters = dict(function.get("parameters") or {"type": "object", "properties": {}})
        definitions |= parameters.pop("$defs", {})
        calls.append({"type": "object", "properties": {"name": {"const": function["name"]}, "arguments": parameters},
                      "required": ["name", "arguments"], "additionalProperties": False})
    listed = {"type": "array", "items": {"anyOf": calls}} | ({"minItems": 1} if required else {})
    shape = {"type": "object", "properties": {"content": {"type": "string"}, "tool_calls": listed},
             "required": ["content", "tool_calls"], "additionalProperties": False}
    return shape | ({"$defs": definitions} if definitions else {})


def ask(model: str, messages: list[dict], tools: list[dict] | None = None, tool_choice=None,
        response_format: dict | None = None, effort: str | None = None, asked_at: float | None = None) -> dict:
    """`asked_at` (`time.monotonic`) is when the request arrived: its wait to run counts against `TIMEOUT_S`."""
    left = TIMEOUT_S if asked_at is None else TIMEOUT_S - (time.monotonic() - asked_at)
    if left <= 0:
        raise Refused(408, "waited too long to run; nothing was asked")
    system = [text_of(message["content"]) for message in messages if message["role"] == "system"]
    schema = None
    if tools:
        # one tool alone is how a caller asks for a structured answer, so it must be called
        required = len(tools) == 1 or tool_choice not in (None, "auto", "none")
        schema = reply_shape(tools, required)
        system.append("You may call these tools by listing each call in tool_calls. You cannot run them: the caller does, "
                      "and sends you the result.\n" + json.dumps([tool["function"] for tool in tools]))
    elif response_format and response_format.get("type") == "json_schema":
        schema = response_format["json_schema"]["schema"]
    with tempfile.TemporaryDirectory() as folder:
        prompt = Path(folder) / "system.txt"
        prompt.write_text("\n\n".join(system) or "You answer one request from a program.")
        command = ["claude", "-p", "--model", model, "--safe-mode",
                   # no settings file: one can name a key or an address, which would take the call off the plan
                   "--setting-sources", "", "--tools", "", "--strict-mcp-config",
                   "--no-session-persistence", "--system-prompt-file", str(prompt), "--output-format", "json"]
        command += ["--json-schema", json.dumps(schema)] if schema else []
        command += ["--effort", effort] if effort else []
        try:
            done = subprocess.run(command, input=transcript(messages), capture_output=True, text=True, cwd=folder,
                                  env={name: os.environ[name] for name in KEPT if name in os.environ}, timeout=left)
        except subprocess.TimeoutExpired:
            raise Refused(408, f"no answer in {TIMEOUT_S} seconds") from None
    return read_reply(done.stdout, done.returncode, tools, schema)


def read_reply(output: str, returncode: int, tools: list[dict] | None, schema: dict | None) -> dict:
    try:
        reply = json.loads(output)
    except ValueError:
        reply = None
    if not isinstance(reply, dict) or returncode or reply.get("is_error"):
        said = str(reply.get("result", "")) if isinstance(reply, dict) else output
        if USED_UP.search(said):
            raise Refused(429, "the Claude plan's usage limit is reached")
        kind = reply.get("subtype") if isinstance(reply, dict) else "no JSON"  # the command's own fixed word, never its text
        raise Refused(500, f"claude gave no answer (exit {returncode}, {kind})")
    usage = reply.get("usage") or {}
    answer = {"content": reply.get("result") or "", "tool_calls": [],
              "tokens_in": sum(usage.get(part) or 0 for part in
                               ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
              "tokens_out": usage.get("output_tokens") or 0}
    if not schema:
        return answer
    shaped = reply.get("structured_output")
    if shaped is None:
        raise Refused(500, "claude answered without the shape asked for")
    if not tools:
        return answer | {"content": json.dumps(shaped)}
    calls = [{"id": "call_" + uuid.uuid4().hex, "type": "function",
              "function": {"name": call["name"], "arguments": json.dumps(call["arguments"])}} for call in shaped["tool_calls"]]
    return answer | {"content": shaped["content"] or None, "tool_calls": calls}
