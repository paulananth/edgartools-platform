"""cleanup-ecr-images.sh --apply: it never deletes while a load runs, keeps every tagged image, and records who ran it and when."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "infra/scripts/cleanup-ecr-images.sh"
SHIM = """#!/usr/bin/env bash
echo "$*" >> "$CALLS"
case "$*" in
  *"sts get-caller-identity"*"--query Account"*) echo 111111111111 ;;
  *"sts get-caller-identity"*"--query Arn"*) echo arn:aws:iam::111111111111:user/tester ;;
  *"ecs list-task-definition-families"*) echo '[]' ;;
  *"ecs list-tasks"*) [ -z "$TASKS_UNREADABLE" ] || exit 1; echo "$TASKS" ;;
  *"stepfunctions list-executions"*) echo "$EXECUTIONS" ;;
  *"ecr describe-images"*) echo "$IMAGES" ;;
esac
"""
IMAGES = [
    {"digest": "sha256:tagged", "tags": ["loader-sha-newest"], "pushed": "2026-11-29T10:00:00Z", "size": 1_000_000},
    {"digest": "sha256:orphan", "tags": None, "pushed": "2026-11-20T10:00:00Z", "size": 2_000_000},
]


def run(tmp_path, *, tasks="0", executions="0", unreadable=False, args=("--env", "prod", "--apply")):
    (tmp_path / "bin").mkdir(exist_ok=True)
    shim = tmp_path / "bin/aws"
    shim.write_text(SHIM)
    shim.chmod(0o755)
    calls = tmp_path / "calls.txt"
    calls.write_text("")
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "HOME": str(tmp_path), "CALLS": str(calls),
           "TASKS": tasks, "EXECUTIONS": executions, "IMAGES": json.dumps(IMAGES), "TASKS_UNREADABLE": "1" if unreadable else "",
           "AWS_PROFILE": ""}
    done = subprocess.run(["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=120)
    return done, calls.read_text(), tmp_path / ".local/share/edgartools/ecr-cleanup.log"


@pytest.mark.parametrize("kwargs", [{"tasks": "1"}, {"executions": "1"}, {"unreadable": True}])
def test_apply_refuses_while_a_load_runs_or_when_that_cannot_be_read_and_deletes_nothing(tmp_path, kwargs):
    done, calls, log = run(tmp_path, **kwargs)
    assert done.returncode == 1
    assert "refusing --apply" in done.stderr
    assert "batch-delete-image" not in calls and not log.exists()


def test_apply_deletes_only_the_untagged_image_and_records_who_and_when(tmp_path):
    done, calls, log = run(tmp_path)
    assert done.returncode == 0, done.stderr
    delete = [line for line in calls.splitlines() if "batch-delete-image" in line]
    assert len(delete) == 1 and "imageDigest=sha256:orphan" in delete[0] and "sha256:tagged" not in delete[0]
    assert "arn:aws:iam::111111111111:user/tester" in log.read_text() and " ET " in log.read_text()


def test_a_dry_run_reads_nothing_about_loads_and_records_nothing(tmp_path):
    done, calls, log = run(tmp_path, tasks="1", args=("--env", "prod"))
    assert done.returncode == 0
    assert "batch-delete-image" not in calls and "list-tasks" not in calls and not log.exists()
