"""The profiler reads the same invented tables with the same rows on every supported store; its database input names its schemas."""
import importlib
import sys
from pathlib import Path

import duckdb
import pytest
from sqlalchemy import inspect, text

sys.path.insert(0, str(Path(__file__).parents[2] / "skills/data-profiling/scripts"))
inputs = importlib.import_module("profiling.inputs")


def test_a_named_schema_of_each_store_gives_its_tables_with_exact_values(database_factory, monkeypatch, tmp_path):
    with database_factory() as (admin, _runtime, _role):
        with admin.begin() as conn:
            conn.execute(text("CREATE TABLE profiled_visit (visit_id BIGINT, amount DECIMAL(12,2), seen DATE, note VARCHAR(20))"))
            conn.execute(text("INSERT INTO profiled_visit VALUES (1, 10.50, '2026-01-02', 'first'), (2, 3.25, '2026-01-03', NULL)"))
            conn.execute(text("CREATE TABLE profiled_lab (lab_id BIGINT)"))
            conn.execute(text("INSERT INTO profiled_lab VALUES (7)"))
        schema = inspect(admin).default_schema_name if admin.dialect.name != "mysql" else admin.url.database
        monkeypatch.setenv("PROFILED_DATABASE", admin.url.render_as_string(hide_password=False))
        con = duckdb.connect()

        parts = inputs.register(con, "invented", f"env:PROFILED_DATABASE#{schema}", tmp_path / "work")

        named = {p.name: p for p in parts if p.name.startswith("profiled_") or p.name.endswith(".profiled_visit") or p.name.endswith(".profiled_lab")}
        assert len(named) == 2 and all(p.scan == "full" and p.not_read is None for p in named.values())
        visit = next(name for name in named if name.endswith("profiled_visit"))
        assert con.execute(f'SELECT visit_id, CAST(amount AS VARCHAR), CAST(seen AS VARCHAR), note FROM "{visit}" ORDER BY 1').fetchall() == [
            (1, "10.50", "2026-01-02", "first"), (2, "3.25", "2026-01-03", None)]
