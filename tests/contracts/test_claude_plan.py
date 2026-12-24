"""AutoOntology's chat requests answered by a signed-in `claude` command: what it is asked, and what comes back."""
import importlib.util
import json
import os
import stat
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "skills/model-gateway/scripts"
spec = importlib.util.spec_from_file_location("claude_plan", SCRIPTS / "claude_plan.py")
plan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plan)

COUNT = {"type": "function", "function": {"name": "run_query", "description": "Run one query.", "parameters": {
    "type": "object", "properties": {"sql": {"type": "string"}}, "required": ["sql"]}}}


@pytest.fixture
def claude(tmp_path, monkeypatch):
    """A stand-in `claude` that keeps what it was given and prints the reply a test sets."""
    seen, reply = tmp_path / "seen.json", tmp_path / "reply.json"
    program = tmp_path / "claude"
    program.write_text(f"""#!/usr/bin/env python3
import json, os, sys
argv = sys.argv[1:]
system = open(argv[argv.index("--system-prompt-file") + 1]).read()
json.dump({{"argv": argv, "system": system, "stdin": sys.stdin.read(), "env": sorted(os.environ)}}, open({str(seen)!r}, "w"))
print(open({str(reply)!r}).read())
""")
    program.chmod(program.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")

    def answering(**fields):
        reply.write_text(json.dumps({"type": "result", "subtype": "success", "is_error": False, **fields}))
        return lambda: json.loads(seen.read_text())
    return answering


def asked(argv, option):
    return argv[argv.index(option) + 1]


def test_a_plain_question_comes_back_as_text_with_its_token_counts(claude):
    seen = claude(result="Forty-two.", usage={"input_tokens": 3, "cache_creation_input_tokens": 10,
                                               "cache_read_input_tokens": 5, "output_tokens": 4})
    reply = plan.ask("claude-sonnet-5-6", [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Six by seven?"}])
    assert (reply["content"], reply["tool_calls"], reply["tokens_in"], reply["tokens_out"]) == ("Forty-two.", [], 18, 4)
    given = seen()
    assert (given["system"], given["stdin"]) == ("Be brief.", "Six by seven?")
    assert "Six by seven?" not in " ".join(given["argv"])  # a question can hold data, which a process list would show
    assert asked(given["argv"], "--model") == "claude-sonnet-5-6"
    assert asked(given["argv"], "--tools") == "" and "--safe-mode" in given["argv"]
    assert asked(given["argv"], "--setting-sources") == ""  # a settings file can name another key or address


def test_no_key_of_the_gateway_reaches_the_command_so_the_plan_sign_in_is_used(claude, monkeypatch):
    others = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "LITELLM_MASTER_KEY", "OPENAI_API_KEY")
    for name in others:
        monkeypatch.setenv(name, "set")
    seen = claude(result="ok")
    plan.ask("claude-sonnet-5-6", [{"role": "user", "content": "ok?"}])
    assert not set(others) & set(seen()["env"])


def test_a_structured_answer_is_the_schema_asked_for(claude):
    shape = {"type": "object", "properties": {"answer": {"type": "integer"}}, "required": ["answer"]}
    seen = claude(result="", structured_output={"answer": 42})
    reply = plan.ask("claude-sonnet-5-6", [{"role": "user", "content": "Six by seven?"}],
                     response_format={"type": "json_schema", "json_schema": {"name": "reply", "schema": shape}})
    assert json.loads(reply["content"]) == {"answer": 42}
    assert json.loads(asked(seen()["argv"], "--json-schema")) == shape


def test_a_tool_the_model_asks_for_comes_back_as_a_tool_call(claude):
    seen = claude(result="", structured_output={"content": "", "tool_calls": [{"name": "run_query", "arguments": {"sql": "SELECT 1"}}]})
    reply = plan.ask("claude-sonnet-5-6", [{"role": "user", "content": "Count."}], tools=[COUNT])
    [call] = reply["tool_calls"]
    assert (call["function"]["name"], json.loads(call["function"]["arguments"])) == ("run_query", {"sql": "SELECT 1"})
    assert call["id"] and reply["content"] is None
    given = seen()
    offered = json.loads(asked(given["argv"], "--json-schema"))["properties"]["tool_calls"]["items"]["anyOf"]
    assert [each["properties"]["name"]["const"] for each in offered] == ["run_query"]
    assert "Run one query." in given["system"]


def test_an_earlier_tool_call_and_its_result_are_told_to_the_model(claude):
    seen = claude(result="", structured_output={"content": "One.", "tool_calls": []})
    reply = plan.ask("claude-sonnet-5-6", [
        {"role": "user", "content": "Count."},
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": "call_1", "type": "function", "function": {"name": "run_query", "arguments": '{"sql": "SELECT 1"}'}}]},
        {"role": "tool", "tool_call_id": "call_1", "content": "[[1]]"}], tools=[COUNT])
    assert (reply["content"], reply["tool_calls"]) == ("One.", [])
    told = seen()["stdin"]
    assert told.index("SELECT 1") < told.index("[[1]]")


@pytest.mark.parametrize("said, status", [("You've hit your usage limit · resets 6pm", 429), ("Something broke", 500)])
def test_a_refusal_says_whether_the_plan_is_used_up(claude, said, status):
    claude(subtype="error_during_execution", is_error=True, result=said)
    with pytest.raises(plan.Refused) as refused:
        plan.ask("claude-sonnet-5-6", [{"role": "user", "content": "ok?"}])
    assert refused.value.status == status


def test_a_tool_offered_alone_must_be_called_and_keeps_its_definitions(claude):
    nested = {"type": "function", "function": {"name": "Reply", "parameters": {
        "type": "object", "properties": {"row": {"$ref": "#/$defs/Row"}}, "$defs": {"Row": {"type": "integer"}}}}}
    seen = claude(result="", structured_output={"content": "", "tool_calls": [{"name": "Reply", "arguments": {"row": 1}}]})
    plan.ask("claude-sonnet-5-6", [{"role": "user", "content": "One."}], tools=[nested])
    shape = json.loads(asked(seen()["argv"], "--json-schema"))
    assert shape["properties"]["tool_calls"]["minItems"] == 1
    assert shape["$defs"] == {"Row": {"type": "integer"}}


def test_one_tool_of_several_need_not_be_called(claude):
    other = {"type": "function", "function": {"name": "submit", "parameters": {"type": "object", "properties": {}}}}
    seen = claude(result="", structured_output={"content": "Done.", "tool_calls": []})
    plan.ask("claude-sonnet-5-6", [{"role": "user", "content": "Count."}], tools=[COUNT, other])
    assert "minItems" not in json.loads(asked(seen()["argv"], "--json-schema"))["properties"]["tool_calls"]


def test_a_request_that_waited_past_the_apps_patience_is_not_asked(claude):
    seen = claude(result="too late")
    with pytest.raises(plan.Refused) as refused:
        plan.ask("claude-sonnet-5-6", [{"role": "user", "content": "ok?"}], asked_at=time.monotonic() - 3600)
    assert refused.value.status == 408
    with pytest.raises(FileNotFoundError):  # the command never ran, so it kept nothing
        seen()
