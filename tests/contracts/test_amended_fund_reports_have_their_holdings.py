"""The holdings load takes every quarter's file held: each quarter's own reports, and the reports a later quarter's file
amends, so no fund's latest report is left with no holdings and quarters can be compared."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import load_jobs  # noqa: E402

SOURCES = ROOT / "arks" / "finance" / "sources"
FIRST = "sec.nport-datasets/2026q2"
EARLIER = {f"sec.nport-datasets/quarterly-{quarter}" for quarter in ("2024q4", "2025q1", "2025q2", "2025q3", "2025q4", "2026q1")}
LATER = {"sec.nport-datasets/quarterly-2026q3", "sec.nport-datasets/quarterly-2026q4"}  # the second is a quarter not yet captured
AGAIN = {"sec.nport-datasets/quarterly-2026q2"}  # the first quarter captured a second time: not loaded twice


def loaded(source, monkeypatch):
    monkeypatch.setattr(load_jobs, "captures", lambda: "captures")
    monkeypatch.setattr(load_jobs, "found", lambda captures, pattern: tuple(
        (folder, {"revision": 1}) for folder in sorted(EARLIER | LATER | AGAIN) if Path(folder).match(pattern)))
    step = {"name": source, "source": source, "capture_run": "run", "minutes": 1}
    return {one["capture"] for one in load_jobs.resolve_input(step, SOURCES)["deliveries"]}


def test_holdings_are_loaded_for_every_quarter_held_each_once(monkeypatch):
    assert {FIRST, *EARLIER, *LATER} <= loaded("sec.nport.fund", monkeypatch)  # the reports, amendments among them
    assert loaded("sec.nport.security", monkeypatch) == {FIRST, *EARLIER, *LATER}  # their holdings


def test_no_older_quarter_of_holdings_ranks_above_a_newer_one(monkeypatch):
    # The ranks the captured quarters state: each later than the one before, all from one day of capture.
    stated = {"2024q4": 2026122115522700000, "2025q1": 2026122115523500001, "2025q2": 2026122115524500002,
              "2025q3": 2026122115525700003, "2025q4": 2026122115532300004, "2026q1": 2026122115533700005,
              "2026q3": 2026122115535700000}
    ranks = {f"sec.nport-datasets/quarterly-{quarter}": rank for quarter, rank in stated.items()}
    monkeypatch.setattr(load_jobs, "captures", lambda: "captures")
    monkeypatch.setattr(load_jobs, "found", lambda captures, pattern: tuple(
        (folder, {"revision": rank}) for folder, rank in sorted(ranks.items()) if Path(folder).match(pattern)))
    step = {"name": "holdings", "source": "sec.nport.security", "capture_run": "run", "minutes": 1}
    assert load_jobs.out_of_order([load_jobs.resolve_input(step, SOURCES)]) == []
