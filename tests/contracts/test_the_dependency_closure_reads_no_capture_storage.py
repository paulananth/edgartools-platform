"""`load_jobs.py --closure` is a configuration check: it names the subpipelines a load needs from the load jobs file alone, so it
works without capture storage (a folder or an s3:// prefix) and sends it no request."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))


def test_the_closure_of_a_subpipeline_with_a_folder_pattern_touches_no_capture_storage(monkeypatch, capsys):
    import capture_folders
    import load_jobs

    def refused(*args, **kwargs):
        raise AssertionError("the closure asked the capture storage")

    for read in ("complete", "delivery", "listed", "located"):
        monkeypatch.setattr(capture_folders, read, refused)
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--closure", "--subpipelines", "gleif-companies"])
    assert load_jobs.main() == 0
    steps = json.loads(capsys.readouterr().out)["steps"]
    assert steps[-1] == "gleif-companies"
