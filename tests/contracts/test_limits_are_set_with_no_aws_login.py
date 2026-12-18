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


def test_with_no_file_named_the_limits_go_through_the_aws_parameter(monkeypatch):
    monkeypatch.delenv("LOAD_LIMITS", raising=False)
    monkeypatch.setattr(load_limits, "jobs", lambda: STEPS)
    monkeypatch.setattr(load_limits, "rules", lambda: (8, {"big": 2}))
    puts = []

    class Parameters:
        def get_parameter(self, Name):
            return {"Parameter": {"Value": "{}", "Version": 3}}

        def put_parameter(self, **given):
            puts.append(given)
            return {"Version": 4}

    assert load_limits.main(["set", "--step", "big=8"], client=lambda: Parameters()) == 0
    assert puts[0]["Name"] == load_limits.PARAMETER
    assert json.loads(puts[0]["Value"]) == {"steps": {"big": 8}}


def test_a_named_parameter_is_written_through_its_client_even_when_a_file_is_named(monkeypatch, tmp_path):
    monkeypatch.setenv("LOAD_LIMITS", str(tmp_path / "limits.json"))
    puts = []

    class Parameters:
        def put_parameter(self, **given):
            puts.append(given)
            return {"Version": 7}

    version = load_limits.store(lambda: Parameters(), {"steps": {"big": 8}}, "ssm:/the/limits")
    assert version == "7"
    assert puts[0]["Name"] == "/the/limits"
    assert not (tmp_path / "limits.json").exists()


def test_a_step_the_load_jobs_no_longer_name_is_ignored_and_said_not_a_refusal_of_every_limit(monkeypatch, tmp_path, capsys):
    file = tmp_path / "limits.json"
    file.write_text(json.dumps({"steps": {"big": 8, "gone": 16}, "store_workers": 16}))
    held = load_limits.parse(file.read_text(), STEPS)
    assert held["store_workers"] == 16 and held["steps"] == {"big": 8}
    assert "gone" in load_limits.said(held) and "no such subpipeline" in load_limits.said(held)
    assert run(["set", "--store-workers", "32"], monkeypatch, file) == 0  # the stale name does not refuse a change, and the change drops it
    assert json.loads(file.read_text()) == {"steps": {"big": 8}, "store_workers": 32}
    assert "dropped gone" in capsys.readouterr().out
    assert run(["set", "--unset-step", "gone"], monkeypatch, file) == 0  # a name already gone is no error
