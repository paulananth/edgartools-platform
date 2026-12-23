"""A load that succeeds leaves only the source files, the logs and the run documents, then publishes its status; one that
fails, and a prerequisite check, keep every file. The real load.sh, with the outside commands answered by stubs."""
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
STUBS = {
    "git": 'echo "0123456789abcdef refs/heads/main"',
    "sleep": ":",
    "caffeinate": ":",
    "docker": '''echo "docker $* bundles=$(find "$MANIFESTS_AT" -name "bundle-*" | wc -l | tr -d ' ')" >> "$CALLS"
case "$*" in
  *--lane-count*)
    if [[ "$*" == *"-e LOAD_LIMITS "* && "$*" == *"-v $LOGS:$LOGS"* ]]; then grep -oE '"lanes": [0-9]+' "$LOAD_LIMITS" | grep -oE '[0-9]+' || echo 1; else echo 1; fi ;;
  "image ls"*) echo old:loader-sha-1; echo new:loader-sha-2 ;;
  "image rm new:loader-sha-2") echo "in use" >&2; exit 1 ;;
  *--clean-stopped*) exit "$STOPPED" ;;
  *--catalog-status*) exit "$CATALOG" ;;
esac''',
    "aws": '''case "$*" in
  *describe-execution*) echo "{\\"status\\": \\"$ENDED\\"}" ;;
  *list-state-machines*) echo '{"stateMachines": [{"name": "edgartools-load", "stateMachineArn": "machine"}]}' ;;
  *list-executions*) echo '{"executions": []}' ;;
  *list-activities*) echo '{"activities": []}' ;;
  *create-activity*) echo '{"activityArn": "activity"}' ;;
  *start-execution*) echo '{"executionArn": "a:b"}' ;;
  *get-execution-history*) echo '{"events": []}' ;;
esac''',
}


def load(tmp_path: Path, *words: str, ended: str = "SUCCEEDED", catalog: int = 0, stopped: int = 0):
    stubs, manifests = tmp_path / "stubs", tmp_path / "manifests"
    stubs.mkdir()
    for name, body in STUBS.items():
        (stubs / name).write_text(f"#!/bin/bash\n{body}\n")
        (stubs / name).chmod(0o755)
    (tmp_path / "stores").mkdir()
    (tmp_path / "stores/worker.env").write_text(f"export BOOKKEEPING_MANIFEST_ROOT=file://{manifests}\n")
    bundle = manifests / "load/ward/mastering/run/bundle-001-a"
    bundle.mkdir(parents=True)
    (bundle / "facts.reading.json").write_text("{}")
    (manifests / "run-document.json").write_text("{}")
    env = {"PATH": f"{stubs}:{os.environ['PATH']}", "HOME": str(tmp_path), "CONFIG_HOME": str(tmp_path), "STORES": str(tmp_path / "stores"),
           "LOGS": str(tmp_path / "logs"), "CAPTURES": str(tmp_path), "RUN": "ward-1", "CALLS": str(tmp_path / "calls"),
           "MANIFESTS_AT": str(manifests), "ENDED": ended, "CATALOG": str(catalog), "STOPPED": str(stopped)}
    done = subprocess.run(["bash", str(ROOT / "infra/load-pipeline/load.sh"), *words], env=env, capture_output=True, text=True, timeout=60)
    assert (manifests / "run-document.json").exists()
    return done, bundle.exists(), (tmp_path / "calls").read_text().splitlines()


@pytest.mark.parametrize("catalog, stopped", [(0, 0), (1, 0), (0, 1)])
def test_a_load_that_succeeds_cleans_and_then_publishes_its_status(tmp_path, catalog, stopped):
    """The catalog can take long to answer, so the disk is freed first; a step that fails never holds back the next."""
    done, kept, calls = load(tmp_path, "ward", catalog=catalog, stopped=stopped)
    assert done.returncode == 0, done.stderr
    judged, = [call for call in calls if "--clean-stopped" in call]
    published, = [call for call in calls if "--catalog-status" in call]
    assert judged.endswith("bundles=1") and "--run ward-1" in published and published.endswith("bundles=0")
    assert not kept
    assert any("image rm old:loader-sha-1" in call for call in calls)


def test_a_load_that_fails_keeps_every_file_to_resume(tmp_path):
    done, kept, calls = load(tmp_path, "ward", ended="FAILED")
    assert done.returncode == 1 and kept and not any("--catalog-status" in call or "--clean-stopped" in call or "image rm" in call for call in calls)


def test_a_prerequisite_check_removes_nothing(tmp_path):
    done, kept, calls = load(tmp_path, "--prerequisites", "ward")
    assert done.returncode == 0 and kept and not any("image rm" in call for call in calls)


def test_a_load_starts_the_lanes_its_limits_state(tmp_path):
    """The container that counts the lanes sees the limits only when it is given them and the folder that holds them."""
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs/limits.json").write_text('{"lanes": 16}')
    done, _, _ = load(tmp_path, "ward")
    assert "16 lanes at once" in done.stdout, done.stdout + done.stderr


def test_stopped_bundles_are_not_judged_while_a_load_runs(monkeypatch, capsys):
    """A bundle being prepared has no run yet, so Bookkeeping cannot name it."""
    import sys

    monkeypatch.syspath_prepend(str(ROOT / "skills/data-operations/scripts"))
    import load_jobs

    from bezalel.rules import loading
    judged = []
    monkeypatch.setattr(loading, "release_stopped_of", lambda *given: judged.append(given) or (0, 0))
    monkeypatch.setattr(load_jobs, "load_running", lambda: True)
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--clean-stopped"])

    assert load_jobs.main() == 1
    assert judged == [] and "a load is running" in capsys.readouterr().err
