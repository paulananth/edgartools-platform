"""What a load gave up on is run again as soon as a load can start, and nothing starts when it gave up nothing."""
import os
import shutil
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "infra/load-pipeline/restart-failed.sh"


def restart(tmp_path, given_up: str, refusals: int):
    """The script beside a load.sh that refuses `refusals` times (exit 2) and then starts; docker answers `given_up`."""
    shutil.copy(SCRIPT, tmp_path / "restart-failed.sh")
    (tmp_path / "load.sh").write_text(
        f'echo "${{RUN:-new}} $*" >> "{tmp_path}/loads"\n[ "$(wc -l < "{tmp_path}/loads")" -gt {refusals} ] || exit 2\n')
    docker = tmp_path / "docker"
    docker.write_text(f"#!/bin/sh\necho '{given_up}'\n")
    docker.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "RESTART_POLL_SECONDS": "0", "RUN": "the-failed-run"}
    done = subprocess.run(["bash", str(tmp_path / "restart-failed.sh"), "the-failed-run"], env=env, capture_output=True,
                          text=True, timeout=30)
    loads = (tmp_path / "loads").read_text().splitlines() if (tmp_path / "loads").exists() else []
    return done.returncode, loads


def test_the_given_up_subpipelines_are_loaded_under_a_new_run_once_a_load_can_start(tmp_path):
    code, loads = restart(tmp_path, "facts-part-8 filing-part-1", refusals=2)
    assert code == 0
    assert loads == ["new facts-part-8 filing-part-1"] * 3


def test_nothing_starts_when_nothing_was_given_up(tmp_path):
    assert restart(tmp_path, "", refusals=0) == (0, [])
