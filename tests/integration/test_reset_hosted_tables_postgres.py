"""A reset of silver drops every schema that holds silver's records, and no other store's."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from sqlalchemy import text

_spec = importlib.util.spec_from_file_location(
    "reset_hosted_tables", Path(__file__).resolve().parents[2] / "infra" / "scripts" / "reset-hosted-tables.py")
reset = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reset)


def test_a_silver_reset_drops_its_record_schemas_with_it_and_leaves_another_store(postgres, tmp_path, monkeypatch):
    monkeypatch.setenv("STORES_FOLDER", str(tmp_path))
    engine = postgres[0]
    with engine.begin() as conn:
        for name in ("silver.visit", "config.table_spec", "silver_change_journal.pending_recalculation", "mdm.kept"):
            conn.exec_driver_sql(f"CREATE SCHEMA IF NOT EXISTS {name.split('.')[0]}")
            conn.exec_driver_sql(f"CREATE TABLE {name} (id bigint)")
    with engine.connect() as conn:
        tables = reset.live(conn, "silver")
        checklist = reset.read_checklist(conn, engine, "silver", tables, require_all=True)
    reset.apply_checklist(engine, "silver", tables, "yes", checklist["checklist_sha256"])
    with engine.connect() as conn:
        left = set(conn.scalars(text("SELECT nspname FROM pg_namespace WHERE nspname IN "
                                     "('silver', 'config', 'silver_change_journal', 'mdm')")))
    assert left == {"mdm"}


def test_an_mdm_reset_drops_the_master_views_over_it_and_keeps_silver(postgres, tmp_path, monkeypatch):
    monkeypatch.setenv("STORES_FOLDER", str(tmp_path))
    engine = postgres[0]
    with engine.begin() as conn:
        for schema in ("mdm", "silver", "master"):
            conn.exec_driver_sql(f"CREATE SCHEMA IF NOT EXISTS {schema}")
        conn.exec_driver_sql("CREATE TABLE IF NOT EXISTS mdm.ward (id bigint)")
        conn.exec_driver_sql("CREATE TABLE IF NOT EXISTS silver.visit (id bigint)")
        conn.exec_driver_sql("CREATE OR REPLACE VIEW master.ward AS SELECT w.id FROM mdm.ward w JOIN silver.visit v USING (id)")
    with engine.connect() as conn:
        tables = reset.live(conn, "mdm")
        checklist = reset.read_checklist(conn, engine, "mdm", tables, require_all=True)
    reset.apply_checklist(engine, "mdm", tables, "yes", checklist["checklist_sha256"])
    with engine.connect() as conn:
        left = set(conn.scalars(text("SELECT nspname FROM pg_namespace WHERE nspname IN ('mdm', 'silver', 'master')")))
    assert left == {"silver"}
