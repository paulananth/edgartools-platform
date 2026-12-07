"""The captured-file skill entry point either proves completion or fails closed."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pytest
import yaml


SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "data-profiling" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import profile_dataset  # noqa: E402
from tests.support.patching import checked  # noqa: E402


@pytest.fixture
def task(tmp_path):
    captures = tmp_path / "captures"
    captures.mkdir()
    capture = captures / "events.csv"
    capture.write_text("key,amount\n001,12\n002,29\n003,5\n", encoding="utf-8")
    # The workstation's pytest temp tree can be inside a Git checkout.
    with TemporaryDirectory(prefix="profiling-gate-", dir="/tmp") as private:
        yield {
            "version": 1, "task_id": "discover-events", "name": "Events",
            "capture_root": str(captures), "private_root": private, "output": "discovery",
            "inputs": {"events": {"path": capture.name, "sha256": hashlib.sha256(capture.read_bytes()).hexdigest()}},
            "settings": {"limit_gb": 5, "sample": 20, "seed": 0, "kinds": []},
        }


def save_task(task, tmp_path):
    path = tmp_path / "task.json"
    path.write_text(json.dumps(task), encoding="utf-8")
    return path


def cli(task, tmp_path, *flags):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "profile_dataset.py"), "--task", str(save_task(task, tmp_path)), *flags],
        cwd=SCRIPTS, capture_output=True, text=True, timeout=20,
    )


def output(task):
    return Path(task["private_root"]) / task["output"]


@pytest.fixture
def completed(task, tmp_path):
    status = cli(task, tmp_path)
    assert status.returncode == 0, status.stderr
    receipt = tmp_path / "caller-retained.json"
    receipt.write_text(status.stdout, encoding="utf-8")
    return receipt


def test_success_receipt_binds_all_outputs_and_actual_measured_rows(task, completed):
    receipt = json.loads(completed.read_bytes())
    assert receipt["status"] == "executed"
    out = output(task)
    assert receipt["artifacts"] == {
        name: hashlib.sha256((out / name).read_bytes()).hexdigest()
        for name in ("findings.yaml", "REPORT.md", "fingerprints.json", "invalid_rows.jsonl")
    }
    findings = yaml.safe_load((out / "findings.yaml").read_bytes())
    assert receipt["scope"]["profiled_with"] == findings["dataset"]["profiled_with"]
    assert findings["dataset"]["inputs"][0]["rows"] == 3
    amount = next(c for c in findings["parts"][0]["columns"] if c["name"] == "amount")
    assert amount["distinct"] == 3


def test_reuse_verifies_evidence_without_running_the_profiler(task, tmp_path, completed, monkeypatch, capsys):
    def no_rescan(sources, name, limit=profile_dataset.inputs.DEFAULT_LIMIT, sample=profile_dataset.inputs.SAMPLE_RECORDS,
                  seed=0, kinds=(), work=None, known=()):
        pytest.fail("a matching receipt must not reprofile the capture")

    checked(monkeypatch, profile_dataset.run, "profile_inputs", no_rescan)
    old = json.loads(completed.read_bytes())
    assert profile_dataset.main(["--task", str(save_task(task, tmp_path)), "--reuse", str(completed)]) == 0
    new = json.loads(capsys.readouterr().out)
    assert new["status"] == "reused_verified" and new["attempt"] != old["attempt"]
    assert (new["scope"], new["artifacts"]) == (old["scope"], old["artifacts"])


@pytest.mark.parametrize("change, message", [
    ("task", "receipt does not match"), ("settings", "receipt does not match"),
    ("capture", "capture sha256 differs"), ("edited", "artifacts differ"),
    ("missing", "missing or linked"), ("symlink", "missing or linked"),
])
def test_reuse_refuses_stale_or_altered_evidence(task, tmp_path, completed, change, message):
    out = output(task)
    if change == "task":
        task["task_id"] = "another-task"
    elif change == "settings":
        task["settings"]["seed"] = 8
    elif change == "capture":
        (Path(task["capture_root"]) / "events.csv").write_text("key,amount\n013,19\n", encoding="utf-8")
    elif change == "edited":
        (out / "invalid_rows.jsonl").write_text("malformed evidence\n", encoding="utf-8")
    elif change == "missing":
        (out / "REPORT.md").unlink()
    else:
        report = out / "REPORT.md"
        stored = report.rename(out.parent / "held-report")
        report.symlink_to(stored)
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    failed = cli(task, tmp_path, "--reuse", str(completed))
    assert failed.returncode != 0 and not failed.stdout and message in failed.stderr
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before


def test_existing_approved_output_is_preserved(task, tmp_path, completed):
    out = output(task)
    result = subprocess.run([
        sys.executable, str(SCRIPTS / "profile_data.py"), "approve", "--findings", str(out / "findings.yaml"),
        "--by", "operator", "--words", "approved as shown",
    ], capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    for flags, message in [((), "output already exists"), (("--reuse", str(completed)), "artifacts differ")]:
        failed = cli(task, tmp_path, *flags)
        assert failed.returncode != 0 and not failed.stdout and message in failed.stderr
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before


@pytest.mark.parametrize("change, message", [
    ("escape", "invalid capture path"), ("symlink", "inside capture_root"),
    ("database", "supported local file"), ("provider", "invalid capture path"),
    ("duplicate", "same capture"), ("public", "output directories must be private"),
    ("repository", "outside a repository"), ("override", "unrecognized arguments"),
])
def test_invalid_scope_does_not_write_findings(task, tmp_path, change, message):
    capture = Path(task["capture_root"]) / "events.csv"
    spec = task["inputs"]["events"]
    flags = ()
    if change == "escape":
        spec["path"] = "../events.csv"
    elif change == "symlink":
        moved = capture.rename(tmp_path / "events.csv")
        capture.symlink_to(moved)
    elif change == "database":
        spec["path"] = capture.rename(capture.with_suffix(".db")).name
    elif change == "provider":
        spec["path"] = "env:MY_DATABASE"
    elif change == "duplicate":
        task["inputs"]["another"] = dict(spec)
    elif change == "public":
        Path(task["private_root"]).chmod(0o755)
    elif change == "repository":
        (Path(task["private_root"]) / ".git").mkdir()
    else:
        flags = ("--again",)
    failed = cli(task, tmp_path, *flags)
    assert failed.returncode != 0 and not failed.stdout and message in failed.stderr
    assert not output(task).exists()


def test_archive_is_bound_to_its_capture_and_all_supported_members(task, tmp_path):
    archive = Path(task["capture_root"]) / "delivery.zip"
    with ZipFile(archive, "w") as records:
        records.writestr("one.csv", "key,amount\na,12\nb,29\n")
        records.writestr("README.md", "Synthetic delivery")
    spec = {"path": archive.name, "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}
    task["inputs"]["archive"] = spec
    result = cli(task, tmp_path)
    assert result.returncode == 0, result.stderr
    findings = yaml.safe_load((output(task) / "findings.yaml").read_bytes())
    assert {item["rows"] for item in findings["dataset"]["inputs"]} == {2, 3}
    with ZipFile(archive, "a") as records:
        records.writestr("bad.csv", b"bad\x00bytes")
    spec["sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
    task["output"] = "partial"
    failed = cli(task, tmp_path)
    assert failed.returncode != 0 and not failed.stdout and "not every registered capture" in failed.stderr
    assert not output(task).exists()


@pytest.mark.parametrize("damage", ["missing", "malformed"])
def test_run_does_not_emit_a_receipt_if_write_left_incomplete_evidence(task, tmp_path, monkeypatch, capsys, damage):
    write_report = profile_dataset.report.write

    def incomplete_write(findings, out):
        data, report = write_report(findings, out)
        if damage == "missing":
            report.unlink()
        else:
            data.write_text("not a findings document", encoding="utf-8")
        return data, report

    checked(monkeypatch, profile_dataset.report, "write", incomplete_write)
    with pytest.raises(SystemExit) as failed:
        profile_dataset.main(["--task", str(save_task(task, tmp_path))])
    assert failed.value.code != 0 and not capsys.readouterr().out
