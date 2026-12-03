import json

import pytest

from tests.support import recorded


def test_a_different_answer_fails_and_a_missing_key_is_named(tmp_path, monkeypatch):
    monkeypatch.delenv(recorded.RECORDING, raising=False)
    answers = tmp_path / "answers.json"
    answers.write_text(json.dumps({"kept": 1}))
    recorded.check(answers, "kept", 1)
    with pytest.raises(AssertionError):
        recorded.check(answers, "kept", 2)
    with pytest.raises(AssertionError, match="absent"):
        recorded.check(answers, "absent", 1)


def test_recording_rewrites_only_the_changed_answer_and_a_second_run_changes_nothing(tmp_path, monkeypatch, capsys):
    answers = tmp_path / "answers.json"
    answers.write_text(json.dumps({"a": 1, "b": 2}, indent=1, sort_keys=True) + "\n")
    monkeypatch.setenv(recorded.RECORDING, "1")
    recorded.check(answers, "a", 1)
    recorded.check(answers, "b", 3)
    assert capsys.readouterr().out == f"recorded {answers.name}: b\n"
    assert json.loads(answers.read_text()) == {"a": 1, "b": 3}
    before = answers.read_text()
    recorded.check(answers, "b", 3)
    assert capsys.readouterr().out == "" and answers.read_text() == before
