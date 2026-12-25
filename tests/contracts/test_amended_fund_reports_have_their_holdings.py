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


def deliveries(source, monkeypatch):
    monkeypatch.setattr(load_jobs, "captures", lambda: "captures")
    monkeypatch.setattr(load_jobs, "found", lambda captures, pattern: tuple(
        (folder, {"revision": 2026122115535700000 + place}) for place, folder in enumerate(sorted(EARLIER | LATER | AGAIN))
        if Path(folder).match(pattern)))
    step = {"name": source, "source": source, "capture_run": "run", "minutes": 1}
    return load_jobs.resolve_input(step, SOURCES)


def test_holdings_are_loaded_for_every_quarter_held_each_once(monkeypatch):
    assert {FIRST, *EARLIER, *LATER} <= loaded("sec.nport.fund", monkeypatch)  # the reports, amendments among them
    taken = [one["capture"] for one in deliveries("sec.nport.security", monkeypatch)["deliveries"]]
    assert sorted(taken) == sorted([FIRST, *EARLIER, *LATER])  # their holdings


def test_an_older_quarter_never_stands_over_the_securities_the_store_holds(monkeypatch):
    # The store holds the April to June securities at 739798, and a normal load never ranks them again: each older
    # quarter ranks below that, each above the one before it, and is listed first so a forced load keeps the order.
    held = deliveries("sec.nport.security", monkeypatch)
    ranks = {one["capture"]: one["revision"] for one in held["deliveries"]}
    older = [ranks[folder] for folder in sorted(EARLIER)]
    assert ranks[FIRST] == 739798 and older == sorted(set(older)) and older[-1] < 739798
    assert [one["capture"] for one in held["deliveries"]][:7] == [*sorted(EARLIER), FIRST]
    assert load_jobs.out_of_order([held]) == []
