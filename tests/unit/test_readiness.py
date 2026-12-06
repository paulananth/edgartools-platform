"""The readiness gate: a load starts only when the infrastructure passed its checks for this store and this code."""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "data-operations" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import readiness  # noqa: E402

ET = ZoneInfo("America/New_York")
NOW = datetime(2026, 11, 19, 12, 0, tzinfo=ET)


def record(tmp_path, **changes):
    body = {"passed": True, "at": (NOW - timedelta(hours=1)).isoformat(), "generation": "g1"}
    body.update(changes)
    (tmp_path / readiness.READY).write_text(json.dumps(body))


def test_the_gate_is_closed_without_a_record(tmp_path):
    assert "run readiness.py" in readiness.gate(tmp_path, "g1", NOW)


def test_the_gate_opens_for_a_fresh_pass_of_this_store_whatever_the_commit(tmp_path):
    record(tmp_path, sha="any-other-commit")
    assert readiness.gate(tmp_path, "g1", NOW) is None


@pytest.mark.parametrize("change, generation, words", [
    ({"passed": False}, "g1", "failed"),
    ({}, "g2", "made again"),
    ({}, "", "made again"),
    ({"at": (NOW - timedelta(hours=25)).isoformat()}, "g1", "a day old"),
])
def test_the_gate_closes_when_the_pass_is_not_for_this_store_or_this_day(tmp_path, change, generation, words):
    record(tmp_path, **change)
    assert words in readiness.gate(tmp_path, generation, NOW)


def test_an_unreadable_record_closes_the_gate(tmp_path):
    (tmp_path / readiness.READY).write_text("{not json")
    assert "cannot be read" in readiness.gate(tmp_path, "g1", NOW)


def facts(**changes):
    base = {"loader": {"limit": 300, "settings": {"work_mem": "64MB", "statement_timeout": "4h", "idle_in_transaction_session_timeout": "10min"}},
            "reference": {"codes": 7000, "specs": 20, "silver_tables": 20}, "loads_running": 0, "loader_sessions": 0,
            "logins": {"worker.env": "answers", "reader.env": "answers"}, "state": {"verdict": "fresh", "done_steps": 0},
            "registered": {"policies": 1, "datasets": 18, "profiles": 10, "profiles_granted": 10}, "mirror": "exact",
            "account": "this account"}
    base.update(changes)
    return base


def failed(facts_):
    return {r["id"] for r in readiness.evaluate(facts_) if not r["ok"]}


def test_ready_infrastructure_passes_every_check():
    assert failed(facts()) == set()
def test_clear_preflight_skips_only_the_mirror_gate_and_does_not_open_load_readiness(tmp_path, monkeypatch):
    from edgar_warehouse.hosted_store_clear_progress import snapshot, start_run

    stores = tmp_path / "stores"
    run_id = start_run(stores_folder=stores)
    monkeypatch.setattr(readiness, "gather", lambda _stores, include_mirror, include_gold=False: facts(mirror="missing: silver.set_aside"))

    assert readiness.main([
        "--stores", str(stores), "--progress-run-id", run_id, "--progress-step", "preflight",
    ]) == 0
    progress = snapshot(run_id, stores)
    assert progress["steps"]["preflight"]["state"] == "complete"
    assert progress["steps"]["preflight"]["completed"] == len(readiness.CHECKS) - 1
    assert "MIRRORED" not in progress["steps"]["preflight"]["units"]
    assert not (stores / readiness.READY).exists()


