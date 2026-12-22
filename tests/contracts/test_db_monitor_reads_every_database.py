"""Statements and table churn are kept for each database: without a name the monitor reads every database, so a reading
is never of an empty one taken for the store's. Invented names only."""

import importlib.util
from pathlib import Path

import psycopg2
import pytest

from tests.support.patching import checked

SCRIPT = Path(__file__).parents[2] / "skills" / "database-monitoring" / "scripts" / "db_monitor.py"


class Cursor:
    def __enter__(self): return self
    def __exit__(self, *_): return False
    def execute(self, *_): pass
    def fetchall(self): return [("orders",), ("stock",)]


class Connection:
    def __init__(self, database): self.database = database
    def cursor(self): return Cursor()
    def close(self): pass


@pytest.fixture
def monitor(monkeypatch):
    spec = importlib.util.spec_from_file_location("db_monitor", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    checked(monkeypatch, module, "connect", lambda database=None: Connection(database))
    checked(monkeypatch, module, "rows", lambda conn, name, **_: [{"read_from": conn.database}])
    return module


@pytest.mark.parametrize("reading", ["statements", "tables"])
@pytest.mark.parametrize("asked, read", [([], ["orders", "stock"]), (["--database", "stock"], ["stock"])])
def test_a_reading_kept_for_each_database_covers_every_one_or_the_one_asked_for(monitor, capsys, reading, asked, read):
    assert monitor.main([reading, *asked]) == 0
    found = [line.split("read_from=")[1] for line in capsys.readouterr().out.splitlines() if "read_from=" in line]
    assert found == read


def test_a_database_that_cannot_be_read_is_named_and_the_others_are_read(monitor, monkeypatch, capsys):
    def rows(conn, name, **_):
        if conn.database == "orders":
            raise psycopg2.errors.UndefinedTable("an invented address")
        return [{"read_from": conn.database}]
    checked(monkeypatch, monitor, "rows", rows)
    assert monitor.main(["statements"]) == 0
    shown = capsys.readouterr()
    assert "read_from=stock" in shown.out
    assert ("orders" in shown.err, "invented address" in shown.err) == (True, False)
