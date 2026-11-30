"""publish_image.py copies the CI-built image to ECR only for a main commit with a green CI that CI built, reads the tag back, and records who ran it."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "skills/aws-snowflake-operations/scripts/publish_image.py"
COMMIT = "b" * 40
AWS = """#!/usr/bin/env bash
case "$*" in
  *"get-caller-identity"*"Account"*) echo 690839588395 ;;
  *"get-caller-identity"*"Arn"*) echo arn:aws:iam::690839588395:user/tester ;;
  *"get-login-password"*) echo secret-token ;;
  *"describe-images"*) [ -e "$STATE/in_ecr" ] ;;
esac
"""
GH = """#!/usr/bin/env bash
case "$*" in
  *compare*) echo "$COMPARE" ;;
  *"run list"*) echo "$GREEN" ;;
esac
"""
DOCKER = """#!/usr/bin/env bash
echo "$* | stdin=$([ "$1" = login ] && cat)" >> "$STATE/docker.txt"
case "$1" in
  manifest) [ -n "$BUILT" ] ;;
  push) [ -n "$PUSH_LOSES" ] || touch "$STATE/in_ecr" ;;
esac
"""


def run(tmp_path, commit=COMMIT, *, compare="identical", green="1", built="1", in_ecr=False, push_loses=""):
    state = tmp_path / "state"
    (tmp_path / "bin").mkdir(exist_ok=True)
    state.mkdir(exist_ok=True)
    for name, body in (("aws", AWS), ("gh", GH), ("docker", DOCKER)):
        shim = tmp_path / "bin" / name
        shim.write_text(body)
        shim.chmod(0o755)
    if in_ecr:
        (state / "in_ecr").write_text("")
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "HOME": str(tmp_path), "STATE": str(state),
           "COMPARE": compare, "GREEN": green, "BUILT": built, "PUSH_LOSES": push_loses}
    done = subprocess.run([sys.executable, str(SCRIPT), commit], env=env, capture_output=True, text=True, timeout=60)
    docker = (state / "docker.txt").read_text() if (state / "docker.txt").exists() else ""
    log = tmp_path / ".local/share/edgartools/image-publish.log"
    return done, docker, log


def test_it_publishes_the_ci_built_image_reads_it_back_and_records_who_and_when(tmp_path):
    done, docker, log = run(tmp_path)
    assert done.returncode == 0, done.stderr
    assert f"pull -q --platform linux/arm64 ghcr.io/paulananth/edgartools-platform:loader-sha-{COMMIT}" in docker
    assert "stdin=secret-token" in docker and "push -q" in docker and "logout" in docker
    assert "published:" in done.stdout
    assert "arn:aws:iam::690839588395:user/tester" in log.read_text() and COMMIT in log.read_text()


def test_an_image_already_in_ecr_is_left_alone(tmp_path):
    done, docker, log = run(tmp_path, in_ecr=True)
    assert done.returncode == 0 and "already published" in done.stdout
    assert docker == "" and not log.exists()


@pytest.mark.parametrize("kwargs, words", [
    ({"commit": "abc123"}, "full 40-character"),
    ({"compare": "ahead"}, "not on main"),
    ({"green": "0"}, "CI has not passed"),
    ({"built": ""}, "CI has not built"),
])
def test_it_refuses_a_commit_that_is_short_off_main_without_a_green_ci_or_not_built_by_ci(tmp_path, kwargs, words):
    done, docker, log = run(tmp_path, **kwargs)
    assert done.returncode != 0 and words in done.stderr
    assert "push" not in docker and not log.exists()


def test_a_push_that_leaves_no_tag_in_ecr_is_a_failure_not_a_record(tmp_path):
    done, docker, log = run(tmp_path, push_loses="1")
    assert done.returncode != 0 and "not in ECR after the push" in done.stderr
    assert "published:" not in done.stdout and not log.exists()