def test_final_readiness_keeps_mirror_as_a_hard_gate(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace

    from edgar_warehouse.hosted_store_clear_progress import snapshot, start_run

    stores = tmp_path / "stores"
    run_id = start_run(stores_folder=stores)
    monkeypatch.setattr(readiness, "gather", lambda _stores, include_mirror, include_gold=False: facts(mirror="missing: silver.set_aside"))
    monkeypatch.setitem(
        sys.modules,
        "load_jobs",
        SimpleNamespace(
            load_env=lambda _path: {},
            data_url=lambda _env: "dsn",
            database_generation=lambda _url: "g1",
        ),
    )

    assert readiness.main([
        "--stores", str(stores), "--progress-run-id", run_id, "--progress-step", "readiness",
    ]) == 1
    progress = snapshot(run_id, stores)
    assert progress["steps"]["readiness"]["state"] == "failed"
    record = json.loads((stores / readiness.READY).read_text())
    assert record["checks"]["MIRRORED"] is False


@pytest.mark.parametrize("check, change", [
    ("GUARDS", {"loader": None}),
    ("GUARDS", {"loader": {"limit": -1, "settings": {"work_mem": "64MB", "statement_timeout": "4h", "idle_in_transaction_session_timeout": "10min"}}}),
    ("GUARDS", {"loader": {"limit": 300, "settings": {"statement_timeout": "4h"}}}),
    ("REFERENCE", {"reference": None}),
    ("REFERENCE", {"reference": {"codes": 0, "specs": 20, "silver_tables": 20}}),
    ("REFERENCE", {"reference": {"codes": 7000, "specs": 20, "silver_tables": 3}}),
    ("QUIET", {"loads_running": 1}),
    ("QUIET", {"loader_sessions": 4}),
    # The gate once passed on a freshly initialized store with steps 5 to 7 of the init runbook not run, and every load step
    # then stopped at once ("permission denied for schema mdm").
    ("REGISTERED", {"registered": None}),
    ("REGISTERED", {"registered": {"policies": 0, "datasets": 18, "profiles": 10, "profiles_granted": 10}}),
    ("REGISTERED", {"registered": {"policies": 1, "datasets": 0, "profiles": 10, "profiles_granted": 10}}),
    ("REGISTERED", {"registered": {"policies": 1, "datasets": 18, "profiles": 10, "profiles_granted": 0}}),
])
def test_each_unready_fact_fails_its_own_check(check, change):
    assert check in failed(facts(**change))


@pytest.mark.parametrize("host, rows, verdict", [
    ("here.invalid", [{"host": "HERE.invalid"}], "this account"),
    ("former.invalid", [{"host": "here.invalid"}], "another account's instance"),
    ("here.invalid", [], "unreadable (the mirror operator lists no instance)"),
])
def test_the_store_is_one_of_the_instances_the_loads_account_lists(host, rows, verdict):
    found = readiness.account_fact(f"postgresql+psycopg2://loader:p-invented@{host}:5432/data", lambda _sql: rows)
    assert found == verdict


def test_a_store_on_another_account_stops_a_load_and_a_clear_preflight():
    changed = facts(account="another account's instance")
    assert failed(changed) == {"ACCOUNT"}
    assert {r["id"] for r in readiness.evaluate(changed, include_mirror=False) if not r["ok"]} == {"ACCOUNT"}


def test_the_gate_checks_live_operations_facts_only():
    assert set(readiness.CHECKS) == {"GUARDS", "REFERENCE", "QUIET", "LOGINS", "STATE", "REGISTERED", "ACCOUNT", "MIRRORED"}


def test_load_jobs_starts_nothing_until_the_gate_is_open(tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("load_jobs_gate", SCRIPTS / "load_jobs.py")
    chain = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(chain)
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setattr(chain, "LOGS", tmp_path / "logs")
    monkeypatch.setattr(chain, "subprocess", type("S", (), {"Popen": staticmethod(lambda *a, **k: (_ for _ in ()).throw(AssertionError("started"))),
                                                            "run": staticmethod(lambda *a, **k: (_ for _ in ()).throw(AssertionError("started")))}))
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--auto"])
    (tmp_path / "worker.env").write_text("")
    assert chain.main() == 2
    assert "Not started" in capsys.readouterr().err


def test_the_engine_hash_follows_the_source_and_not_the_file_times(tmp_path):
    crate = tmp_path / "crate"
    (crate / "src").mkdir(parents=True)
    (crate / "src" / "lib.rs").write_text("fn a() {}")
    (crate / "Cargo.toml").write_text("[package]")
    first = readiness.engine_hash(crate)
    import os
    os.utime(crate / "src" / "lib.rs", (1, 1))  # a checkout changes times, not content
    assert readiness.engine_hash(crate) == first
    (crate / "src" / "lib.rs").write_text("fn b() {}")
    assert readiness.engine_hash(crate) != first


@pytest.mark.parametrize("change", [
    {"logins": {"worker.env": "answers", "governance.env": "does not answer (OperationalError)"}},
    {"logins": {}},
    {"state": None},
    {"state": {"verdict": "adopted", "done_steps": 59}},
])
def test_a_login_that_fails_or_a_state_file_unread_closes_the_gate(change):
    assert {"LOGINS", "STATE"} & failed(facts(**change))


def test_a_state_file_that_will_be_set_aside_is_shown_and_a_catalog_that_drifted_or_is_down_never_closes_the_gate():
    assert failed(facts(state={"verdict": "set aside", "done_steps": 59})) == set()
    assert failed(facts(catalog="drift")) == set() and "CATALOG" not in readiness.CHECKS


def rendered_views():
    from edgar_warehouse.gold import views
    return sorted(name.removesuffix(".sql") for name in views.render_models())


def test_gold_is_built_only_when_the_snowflake_listing_holds_every_view_the_configuration_renders():
    names = rendered_views()
    listing = [{"name": name.upper()} for name in names]
    assert names  # a render that came back empty would make "built" meaningless
    assert readiness.gold_fact(lambda sql: listing) == "built"
    assert readiness.gold_fact(lambda sql: listing[1:]) == f"missing: 1 of {len(names)} views"
    assert readiness.gold_fact(lambda sql: []) == f"missing: {len(names)} of {len(names)} views"
    assert readiness.gold_fact(lambda sql: listing + [{"name": "A_VIEW_THE_CONFIGURATION_DOES_NOT_RENDER"}]) == "built"
    assert readiness.gold_fact(lambda sql: None).startswith("unreadable")


def test_a_refused_gold_listing_names_only_the_error_number():
    def refused(sql):
        raise readiness.SnowflakeRefused("390144")
    assert readiness.gold_fact(refused) == "unreadable (Snowflake error 390144)"


def test_a_load_gate_never_asks_for_gold_and_the_init_proof_fails_on_a_missing_view():
    asked = readiness.evaluate(facts(gold="missing: 1 of 3 views"), include_gold=True)
    assert [r["id"] for r in asked if not r["ok"]] == ["GOLD"]
    assert "GOLD" not in {r["id"] for r in readiness.evaluate(facts(gold="missing: 1 of 3 views"))}
    assert readiness.evaluate(facts(gold="built"), include_gold=True)[-1]["ok"] is True


def run_main(tmp_path, monkeypatch, *argv, **fact_changes):
    import sys
    from types import SimpleNamespace

    stores = tmp_path / "stores"
    stores.mkdir(exist_ok=True)
    monkeypatch.setattr(readiness, "gather", lambda _stores, include_mirror, include_gold=False: facts(**fact_changes))
    monkeypatch.setitem(sys.modules, "load_jobs", SimpleNamespace(load_env=lambda _path: {}, data_url=lambda _env: "dsn",
                                                                  database_generation=lambda _url: "g1"))
    return stores, readiness.main(["--stores", str(stores), *argv])


def test_a_gold_proof_that_fails_fails_the_run_but_never_closes_the_load_gate(tmp_path, monkeypatch):
    stores, code = run_main(tmp_path, monkeypatch, "--gold", gold="missing: 2 of 5 views")
    record = json.loads((stores / readiness.READY).read_text())
    assert code == 1
    assert record["passed"] is True and "GOLD" not in record["checks"]
    assert readiness.gate(stores, "g1") is None


def test_a_gold_proof_that_passes_succeeds_and_a_run_without_it_never_reads_gold(tmp_path, monkeypatch):
    assert run_main(tmp_path, monkeypatch, "--gold", gold="built")[1] == 0
    seen = []
    monkeypatch.setattr(readiness, "gold_fact", lambda *a: seen.append(1) or "built")
    stores, code = run_main(tmp_path, monkeypatch)
    assert code == 0 and seen == []


def test_a_missing_gold_reader_login_is_reported_as_not_tried(monkeypatch, tmp_path):
    monkeypatch.setattr(readiness, "GOLD_READER", tmp_path / "absent.env")
    assert readiness.gold_fact() == "unreadable (Snowflake error not tried: the Gold reader's login is missing)"


def results(**failing):
    return [{"id": cid, "title": cid, "ok": cid not in failing, "evidence": None} for cid in readiness.CHECKS]


def test_a_run_that_fails_only_because_a_load_runs_leaves_the_passing_record_for_that_store(tmp_path):
    """Running the gate beside a load fails QUIET; it must not close the gate under the scheduler that is running that load."""
    record(tmp_path)
    previous = json.loads((tmp_path / readiness.READY).read_text())
    assert readiness.next_record(previous, results(QUIET=1), "g1", NOW) is None
    for failing, generation in (({"QUIET": 1, "STATE": 1}, "g1"), ({"QUIET": 1}, "g2")):
        written = readiness.next_record(previous, results(**failing), generation, NOW)
        assert written is not None and written["passed"] is False
    assert readiness.next_record(None, results(QUIET=1), "g1", NOW)["passed"] is False
    assert readiness.next_record(previous, results(), "g1", NOW)["passed"] is True


def test_an_image_names_the_commit_ci_built_it_from_and_runs_neither_git_nor_gh(tmp_path, monkeypatch):
    """A loader image has no git checkout: the build writes the commit it built from into the image, and builds only main commits."""
    (tmp_path / readiness.IMAGE_COMMIT).write_text("abc123\n")

    def no_command(*args, **kwargs):
        raise AssertionError("an image runs no git or gh")
    monkeypatch.setattr(readiness.subprocess, "run", no_command)
    assert readiness.image_commit(tmp_path) == "abc123"


def test_a_folder_with_neither_a_checkout_nor_an_image_commit_has_no_commit(tmp_path):
    assert readiness.image_commit(tmp_path) == ""


def test_a_checkout_holding_a_commit_file_is_still_a_checkout(tmp_path):
    """A `COMMIT` file committed or left in a checkout must not stand in for git: only a folder without `.git` is an image."""
    (tmp_path / readiness.IMAGE_COMMIT).write_text("abc123\n")
    (tmp_path / ".git").write_text("gitdir: elsewhere\n")  # a worktree's .git is a file
    assert readiness.image_commit(tmp_path) == ""


def test_a_duty_login_is_tried_on_each_database_by_its_own_url_and_a_missing_url_keeps_the_gate_shut(tmp_path, monkeypatch):
    """A worker file without the config database's URL would pass a check that derives every database from DATA_URL, and its
    load would then stop at the first Rules call."""
    import psycopg2

    from tests.support.patching import checked

    def duty(login, databases):
        return "".join(f"export {variable}='postgresql://{login}:invented@h.invalid:5432/{database}'\n"
                       for variable, database in databases)

    every = (("DATA_URL", "data"), ("CONTROL_URL", "control"), ("CONFIG_URL", "config"))
    (tmp_path / "owner.env").write_text(duty("admin", every))
    (tmp_path / "worker.env").write_text(duty("edgar_loader", every[:2]))
    (tmp_path / "governance.env").write_text(duty("governance", every))
    (tmp_path / "reader.env").write_text(duty("ops_reader", every))
    tried = []

    class Connection:
        def close(self):
            pass

    def connect(*args, **kwargs):
        tried.append(args[0].rsplit("@", 1)[1])
        return Connection()

    checked(monkeypatch, psycopg2, "connect", connect)
    found = readiness.login_facts(tmp_path)
    assert found["worker.env"] == "unreadable (KeyError)"
    assert found["governance.env"] == found["reader.env"] == found["owner.env"] == "answers"
    assert tried.count("h.invalid:5432/config") == 2 and "h.invalid:5432/postgres" in tried


@pytest.mark.parametrize("fact", ["missing: silver.adv_custody", "not replicating: mdm.mastering_master (SNAPSHOTTING)",
                                  "unreadable (the mirror operator could not list the mirror)"])
def test_a_load_waits_for_the_mirror_that_init_makes(fact):
    assert failed(facts(mirror=fact)) == {"MIRRORED"}


def test_the_mirror_is_exact_only_when_its_listing_is_the_record_every_table_replicating():
    import sys
    sys.path.insert(0, str(Path(readiness.REPO) / "skills" / "data-platform" / "scripts" / "exposure"))
    import mirror_sql
    record = mirror_sql.tables(mirror_sql.load(mirror_sql.MANAGED), mirror_sql.load(mirror_sql.EXPOSURE))
    rows = [{"SOURCE_SCHEMA_NAME": t.split(".")[0], "SOURCE_TABLE_NAME": t.split(".")[1], "STATE": "REPLICATING"} for t in record]
    assert readiness.mirror_fact(lambda sql: rows) == "exact"
    assert readiness.mirror_fact(lambda sql: rows[1:]).startswith("missing:")
    assert "not replicating" in readiness.mirror_fact(lambda sql: [{**rows[0], "STATE": "SNAPSHOTTING"}, *rows[1:]])
    assert readiness.mirror_fact(lambda sql: None).startswith("unreadable")
    assert readiness.mirror_fact(lambda sql: {"error": "invented"}).startswith("unreadable")


def readiness_mirror_tables():
    sys.path.insert(0, str(Path(readiness.REPO) / "skills" / "data-platform" / "scripts" / "exposure"))
    import mirror_sql
    return mirror_sql.tables(mirror_sql.load(mirror_sql.MANAGED), mirror_sql.load(mirror_sql.EXPOSURE))


def operator_file(tmp_path):
    secret_file = tmp_path / "mirror-operator.env"
    secret_file.write_text("\n".join(f"export MIRROR_SNOWFLAKE_{k}=invented-{k.lower()}" for k in ("ACCOUNT", "USER", "PRIVATE_KEY_PATH", "ROLE", "WAREHOUSE")))
    return secret_file


def test_a_failed_listing_keeps_none_of_its_error_text(monkeypatch, tmp_path):
    import snowflake.connector
    from tests.support.patching import checked
    monkeypatch.setattr(readiness, "MIRROR_OPERATOR", operator_file(tmp_path))

    def refused(*_, **__):
        raise snowflake.connector.errors.DatabaseError("account invented-account not found")
    checked(monkeypatch, snowflake.connector, "connect", refused)
    with pytest.raises(readiness.SnowflakeRefused):
        readiness.run_as_mirror_operator("CALL x();")
    assert "invented" not in readiness.mirror_fact()


def test_a_refused_listing_names_snowflakes_error_number_and_nothing_of_its_text(monkeypatch, tmp_path):
    import snowflake.connector
    from tests.support.patching import checked
    monkeypatch.setattr(readiness, "MIRROR_OPERATOR", operator_file(tmp_path))

    def over_quota(*_, **__):
        raise snowflake.connector.errors.ProgrammingError("invented-account: warehouse refused", errno=90073)
    checked(monkeypatch, snowflake.connector, "connect", over_quota)
    assert readiness.mirror_fact() == "unreadable (Snowflake error 090073)"


def test_the_listing_is_read_as_the_mirror_operator_in_a_loader_image_that_has_no_snowflake_command(monkeypatch, tmp_path):
    import snowflake.connector
    from tests.support.patching import checked
    monkeypatch.setattr(readiness, "MIRROR_OPERATOR", operator_file(tmp_path))
    monkeypatch.setenv("PATH", str(tmp_path))
    record = sorted(readiness_mirror_tables())
    rows = [{"SOURCE_SCHEMA_NAME": t.split(".")[0], "SOURCE_TABLE_NAME": t.split(".")[1], "STATE": "REPLICATING"} for t in record]
    logins, statements = [], []

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def cursor(self, kind):
            assert kind is snowflake.connector.DictCursor
            return type("Cursor", (), {"execute": lambda cursor, sql: statements.append(sql) or cursor, "fetchall": lambda cursor: rows})()
    checked(monkeypatch, snowflake.connector, "connect", lambda **login: logins.append(login) or Connection())
    assert readiness.mirror_fact() == "exact"
    assert [{k: v for k, v in login.items() if k in ("user", "authenticator", "private_key_file", "role")} for login in logins] == [
        {"user": "invented-user", "authenticator": "SNOWFLAKE_JWT", "private_key_file": "invented-private_key_path", "role": "invented-role"}]
    assert statements and not statements[0].endswith(";")


def test_a_fact_that_cannot_be_read_names_the_kind_of_error_and_never_the_address(capsys):
    env = {"DATA_URL": "postgresql://invented:secret@127.0.0.1:1/data"}
    assert readiness.sql_facts(env, env) == (None, None, 1)
    said = capsys.readouterr().out
    assert "OperationalError" in said and "invented" not in said and "secret" not in said and "127.0.0.1" not in said
