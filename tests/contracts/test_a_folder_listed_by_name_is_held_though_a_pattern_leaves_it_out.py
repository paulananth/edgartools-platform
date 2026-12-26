"""A period is held when some input loads its folder. A pattern that leaves a folder out because another input lists it by name
does not make its period missing."""

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import capture_coverage  # noqa: E402


def missing(tmp_path, inputs):
    source = tmp_path / "sources" / "ward"
    source.mkdir(parents=True)
    (source / "capture.yaml").write_text('folder: stays\ncoverage: {folders: "*q[1-4]", every: quarter, first: 2025q1, due_days: 0}\n')
    (source / "inputs.yaml").write_text(inputs)
    for name in ("part-2025q1", "part-2025q2"):
        folder = tmp_path / "captures" / "stays" / name
        folder.mkdir(parents=True)
        (folder / "receipts.jsonl").write_text("")
    now = datetime(2025, 7, 15, tzinfo=timezone.utc)
    return [one["period"] for one in capture_coverage.missing(tmp_path / "captures", capture_coverage.families(tmp_path / "sources"), now)]


def test_a_folder_listed_by_name_and_left_out_by_the_pattern_is_held(tmp_path):
    assert missing(tmp_path, """inputs:
  first: {folder: stays/part-2025q1}
  later: {folders: "stays/*q[1-4]", except: [part-2025q1]}
""") == []


def test_a_folder_no_input_loads_is_still_missing(tmp_path):
    assert missing(tmp_path, """inputs:
  later: {folders: "stays/*q[1-4]", except: [part-2025q1]}
""") == ["2025q1"]
