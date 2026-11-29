"""A table reset waits for the sessions that block it to leave, and names them when they stay."""
import contextlib
import importlib.util
from pathlib import Path

import pytest

from tests.support.patching import checked

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("reset_hosted_tables", ROOT / "infra/scripts/reset-hosted-tables.py")
reset = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reset)


class Engine:
    def connect(self):
        return contextlib.nullcontext(object())


def sessions(monkeypatch, answers):
    answers = iter(answers)
    checked(monkeypatch, reset, "blocking_sessions", lambda conn, mirror_suspended=False: next(answers))


def test_the_reset_starts_once_a_suspended_mirrors_walsender_has_left(monkeypatch):
    sessions(monkeypatch, ["walsender 1", "walsender 1", ""])
    reset.wait_for_quiet(Engine(), minutes=1, every=0)


def test_a_session_that_stays_past_the_bound_refuses_the_reset_and_is_named(monkeypatch):
    sessions(monkeypatch, ["walsender 1"] * 3)
    with pytest.raises(reset.BlockedError, match="walsender 1"):
        reset.wait_for_quiet(Engine(), minutes=0, every=0)


def test_a_blocked_reset_says_what_blocks_it(capsys, monkeypatch, tmp_path):
    import edgar_warehouse.database_connections as connections
    from edgar_warehouse.hosted_store_clear_progress import record_backup_waiver, record_unit, snapshot, start_run

    class Disposable(Engine):
        def dispose(self):
            pass

    run_id = start_run(stores_folder=tmp_path)
    monkeypatch.setenv("STORES_FOLDER", str(tmp_path))
    for index in range(11):
        record_unit(run_id, "preflight", f"check-{index}", "completed", tmp_path)
    record_backup_waiver(run_id, ["mdm", "silver", "rdm"], "waive", tmp_path)
    for store in ("mdm", "rdm", "silver", "bookkeeping", "change_journal"):
        record_unit(run_id, "plans", store, "completed", tmp_path)
    record_unit(run_id, "mirror_suspend", "suspended", "completed", tmp_path)
    checked(monkeypatch, reset, "reset_tables",
            lambda _store, _rows: [{"schema": "mdm", "table": "dynamic_table", "action": "truncate"}])
    checked(monkeypatch, reset, "read_plan",
            lambda _conn, _engine, _store, tables, require_all=False: {
                "store": "mdm", "database": "data", "postgres_major": 16,
                "tables": tables, "plan_sha256": "0" * 64,
            })
    checked(monkeypatch, reset, "inventory", lambda _conn, _schema: [])
    checked(monkeypatch, connections, "store_engine", lambda store: Disposable())
    sessions(monkeypatch, ["walsender 1"])
    code = reset.main([
        "--store", "mdm", "--apply", "--words", "run table reset",
        "--plan-sha256", "0" * 64, "--progress-run-id", run_id,
        "--with-suspended-mirror",
    ])
    assert code == 2 and "walsender 1" in capsys.readouterr().err
    status = snapshot(run_id, tmp_path)
    assert status["steps"]["reset"]["completed"] == 0
    assert status["steps"]["reset"]["state"] == "failed"


def test_reset_table_names_follow_live_inventory_without_a_fixed_table_list():
    found = [
        {"table": "current_table_a"},
        {"table": "current_table_b"},
        {"table": "migration"},
        {"table": "table_spec"},
    ]
    assert reset.reset_tables("mdm", found) == [
        {"schema": "mdm", "table": "current_table_a", "action": "truncate"},
        {"schema": "mdm", "table": "current_table_b", "action": "truncate"},
        {"schema": "mdm", "table": "migration", "action": "truncate"},
        {"schema": "mdm", "table": "table_spec", "action": "truncate"},
    ]


def test_plan_uses_live_table_names_without_writing_a_manifest(tmp_path, monkeypatch, capsys):
    import edgar_warehouse.database_connections as connections
    from edgar_warehouse.hosted_store_clear_progress import snapshot, start_run
    from types import SimpleNamespace

    class Disposable(Engine):
        dialect = SimpleNamespace(name="postgresql")
        def dispose(self):
            pass

    stores = tmp_path / "stores"
    run_id = start_run(stores_folder=stores)
    monkeypatch.setenv("STORES_FOLDER", str(stores))
    discovered = [
        {"table": "table_added_later", "kind": "r", "persistence": "p", "inherited": False, "rows_estimate": 10},
        {"table": "another_dynamic_table", "kind": "r", "persistence": "p", "inherited": False, "rows_estimate": 20},
        {"table": "migration", "kind": "r", "persistence": "p", "inherited": False, "rows_estimate": 1},
        {"table": "table_spec", "kind": "r", "persistence": "p", "inherited": False, "rows_estimate": 1},
    ]
    selected = []
    checked(monkeypatch, reset, "inventory", lambda _conn, _schema: discovered)
    checked(monkeypatch, reset, "read_plan",
            lambda _conn, _engine, store, tables, require_all=False: selected.extend(tables) or {
                "store": store, "database": "data", "postgres_major": 16,
                "tables": tables, "plan_sha256": "a" * 64,
            })
    checked(monkeypatch, reset, "show_plan", lambda _plan: None)
    checked(monkeypatch, connections, "store_engine", lambda _store: Disposable())

    code = reset.main(["--store", "mdm", "--progress-run-id", run_id])
    assert code == 0 and "Plan only; nothing changed" in capsys.readouterr().out
    assert [item["table"] for item in selected] == [
        "table_added_later", "another_dynamic_table", "migration", "table_spec",
    ]
    assert not (stores / "clear-runs" / run_id / "manifests").exists()
    assert snapshot(run_id, stores)["steps"]["plans"]["units"]["mdm"] == "completed"


def test_truncate_trigger_names_and_states_come_from_live_catalog():
    class Result:
        def all(self):
            return [("future_trigger", "A")]

    class Connection:
        def execute(self, statement, parameters):
            assert parameters == {"schema": "mdm", "table": "current_table"}
            assert "pg_trigger" in str(statement)
            return Result()

    assert reset.truncate_triggers(Connection(), "mdm", "current_table") == [
        {"name": "future_trigger", "enabled": "A"},
    ]

