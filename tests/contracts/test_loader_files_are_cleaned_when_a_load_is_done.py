"""Once a load is done the extract cache, the preparation readings and each verified bundle's files go, but for its check counts; a stopped run's bundle and the
run documents stay."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def clean(tmp_path, manifests):
    """The real clean.sh, with Docker and AWS answered by stubs: it removes images, and a test never touches this machine's."""
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    for name in ("docker", "aws"):
        (stubs / name).write_text("#!/bin/sh\nexit 1\n")
        (stubs / name).chmod(0o755)
    return subprocess.run(["bash", str(ROOT / "infra/load-pipeline/clean.sh")], cwd=tmp_path, capture_output=True, text=True,
                          env={"MANIFESTS": str(manifests), "PATH": f"{stubs}:{os.environ['PATH']}"})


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
    (bundle / "manifest" / "quality-run-1.json").write_text("{}")

    done = clean(tmp_path, tmp_path)

    assert done.returncode == 0, done.stderr
    assert "removed 3 extract files, 0 preparation readings, the files of 1 bundles" in done.stdout
    assert not list((tmp_path / "extracts").iterdir())
    assert [path.relative_to(bundle).as_posix() for path in bundle.rglob("*") if path.is_file()] == ["manifest/quality-run-1.json"]
    assert (tmp_path / "run-document.json").exists()


def test_clean_keeps_the_bundle_of_a_run_that_stopped(tmp_path):
    runs = tmp_path / "load" / "some.source" / "mastering" / "2026-12-17T00"
    stopped, verified, never_submitted = runs / "bundle-001-abc", runs / "bundle-002-def", runs / "bundle-003-ghi"
    never_submitted.mkdir(parents=True)
    (never_submitted / "documents.json").write_text("[]")  # it stopped while it was prepared: no run can read it
    for bundle in (stopped, verified):
        (bundle / "manifest").mkdir(parents=True)
        (bundle / "manifest" / "merge.json").write_text("{}")
    (stopped / "documents.json").write_text("[]")  # the load's last step removes it once no run needs it

    done = clean(tmp_path, tmp_path)

    assert done.returncode == 0, done.stderr
    assert (stopped / "manifest" / "merge.json").exists()
    assert not verified.exists() and not never_submitted.exists()


def test_clean_refuses_a_folder_that_is_not_there(tmp_path):
    done = clean(tmp_path, tmp_path / "absent")
    assert done.returncode == 2


def test_a_folder_name_holding_line_breaks_never_sends_the_clean_outside_the_manifest_folder(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "mine.txt").write_text("keep")
    manifests = tmp_path / "manifests"
    (manifests / f"load/x\n{outside}\n/bundle-001").mkdir(parents=True)

    done = clean(tmp_path, manifests)

    assert done.returncode == 0, done.stderr
    assert (outside / "mine.txt").exists()


def test_clean_removes_preparation_readings_and_keeps_the_cached_answer(tmp_path):
    preparation = tmp_path / "load" / "some.source" / "mastering" / "preparation" / "0"
    (preparation / "key.reading.json.parts").mkdir(parents=True)
    (preparation / "key.reading.json.parts" / "part.json").write_text("{}")
    (preparation / "key.reading.json").write_text("{}")
    (preparation / "other.reading.json.parts").mkdir()  # its reading is already gone
    (preparation / "other.reading.json.parts" / "part.json").write_text("{}")
    (preparation / "key.json").write_text("{}")      # the cached answer's pointer: a later load reads it
    (preparation / "answer.json").write_text("{}")   # and the answer it points to
    stopped = tmp_path / "load" / "some.source" / "mastering" / "2026-12-17T00" / "bundle-001-abc"
    (stopped / "manifest").mkdir(parents=True)
    (stopped / "documents.json").write_text("[]")
    (stopped / "manifest" / "merge.json").write_text("{}")
    (stopped / "manifest" / "unit.reading.json").write_text("{}")

    done = clean(tmp_path, tmp_path)

    assert done.returncode == 0, done.stderr
    assert "1 preparation readings" in done.stdout
    assert sorted(path.name for path in preparation.iterdir()) == ["answer.json", "key.json"]
    assert (stopped / "manifest" / "unit.reading.json").exists()
