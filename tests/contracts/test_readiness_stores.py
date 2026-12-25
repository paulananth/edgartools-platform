"""The readiness gate reads the store it is told to read, and asks a disposable store only what that store has."""

import pytest

import readiness

DATA, CONTROL, CONFIG = "data", "control", "config"


def write_duty(folder, name, login="duty"):
    lines = [f"export {variable}=postgresql://{login}:pw@127.0.0.1:5432/{database}"
             for variable, database in (("DATA_URL", DATA), ("CONTROL_URL", CONTROL), ("CONFIG_URL", CONFIG))]
    (folder / name).write_text("\n".join(lines) + "\n")


def test_a_login_connects_only_to_the_databases_of_its_duty(tmp_path, monkeypatch):
    for name in ("owner.env", "worker.env", "governance.env"):
        write_duty(tmp_path, name)
    reached = []

    class Connection:
        def close(self):
            pass

    import psycopg2
    monkeypatch.setattr(psycopg2, "connect", lambda url, **_: reached.append(url.rsplit("/", 1)[1]) or Connection())
    readiness.login_facts(tmp_path, hosted=False)
    # owner.env reaches `postgres`; worker.env, all three; governance.env, the two it deploys and registers in
    assert sorted(reached) == sorted(["postgres", DATA, CONTROL, CONFIG, DATA, CONFIG])


def test_a_disposable_store_is_not_asked_for_a_reader_login(tmp_path, monkeypatch):
    for name in ("owner.env", "worker.env", "governance.env"):
        write_duty(tmp_path, name)
    import psycopg2
    monkeypatch.setattr(psycopg2, "connect", lambda url, **_: type("C", (), {"close": lambda self: None})())
    assert set(readiness.login_facts(tmp_path, hosted=False)) == {"owner.env", "worker.env", "governance.env"}
    assert readiness.login_facts(tmp_path)["reader.env"].startswith("unreadable")


def test_a_loader_that_cannot_be_read_reports_no_session_count():
    guards, reference, sessions = readiness.sql_facts({}, {})
    assert (guards, reference, sessions) == (None, None, None)


def test_a_disposable_store_is_graded_without_the_hosted_checks():
    facts = {"loader": None, "reference": {"codes": 1, "code_sets": 1, "silver_tables": 1, "specs": 1}, "logins": {"worker.env": "answers"},
             "state": {"verdict": "fresh"}, "registered": {"policies": 1, "datasets": 1, "declared_datasets": 1, "profiles": 1, "profiles_granted": 1},
             "loads_running": 0, "loader_sessions": 0, "account": "not asked", "mirror": "not asked"}
    assert all(r["ok"] for r in readiness.evaluate(facts, hosted=False))
    assert {"GUARDS", "ACCOUNT", "MIRRORED"} <= {r["id"] for r in readiness.evaluate(facts) if not r["ok"]}


def test_an_unread_session_count_is_not_a_quiet_loader():
    facts = {"loader": None, "reference": None, "logins": {}, "state": None, "registered": None,
             "loads_running": 0, "loader_sessions": None, "account": "x", "mirror": "x"}
    quiet = next(r for r in readiness.evaluate(facts, hosted=False) if r["id"] == "QUIET")
    assert quiet["ok"] is False


def test_readiness_refuses_to_run_without_a_stores_folder(monkeypatch, capsys):
    monkeypatch.delenv("STORES", raising=False)
    with pytest.raises(SystemExit) as stopped:
        readiness.main([])
    assert stopped.value.code == 2
    assert "--stores" in capsys.readouterr().err


def graded(**changes):
    facts = {"loader": None, "reference": {"codes": 1, "code_sets": 1, "silver_tables": 1, "specs": 1}, "logins": {},
             "state": {"verdict": "fresh"}, "registered": {"policies": 1, "datasets": 1, "declared_datasets": 1, "profiles": 1,
                                                          "profiles_granted": 1},
             "loads_running": 0, "loader_sessions": 0, "account": "not asked", "mirror": "not asked"}
    facts["reference"] = {**facts["reference"], **changes.get("reference", {})}
    facts["registered"] = {**facts["registered"], **changes.get("registered", {})}
    return {r["id"]: r["ok"] for r in readiness.evaluate(facts, hosted=False)}


def test_a_platform_that_declares_no_code_set_or_source_needs_none_published():
    assert graded(reference={"codes": 0, "code_sets": 0, "specs": 0, "silver_tables": 3},
                  registered={"datasets": 0, "declared_datasets": 0})["REFERENCE"] is True
    assert graded(reference={"codes": 0, "code_sets": 0, "specs": 0, "silver_tables": 3},
                  registered={"datasets": 0, "declared_datasets": 0})["REGISTERED"] is True


def test_a_declared_code_set_or_dataset_that_is_missing_still_fails():
    assert graded(reference={"codes": 0, "code_sets": 2})["REFERENCE"] is False
    assert graded(reference={"silver_tables": 3, "specs": 4})["REFERENCE"] is False
    assert graded(registered={"datasets": 0, "declared_datasets": 3})["REGISTERED"] is False


def test_a_hosted_store_behind_this_commit_is_not_ready():
    facts = {"loader": None, "reference": None, "logins": {}, "state": None, "registered": None, "loads_running": 0,
             "loader_sessions": 0, "account": "x", "mirror": "x",
             "commit": {"rules_deployed": False, "other_specs": ["holding"]}}
    grade = next(r for r in readiness.evaluate(facts) if r["id"] == "COMMIT")
    assert grade["ok"] is False and grade["evidence"] == {"rules_deployed": False, "other_specs": ["holding"]}
    held = {**facts, "commit": {"rules_deployed": True, "other_specs": []}}
    assert next(r for r in readiness.evaluate(held) if r["id"] == "COMMIT")["ok"] is True
    unread = next(r for r in readiness.evaluate({**facts, "commit": None}) if r["id"] == "COMMIT")
    assert unread["ok"] is False
    assert "COMMIT" not in {r["id"] for r in readiness.evaluate(facts, hosted=False)}  # a disposable store deploys as it is made


def test_a_clear_preflight_does_not_ask_for_this_commit_since_the_clear_can_be_what_brings_it():
    facts = {"loader": None, "reference": None, "logins": {}, "state": None, "registered": None, "loads_running": 0,
             "loader_sessions": 0, "account": "x", "mirror": "not asked", "commit": "not asked"}
    assert "COMMIT" not in {r["id"] for r in readiness.evaluate(facts, include_mirror=False)}
