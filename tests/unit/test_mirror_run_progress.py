import importlib.util
import io
import sys
from pathlib import Path

import pytest

from edgar_warehouse.hosted_store_clear_progress import (
    record_backup_waiver, record_unit, snapshot, start_run,
)

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/data-platform/scripts/exposure/mirror_run.py"
spec = importlib.util.spec_from_file_location("mirror_run_progress", SCRIPT)
mirror_run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mirror_run)

def ready_for_reset(run_id, stores):
    for index in range(11):
        record_unit(run_id, "preflight", f"check-{index}", "completed", stores)
    record_backup_waiver(run_id, ["mdm", "silver", "rdm"], "waive", stores)
    for store in ("mdm", "rdm", "silver", "bookkeeping", "change_journal"):
        record_unit(run_id, "plans", store, "completed", stores)


def ready_for_mirror_restore(run_id, stores):
    for store in ("mdm", "rdm", "silver", "bookkeeping", "change_journal"):
        record_unit(run_id, "reset", store, "completed", stores)
        record_unit(run_id, "initialize", store, "completed", stores)
    for index in range(11):
        record_unit(run_id, "rdm", f"code-{index}", "completed", stores)

MANAGED = {"mirror": "edgartools_mirror", "tables": [{"layer": "silver", "table": "set_aside"}]}
EXPOSURE = {
    "layers": {"silver": {"source_schema": "silver", "connection": "DATA_URL", "target_schema": "SILVER"}},
    "tables": [{"layer": "silver", "table": "set_aside"}],
}


def test_suspension_check_writes_only_verified_progress(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(mirror_run.mirror_sql, "load", lambda _path: MANAGED if _path == mirror_run.mirror_sql.MANAGED else EXPOSURE)
    monkeypatch.setattr(mirror_run.mirror_sql, "tables", lambda _managed, _exposure: ["silver.set_aside"])
    monkeypatch.setattr(mirror_run.readiness, "run_as_mirror_operator", lambda _statement: [
        {"MIRROR_NAME": "edgartools_mirror", "STATUS": "SUSPENDED"}
    ])
    run_id = start_run(stores_folder=tmp_path)
    ready_for_reset(run_id, tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO("CALL SNOWFLAKE.POSTGRES.LIST_MIRRORS();"))
    assert mirror_run.main(["--progress-run-id", run_id, "--progress-unit", "suspended",
                            "--stores-folder", str(tmp_path)]) == 0
    assert "suspended" in capsys.readouterr().out.lower()
    assert snapshot(run_id, tmp_path)["steps"]["mirror_suspend"]["state"] == "complete"

def test_rebind_plans_from_source_and_refuses_stale_digest(tmp_path, monkeypatch):
    managed = {**MANAGED, "postgres_database": "data"}
    config = {mirror_run.mirror_sql.MANAGED: managed,
              mirror_run.mirror_sql.EXPOSURE: EXPOSURE,
              mirror_run.mirror_sql.NAMES: {"mirror": {"database": "TARGET"}}}
    monkeypatch.setattr(mirror_run.mirror_sql, "load", config.__getitem__)
    held = []
    changes = []

    def execute(statement):
        if "LIST_MIRRORS" in statement:
            return [{"MIRROR_NAME": managed["mirror"], "POSTGRES_DATABASE": "data", "TARGET_DATABASE": "TARGET",
                     "POSTGRES_INSTANCE": "INSTANCE", "STATUS": "SUSPENDED"}]
        changes.append(statement)
        if "add_tables => ['silver.set_aside']" in statement and "remove_tables => NULL" in statement:
            held.append("silver.set_aside")
        return []

    monkeypatch.setattr(mirror_run.readiness, "run_as_mirror_operator", execute)
    monkeypatch.setattr(mirror_run, "publication_tables", lambda *_: list(held))
    plan, = mirror_run.reconcile_publication(tmp_path, approved_digest=None)
    assert plan["add"] == ["silver.set_aside"]
    assert not changes
    with pytest.raises(ValueError, match="plan changed"):
        mirror_run.reconcile_publication(tmp_path, approved_digest="0" * 64)
    assert not changes
    assert mirror_run.reconcile_publication(tmp_path, approved_digest=plan["plan_sha256"])[0]["bound"] == 1


def test_mirror_restart_is_refused_until_the_store_reset_finishes(tmp_path, monkeypatch, capsys):
    run_id = start_run(stores_folder=tmp_path)
    called = []
    monkeypatch.setattr(mirror_run.readiness, "run_as_mirror_operator", lambda statement: called.append(statement) or [])
    monkeypatch.setattr(sys, "stdin", io.StringIO("CALL SNOWFLAKE.POSTGRES.RESTART_MIRROR('edgartools_mirror');"))
    assert mirror_run.main(["--progress-run-id", run_id, "--progress-unit", "restarted",
                            "--stores-folder", str(tmp_path)]) == 1
    assert called == []
    assert "reset" in capsys.readouterr().err


def test_mirror_restart_requires_source_initialization_even_after_reset(tmp_path, monkeypatch, capsys):
    run_id = start_run(stores_folder=tmp_path)
    for store in ("mdm", "rdm", "silver", "bookkeeping", "change_journal"):
        record_unit(run_id, "reset", store, "completed", tmp_path)
    for index in range(11):
        record_unit(run_id, "rdm", f"code-{index}", "completed", tmp_path)
    record_unit(run_id, "mirror_restore", "reconciled", "completed", tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO("CALL SNOWFLAKE.POSTGRES.RESTART_MIRROR('edgartools_mirror');"))
    assert mirror_run.main(["--progress-run-id", run_id, "--progress-unit", "restarted",
                            "--stores-folder", str(tmp_path)]) == 1
    assert "incomplete: initialize" in capsys.readouterr().err


def test_final_mirror_readback_fails_until_every_table_replicates(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(mirror_run.mirror_sql, "load", lambda _path: MANAGED if _path == mirror_run.mirror_sql.MANAGED else EXPOSURE)
    run_id = start_run(stores_folder=tmp_path)
    ready_for_reset(run_id, tmp_path)
    ready_for_mirror_restore(run_id, tmp_path)
    record_unit(run_id, "mirror_restore", "reconciled", "completed", tmp_path)
    record_unit(run_id, "mirror_restore", "restarted", "completed", tmp_path)
    monkeypatch.setattr(mirror_run.readiness, "run_as_mirror_operator", lambda _statement: [
        {"SOURCE_SCHEMA_NAME": "silver", "SOURCE_TABLE_NAME": "set_aside", "STATE": "SNAPSHOTTING"}
    ])
    monkeypatch.setattr(sys, "stdin", io.StringIO("CALL SNOWFLAKE.POSTGRES.LIST_MIRRORED_TABLES('edgartools_mirror');"))
    assert mirror_run.main(["--progress-run-id", run_id, "--progress-unit", "readback",
                            "--stores-folder", str(tmp_path)]) == 1
    assert "not replicating" in capsys.readouterr().err
    assert snapshot(run_id, tmp_path)["steps"]["mirror_restore"]["state"] == "failed"
