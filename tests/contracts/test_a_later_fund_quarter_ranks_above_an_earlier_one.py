"""Fund reports load by quarter whatever order they were captured in: a later quarter's value stands over an earlier one's."""
import json
from pathlib import Path

import load_jobs
import pytest

ROOT = Path(__file__).resolve().parents[2]
STATED = {"2026q1": 2026122115533700005, "2026q3": 2026122115535700000}  # what the two captured folders' delivery.json state


@pytest.mark.parametrize("source", ["sec.nport.fund", "sec.nport.registrant"])
def test_the_quarters_rank_in_their_own_order(tmp_path, monkeypatch, source):
    for quarter, revision in STATED.items():
        folder = tmp_path / f"sec.nport-datasets/quarterly-{quarter}"
        folder.mkdir(parents=True)
        (folder / "delivery.json").write_text(json.dumps({"revision": revision}))
        (folder / "receipts.jsonl").write_text("")
    monkeypatch.setattr(load_jobs, "CAPTURES", str(tmp_path))
    load = {"name": "invented", "source": source, "target": "mastering", "capture_run": "invented", "minutes": 1}
    found = load_jobs.resolve_input(load, ROOT / "arks/finance/sources")["deliveries"]
    ranked = sorted(found, key=lambda one: one.get("revision", 0))
    assert [one["delivery"][-6:] for one in ranked] == ["2026q1", "2026q2", "2026q3"]
