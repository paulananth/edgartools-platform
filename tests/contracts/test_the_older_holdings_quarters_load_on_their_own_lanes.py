"""Each quarter of holdings added after the first load is its own subpipeline, so the lanes take them together: a holding row is
keyed by its own filing, and no filing is in two quarters."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import load_jobs  # noqa: E402

OLDER = ["2024q4", "2025q1", "2025q2", "2025q3", "2025q4", "2026q1"]


def holdings(monkeypatch):
    monkeypatch.setattr(load_jobs, "captures", lambda: "captures")
    quarters = [f"sec.nport-datasets/quarterly-{q}" for q in [*OLDER, "2026q2", "2026q3"]]
    monkeypatch.setattr(load_jobs, "found", lambda captures, pattern: tuple(
        (folder, {"revision": 2026122115535700000 + place}) for place, folder in enumerate(quarters) if Path(folder).match(pattern)))
    chain = load_jobs.jobs_file(ROOT / "arks/finance/rules/load-jobs.finance.yaml")
    return {one["name"]: load_jobs.resolve_input({**(chain.get("defaults") or {}), "capture_run": f"run-{one['name']}", **one},
                                                 ROOT / "arks/finance/sources")
            for one in load_jobs.defined(chain) if one["source"] == "sec.nport.security" and one["target"] == "silver"}


def test_the_six_older_quarters_are_taken_together_and_every_quarter_is_loaded_once(monkeypatch):
    parts = holdings(monkeypatch)
    taken = {name: [d["delivery"] for d in s["deliveries"]] for name, s in parts.items()}
    assert sorted(q for deliveries in taken.values() for q in deliveries) == [*OLDER, "2026q2", "quarterly-2026q3"]
    older = [name for name, deliveries in taken.items() if set(deliveries) <= set(OLDER)]
    ready = load_jobs.ready(list(parts.values()), set(), set(), set(), 16, set())
    assert len(older) == 6 and set(older) <= set(ready)


def test_on_a_machine_of_5_9_gb_no_more_quarters_start_than_it_holds(monkeypatch, tmp_path):
    started = [name for name, part in holdings(monkeypatch).items()
               if load_jobs.admit(2, 0.5, tmp_path / "gate", free=lambda: 5.9, running=lambda: True, pressed=lambda: False,
                                  settle=60, peak_gb=float(part.get("peak_gb") or 0), wait=False)]
    assert len(started) == 3  # one quarter's load was measured at 1.62 GB
