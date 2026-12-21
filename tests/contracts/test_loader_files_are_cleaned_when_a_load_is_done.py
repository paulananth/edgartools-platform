"""Once a load is done the extract cache and each verified bundle's files go, but for its check counts; a stopped run's bundle and the
run documents stay."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_clean_removes_extracts_and_bundles_and_keeps_run_documents(tmp_path):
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
    (bundle / "manifest" / "quality.json").write_text("{}")

    done = subprocess.run(["bash", str(ROOT / "infra/load-pipeline/clean.sh")], env={"MANIFESTS": str(tmp_path), "PATH": "/usr/bin:/bin"},
                          capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    assert "removed 3 extract files, the files of 1 bundles" in done.stdout
    assert not list((tmp_path / "extracts").iterdir())
    assert [path.relative_to(bundle).as_posix() for path in bundle.rglob("*") if path.is_file()] == ["manifest/quality.json"]
    assert (tmp_path / "run-document.json").exists()


def test_clean_keeps_the_bundle_of_a_run_that_stopped(tmp_path):
    runs = tmp_path / "load" / "some.source" / "mastering" / "2026-12-17T00"
    stopped, verified, never_submitted = runs / "bundle-001-abc", runs / "bundle-002-def", runs / "bundle-003-ghi"
    never_submitted.mkdir(parents=True)
    (never_submitted / "documents.json").write_text("[]")  # it stopped while it was prepared: no run can read it
    for bundle in (stopped, verified):
        (bundle / "manifest").mkdir(parents=True)
        (bundle / "manifest" / "merge.json").write_text("{}")
    (stopped / "documents.json").write_text("[]")  # the loader removes it once the bundle's run is verified

    done = subprocess.run(["bash", str(ROOT / "infra/load-pipeline/clean.sh")], env={"MANIFESTS": str(tmp_path), "PATH": "/usr/bin:/bin"},
                          capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    assert (stopped / "manifest" / "merge.json").exists()
    assert not verified.exists() and not never_submitted.exists()


def test_clean_refuses_a_folder_that_is_not_there(tmp_path):
    done = subprocess.run(["bash", str(ROOT / "infra/load-pipeline/clean.sh")], env={"MANIFESTS": str(tmp_path / "absent"), "PATH": "/usr/bin:/bin"},
                          capture_output=True, text=True)
    assert done.returncode == 2
