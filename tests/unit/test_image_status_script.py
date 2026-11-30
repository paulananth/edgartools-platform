"""image-status.sh: built means in GHCR; ECR lagging is normal; a short commit is refused rather than reported as missing."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "infra/load-pipeline/image-status.sh"
COMMIT = "a" * 40
DOCKER = '#!/usr/bin/env bash\n[ -n "$GHCR" ] && [[ "$*" == *"loader-sha-$WANT"* ]]\n'
AWS = '#!/usr/bin/env bash\n[ -n "$ECR" ] && [[ "$*" == *"imageTag=loader-sha-$WANT"* ]]\n'


def run(tmp_path, *args, ghcr=False, ecr=False):
    (tmp_path / "bin").mkdir(exist_ok=True)
    for name, body in (("docker", DOCKER), ("aws", AWS)):
        shim = tmp_path / "bin" / name
        shim.write_text(body)
        shim.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "WANT": COMMIT,
           "GHCR": "1" if ghcr else "", "ECR": "1" if ecr else ""}
    return subprocess.run(["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=60)


@pytest.mark.parametrize("ghcr, ecr, code, words", [
    (True, False, 0, ["GHCR: built", "ECR: not copied"]),
    (True, True, 0, ["GHCR: built", "ECR: copied"]),
    (False, False, 1, ["GHCR: not built", "ECR: not copied"]),
])
def test_built_means_in_ghcr_and_ecr_behind_main_is_reported_not_failed(tmp_path, ghcr, ecr, code, words):
    done = run(tmp_path, COMMIT, ghcr=ghcr, ecr=ecr)
    assert done.returncode == code and all(word in done.stdout for word in words)


def test_a_short_commit_is_refused_not_reported_as_a_missing_image(tmp_path):
    done = run(tmp_path, COMMIT[:8], ghcr=True)
    assert done.returncode == 2 and "full 40-character" in done.stderr and "GHCR" not in done.stdout
