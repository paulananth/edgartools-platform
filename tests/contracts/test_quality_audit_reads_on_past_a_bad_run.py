"""One run that cannot be read never loses the data quality report. Invented."""
from types import SimpleNamespace

from bezalel import database_connections
from bezalel.bookkeeping.clean import cli as bookkeeping_cli, quality as evidence
from bezalel.rules import cli
from bezalel.silver_writer import database
from tests.support.patching import checked


def test_an_unreadable_run_is_counted_and_the_rest_is_reported(monkeypatch, capsys):
    steps = [{"operation": "silver.land", "input": {"keys": {"silver": "invented"}}},
             {"operation": "silver.derive", "input": {"keys": {"silver": "built"}}}]
    checked(monkeypatch, bookkeeping_cli, "configured_bookkeeping",
            lambda: SimpleNamespace(_frozen=lambda run, block=True: (None, {"steps": steps}), close=lambda: None))

    def kept(bookkeeping, run):
        if run == "bad":
            raise OSError("invented")
        return {"run_id": run, "results": []}

    checked(monkeypatch, evidence, "kept", kept)
    checked(monkeypatch, database_connections, "store_engine", lambda name: SimpleNamespace(dispose=lambda: None))
    checked(monkeypatch, database, "filled", lambda engine, names, seconds=60: iter(()))
    assert cli._quality_audit(SimpleNamespace(bookkeeping_run=["good", "bad"])) == 1
    out = capsys.readouterr().out
    assert "1 of 2 runs read; 1 kept no check result; 0 units with no evidence; 1 runs unreadable (OSError)" in out
    assert "invented\tvalidity\tnot measured" in out and "built\tvalidity\tresults not kept" in out
