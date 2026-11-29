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
            lambda _store, _rows: [{"schema": "mdm", "table": "dynamic_table"}])
    checked(monkeypatch, reset, "read_plan",
            lambda _conn, _engine, _store, tables, require_all=False: {
                "store": "mdm", "database": "data", "postgres_major": 16,
                "tables": tables, "plan_sha256": "0" * 64,
            })
    checked(monkeypatch, reset, "inventory", lambda _conn, _schema: [])
    checked(monkeypatch, connections, "store_engine", lambda store: Disposable())
    sessions(monkeypatch, ["walsender 1"])
    code = reset.main([
        "--store", "mdm", "--drop-schema", "--apply", "--words", "run table reset",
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
        {"schema": "mdm", "table": "current_table_a"},
        {"schema": "mdm", "table": "current_table_b"},
        {"schema": "mdm", "table": "migration"},
        {"schema": "mdm", "table": "table_spec"},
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

    code = reset.main(["--store", "mdm", "--drop-schema", "--progress-run-id", run_id])
    assert code == 0 and "Plan only; nothing changed" in capsys.readouterr().out
    assert [item["table"] for item in selected] == [
        "table_added_later", "another_dynamic_table", "migration", "table_spec",
    ]
    assert not (stores / "clear-runs" / run_id / "manifests").exists()
    assert snapshot(run_id, stores)["steps"]["plans"]["units"]["mdm"] == "completed"


def test_external_schema_dependencies_are_read_from_catalog():
    class Result:
        def all(self):
            return [("public", "view_consuming_mdm")]

    class Connection:
        def execute(self, statement, parameters):
            assert parameters["schema"] == "mdm"
            assert "pg_depend" in str(statement)
            return Result()

    assert reset.external_dependencies(Connection(), "mdm") == [
        {"schema": "public", "identity": "view_consuming_mdm"},
    ]




def test_schema_apply_drops_the_selected_schema_cascade(monkeypatch, tmp_path):
    from types import SimpleNamespace

    class Connection:
        def __init__(self):
            self.statements = []

        def exec_driver_sql(self, statement):
            self.statements.append(statement)

        def scalar(self, _statement, _params=None):
            return False

    class Engine:
        dialect = SimpleNamespace(
            name="postgresql",
            identifier_preparer=SimpleNamespace(quote=lambda value: f'"{value}"'),
        )

        def __init__(self):
            self.connection = Connection()

        def begin(self):
            return contextlib.nullcontext(self.connection)

    engine = Engine()
    receipts = []
    plan = {
        "store": "mdm",
        "database": "data",
        "postgres_major": 16,
        "schema": "mdm",
        "schema_oid": 23,
        "action": "drop_schema",
        "tables": [{"schema": "mdm", "table": "live_table"}],
        "plan_sha256": "a" * 64,
    }
    checked(monkeypatch, reset, "blocking_sessions", lambda _conn, _mirror_suspended: "")
    checked(monkeypatch, reset, "read_plan", lambda *_args, **_kwargs: plan)
    checked(monkeypatch, reset, "append_receipt", receipts.append)
    monkeypatch.setenv("STORES_FOLDER", str(tmp_path))

    with pytest.raises(ValueError, match="scope changed"):
        reset.apply_plan(engine, "mdm", [], "reset authorized", "b" * 64, mirror_suspended=True)
    assert not any(statement.startswith("DROP") for statement in engine.connection.statements)
    receipts.clear()
    result = reset.apply_plan(engine, "mdm", [], "reset authorized", "a" * 64, mirror_suspended=True)

    assert result == plan
    assert 'DROP SCHEMA IF EXISTS "mdm" CASCADE' in engine.connection.statements
    assert not any("TRUNCATE TABLE" in statement for statement in engine.connection.statements)
    assert [receipt["status"] for receipt in receipts] == ["pending", "complete"]
