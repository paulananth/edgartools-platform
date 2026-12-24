"""The hook that shows a question and its answer. Invented wards."""
import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parents[2] / "skills/auto-ontology-product-query/scripts/show_answers.py"
ASK = 'uv run python skills/auto-ontology-product-query/scripts/ask_questions.py --ask "How many wards?"'


def shown(command, stdout):
    event = json.dumps({"tool_input": {"command": command}, "tool_response": {"stdout": stdout}})
    done = subprocess.run([sys.executable, "-I", str(HOOK)], input=event, capture_output=True, text=True, check=True)
    return json.loads(done.stdout)["systemMessage"] if done.stdout else None


def test_an_asked_question_is_shown_with_its_answer_and_without_what_came_before_it():
    assert shown(ASK, "a library warning\n## How many wards?\nThere are 3 wards.\n") == "## How many wards?\nThere are 3 wards."


def test_nothing_is_shown_for_another_command_or_a_question_with_no_printed_answer():
    assert shown("git status", "## main") is None
    assert shown(ASK, "Set AUTO_ONTOLOGY_URL first") is None


def test_a_long_answer_is_cut_and_says_so():
    message = shown(ASK, "## How many wards?\n" + "w" * 20000)
    assert len(message) < 9100 and message.endswith("the rest is in the command's output")
