"""The hook that shows a question and its answer. Invented wards."""
import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parents[2] / "skills/auto-ontology-product-query/scripts/show_answers.py"
ASK = 'uv run python skills/auto-ontology-product-query/scripts/ask_questions.py --ask "How many wards?"'


def run(event):
    done = subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(event), capture_output=True, text=True,
                          check=True)
    return json.loads(done.stdout)["systemMessage"] if done.stdout else None


def shown(command, stdout):
    return run({"tool_input": {"command": command}, "tool_response": {"stdout": stdout}})


def block(question, said):
    return f"## {question}\n{said}\n[end of answer]\n"


def test_only_the_answer_blocks_are_shown_never_what_else_the_command_printed():
    printed = "a warning\n" + block("How many wards?", "There are 3 wards.") + "OTHER_OUTPUT=1\n"
    assert shown(ASK + " ; env", printed) == "## How many wards?\nThere are 3 wards."


def test_a_question_with_no_answer_is_shown_though_its_command_failed():
    event = {"tool_input": {"command": ASK}, "error": "Exit code 1\n" + block("How many wards?", "Not answered")}
    assert run(event) == "## How many wards?\nNot answered"


def test_nothing_is_shown_for_another_command_or_a_run_with_no_answer_block():
    assert shown("git status", block("How many wards?", "3")) is None
    assert shown(ASK, "## main\nSet AUTO_ONTOLOGY_URL first") is None


def test_a_long_answer_is_cut_and_says_so():
    message = shown(ASK, block("How many wards?", "w" * 20000))
    assert len(message) < 9100 and message.endswith("the rest is in the command's output")


def test_what_the_ask_script_prints_is_what_the_hook_shows_with_the_question_masked(capsys, monkeypatch):
    sys.path.insert(0, str(HOOK.parent))
    import ask_questions

    monkeypatch.setattr(ask_questions, "asked_of", lambda site, question: None)
    args = type("Args", (), {"ask": ["Who holds ZZZ00ZZ02?"], "at_once": 1})()
    ask_questions.answers(None, ValueError, args)
    message = shown(ASK, capsys.readouterr().out)
    assert message.startswith("## Who holds ") and "ZZZ00ZZ02" not in message
