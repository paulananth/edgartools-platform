"""A subpipeline the state file shows started and not finished, with no load of it among this machine's processes (it runs in
the pipeline's worker container, or between attempts), is named as not seen, never dropped from the count of running ones."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import load_jobs  # noqa: E402

from tests.support.patching import checked  # noqa: E402

SUBPIPELINES = [
    {"name": "letters", "source": "example", "target": "by_letter", "minutes": 60, "attempts": 3,
     "deliveries": [{"capture_run": "r1"}]},
    {"name": "numbers", "source": "example", "target": "by_number", "minutes": 60, "attempts": 3,
     "deliveries": [{"capture_run": "r2"}]},
]


def snapshot(tmp_path, monkeypatch, loading_now, text="12-21 17:00:00 ET load begins\n12-21 17:01:00 ET letters attempt 2 start\n"):
    state = tmp_path / "chain-run.log"
    state.write_text(text)
    checked(monkeypatch, load_jobs, "external_runs", lambda: loading_now)
    checked(monkeypatch, load_jobs, "process_use", lambda source, target, runs: ({}, 0.0))
    return load_jobs.status_snapshot(SUBPIPELINES, state, None, sample=1)


def test_a_started_load_this_machine_cannot_see_is_named(tmp_path, monkeypatch):
    found = snapshot(tmp_path, monkeypatch, {})

    assert found["running"] == []
    assert found["unseen"] == ["letters"]
    lines = load_jobs.status_lines(found)
    assert any(line.startswith("  letters: started") and "worker container" in line for line in lines)


def test_a_load_this_machine_sees_is_running_not_unseen(tmp_path, monkeypatch):
    found = snapshot(tmp_path, monkeypatch, {("example", "by_letter"): {"r1"}})

    assert [row["name"] for row in found["running"]] == ["letters"]
    assert found["unseen"] == []


def test_a_start_by_an_earlier_load_is_not_named(tmp_path, monkeypatch):
    found = snapshot(tmp_path, monkeypatch, {}, "12-20 09:00:00 ET load begins\n12-20 09:01:00 ET numbers attempt 1 start\n"
                                                "12-21 17:00:00 ET load begins\n12-21 17:01:00 ET letters attempt 2 start\n")

    assert found["unseen"] == ["letters"]
