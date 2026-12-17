"""Once a load is done its extract cache and the source extract of each bundle go; the run documents and every other unit output stay."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_clean_removes_extracts_and_source_extracts_and_keeps_run_documents_and_receipts(tmp_path):
    (tmp_path / "extracts").mkdir()
    for number in range(3):
        (tmp_path / "extracts" / f"{number:064x}.json").write_text("{}")
    (tmp_path / "run-document.json").write_text("{}")
    unit = tmp_path / "load" / "some.source" / "mastering"
    bundle = unit / "2026-12-17T00" / "bundle-001-abc"
    (bundle / "manifest" / "read").mkdir(parents=True)
    (bundle / "manifest" / "read" / "extract.json").write_text("{}")
    (bundle / "manifest" / "merge.json").write_text("{}")
    (bundle / "manifest" / "land").mkdir()
    (bundle / "manifest" / "land" / "receipt.json").write_text("{}")

    done = subprocess.run(["bash", str(ROOT / "infra/load-pipeline/clean.sh")], env={"MANIFESTS": str(tmp_path), "PATH": "/usr/bin:/bin"},
                          capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    assert "removed 3 extract files and 1 source extracts" in done.stdout
    assert not list((tmp_path / "extracts").iterdir())
    assert not (bundle / "manifest" / "read").exists()
    assert (tmp_path / "run-document.json").exists()
    assert (bundle / "manifest" / "merge.json").exists() and (bundle / "manifest" / "land" / "receipt.json").exists()


def test_clean_refuses_a_folder_that_is_not_there(tmp_path):
    done = subprocess.run(["bash", str(ROOT / "infra/load-pipeline/clean.sh")], env={"MANIFESTS": str(tmp_path / "absent"), "PATH": "/usr/bin:/bin"},
                          capture_output=True, text=True)
    assert done.returncode == 2
