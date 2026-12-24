#!/usr/bin/env python3
"""A PostToolUse hook: after a question is asked with `ask_questions.py --ask`, show the person the question and
AutoOntology's answer, as that script printed them (it masks what users may not see). Says nothing otherwise."""
import json
import re
import sys

LIMIT = 9000  # a longer message is cut, and says so


def message(event):
    """What to show for one tool call, or None."""
    command = (event.get("tool_input") or {}).get("command") or ""
    if not re.search(r"ask_questions\.py\b.*--ask\b", command, re.DOTALL):
        return None
    response = event.get("tool_response") or {}
    printed = response.get("stdout", "") if isinstance(response, dict) else str(response)
    start = printed.find("## ")
    if start < 0:
        return None
    said = printed[start:].strip()
    return said if len(said) <= LIMIT else said[:LIMIT] + "\n… cut; the rest is in the command's output"


if __name__ == "__main__":
    try:
        found = message(json.load(sys.stdin))
    except (ValueError, AttributeError):  # not an event this hook reads: never block the tool
        found = None
    if found:
        print(json.dumps({"systemMessage": found}))
