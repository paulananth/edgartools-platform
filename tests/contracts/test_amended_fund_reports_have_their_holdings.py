"""A fund report amended in a later quarter arrives in that quarter's file. The holdings load takes that file too, so the
amended report has holdings and is never a fund's latest report with none."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import load_jobs  # noqa: E402

SOURCES = ROOT / "arks" / "finance" / "sources"
FIRST = "sec.nport-datasets/2026q2"
LATER = {"sec.nport-datasets/quarterly-2026q3", "sec.nport-datasets/quarterly-2026q4"}  # the second is a quarter not yet captured

# Filed before the first quarter held, and that quarter captured a second time: not loaded as holdings.
NOT_AGAIN = {f"sec.nport-datasets/quarterly-{quarter}" for quarter in ("2024q4", "2025q1", "2025q2", "2025q3", "2025q4", "2026q1", "2026q2")}


def loaded(source, monkeypatch):
    monkeypatch.setattr(load_jobs, "captures", lambda: "captures")
    monkeypatch.setattr(load_jobs, "found", lambda captures, pattern: tuple(
        (folder, {"revision": 1}) for folder in sorted(LATER | NOT_AGAIN) if Path(folder).match(pattern)))
    step = {"name": source, "source": source, "capture_run": "run", "minutes": 1}
    return {one["capture"] for one in load_jobs.resolve_input(step, SOURCES)["deliveries"]}


def test_holdings_are_loaded_for_the_later_delivery_that_amends_a_report(monkeypatch):
    assert {FIRST, *LATER} <= loaded("sec.nport.fund", monkeypatch)  # the reports, amendments among them
    assert loaded("sec.nport.security", monkeypatch) == {FIRST, *LATER}  # their holdings, each quarter once
