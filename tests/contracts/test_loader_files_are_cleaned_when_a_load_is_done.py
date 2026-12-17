"""Once a load is done its extract cache and left-over bundle folders go; the run documents and the receipts stay."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_clean_removes_extracts_and_bundles_and_keeps_run_documents_and_receipts(tmp_path):
    (tmp_path / "extracts").mkdir()
    for number in range(3):
        (tmp_path / "extracts" / f"{number:064x}.json").write_text("{}")
    (tmp_path / "run-document.json").write_text("{}")
    unit = tmp_path / "load" / "some.source" / "mastering"
    (unit / "bundle-001-abc" / "manifest").mkdir(parents=True)
    (unit / "bundle-001-abc" / "documents.json").write_text("[]")
    (unit / "receipts.json").write_text("{}")

    done = subprocess.run(["bash", str(ROOT / "infra/load-pipeline/clean.sh")], env={"MANIFESTS": str(tmp_path), "PATH": "/usr/bin:/bin"},
                          capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    assert "removed 3 extract files and 1 bundle folders" in done.stdout
    assert not list((tmp_path / "extracts").iterdir())
    assert not (unit / "bundle-001-abc").exists()
    assert (tmp_path / "run-document.json").exists() and (unit / "receipts.json").exists()


def test_clean_refuses_a_folder_that_is_not_there(tmp_path):
    done = subprocess.run(["bash", str(ROOT / "infra/load-pipeline/clean.sh")], env={"MANIFESTS": str(tmp_path / "absent"), "PATH": "/usr/bin:/bin"},
                          capture_output=True, text=True)
    assert done.returncode == 2
