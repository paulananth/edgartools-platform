#!/usr/bin/env python3
"""A hook on Bash, for a command that ran and one that failed: after a question is asked with `ask_questions.py --ask`,
show the person each question and answer. Only the blocks that script prints are shown (it masks what users may not
see), never other output of the same command. Says nothing otherwise."""
import json
import re
import sys

LIMIT = 9000  # a longer message is cut, and says so
ANSWER = re.compile(r"^## .*?(?=^\[end of answer\]$)", re.MULTILINE | re.DOTALL)  # ask_questions.END_OF_ANSWER closes it


def message(event):
    """What to show for one tool call, or None."""
    command = (event.get("tool_input") or {}).get("command") or ""
    if not re.search(r"ask_questions\.py\b.*--ask\b", str(command), re.DOTALL):
        return None
    response = event.get("tool_response")
    printed = response.get("stdout") if isinstance(response, dict) else event.get("error")  # a failed command has `error`
    said = "\n".join(block.strip() + "\n" for block in ANSWER.findall(str(printed or ""))).strip()
    if not said:
        return None
    return said if len(said) <= LIMIT else said[:LIMIT] + "\n… cut; the rest is in the command's output"


if __name__ == "__main__":
    try:
        found = message(json.load(sys.stdin))
    except (ValueError, AttributeError):  # not an event this hook reads: never block the tool
        found = None
    if found:
        print(json.dumps({"systemMessage": found}))
