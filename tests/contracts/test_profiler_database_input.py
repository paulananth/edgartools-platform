"""The profiler reads the schemas and tables a caller names from a database through SQLAlchemy; invented tables only."""
import importlib
import sys
from pathlib import Path

import duckdb
import pytest
from sqlalchemy import create_engine, text

SCRIPTS = Path(__file__).parents[2] / "skills/data-profiling/scripts"
sys.path.insert(0, str(SCRIPTS))
inputs = importlib.import_module("profiling.inputs")


@pytest.fixture
def database(tmp_path, monkeypatch):
    path = tmp_path / "invented.db"
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE visit (visit_id BIGINT, amount NUMERIC(12,2), seen DATE, note TEXT)"))
        conn.execute(text("INSERT INTO visit VALUES (1, 10.50, '2026-01-02', 'first'), (2, 3.25, '2026-01-03', NULL)"))
        conn.execute(text("CREATE TABLE lab (lab_id BIGINT)"))
        conn.execute(text("INSERT INTO lab VALUES (7)"))
    monkeypatch.setenv("INVENTED_DATABASE", f"sqlite:///{path}")
    return path


def read(location, tmp_path):
    con = duckdb.connect()
    return con, inputs.register(con, "invented", location, tmp_path / "work")


def test_a_named_table_is_one_part_with_its_rows_and_exact_numbers(database, tmp_path):
    con, parts = read("env:INVENTED_DATABASE#main.visit", tmp_path)

    assert [(p.name, p.location, p.format, p.scan) for p in parts] == [("visit", "$INVENTED_DATABASE#main.visit", "sqlite", "full")]
    assert con.execute("SELECT visit_id, CAST(amount AS VARCHAR), CAST(seen AS VARCHAR), note FROM visit ORDER BY 1").fetchall() == [
        (1, "10.50", "2026-01-02", "first"), (2, "3.25", "2026-01-03", None)]


def test_a_named_schema_gives_each_of_its_tables_and_nothing_else_is_read(database, tmp_path):
    con, parts = read("env:INVENTED_DATABASE#main", tmp_path)

    assert sorted(p.name for p in parts) == ["lab", "visit"]
    assert {row[0] for row in con.execute("SELECT table_name FROM duckdb_tables()").fetchall()} == {"lab", "visit"}


def test_a_database_input_names_its_schemas(database, tmp_path):
    with pytest.raises(SystemExit, match="name the schemas"):
        read("env:INVENTED_DATABASE", tmp_path)


def test_an_error_line_never_prints_the_address(tmp_path, monkeypatch):
    monkeypatch.setenv("INVENTED_DATABASE", "postgresql://invented_login:invented_password@127.0.0.1:1/invented")

    with pytest.raises(SystemExit) as stopped:
        read("env:INVENTED_DATABASE#public", tmp_path)

    assert "invented_password" not in str(stopped.value) and "invented_login" not in str(stopped.value)
    assert "INVENTED_DATABASE" in str(stopped.value)


def test_a_table_over_the_size_limit_is_not_read_and_reports_the_size_it_wrote(database, tmp_path):
    con = duckdb.connect()

    parts = inputs.register(con, "invented", "env:INVENTED_DATABASE#main.visit", tmp_path / "work", limit=20)

    (part,) = parts
    assert (part.name, part.not_read is not None, 0 < part.bytes < 200) == ("visit", True, True)
    assert "larger than the size limit" in part.not_read
