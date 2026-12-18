"""The limits a load follows are set and read where `LOAD_LIMITS` names them: a file needs no AWS login."""

import json

import load_limits

STEPS = [{"name": "big", "source": "s", "target": "t", "workers": 2}]


def no_aws():
    raise AssertionError("a limits file must not reach for an AWS client")


def run(args, monkeypatch, file):
    monkeypatch.setenv("LOAD_LIMITS", str(file))
    monkeypatch.setattr(load_limits, "jobs", lambda: STEPS)
    monkeypatch.setattr(load_limits, "rules", lambda: (8, {"big": 2}))
    return load_limits.main(args, client=no_aws)


def test_a_workers_count_is_set_in_a_file_and_read_back(monkeypatch, tmp_path, capsys):
    file = tmp_path / "logs" / "limits.json"
    assert run(["set", "--step", "big=8"], monkeypatch, file) == 0
    assert json.loads(file.read_text()) == {"steps": {"big": 8}}
    assert run(["show"], monkeypatch, file) == 0
    assert '"big": 8' in capsys.readouterr().out


def test_lowering_a_count_in_a_file_still_needs_a_reason(monkeypatch, tmp_path, capsys):
    file = tmp_path / "limits.json"
    file.write_text(json.dumps({"steps": {"big": 8}}))
    assert run(["set", "--step", "big=4"], monkeypatch, file) == 1
    assert "needs --reason" in capsys.readouterr().err
    assert run(["set", "--step", "big=4", "--reason", "memory"], monkeypatch, file) == 0
    assert json.loads(file.read_text())["steps"] == {"big": 4}


def test_the_limits_are_read_from_the_parameter_when_no_file_is_named(monkeypatch):
    monkeypatch.delenv("LOAD_LIMITS", raising=False)
    assert load_limits.where() == f"ssm:{load_limits.PARAMETER}"
