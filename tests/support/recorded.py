"""Recorded answers: a test compares its result with an answer file; `scripts/dev/record_answers.py` rewrites the answers that changed."""
import json
import os
from pathlib import Path

RECORDING = "RECORD_ANSWERS"


def check(path: Path, key: str, actual) -> None:
    """Assert the file holds `actual` under `key`. While recording, store it instead and print the key when it changed."""
    held = json.loads(path.read_text()) if path.exists() else {}
    actual = json.loads(json.dumps(actual))
    if os.environ.get(RECORDING) == "1":
        if held.get(key) != actual:
            ordered = list(held) == sorted(held)
            held[key] = actual
            path.write_text(json.dumps(held, indent=1, sort_keys=ordered) + "\n")
            print(f"recorded {path.name}: {key}")
        return
    assert key in held, key
    assert actual == held[key]
