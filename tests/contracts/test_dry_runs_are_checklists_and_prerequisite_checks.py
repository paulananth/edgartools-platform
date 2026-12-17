"""A read-only first pass is a checklist (reset, mirror, captures) or a prerequisite check (a load); no tool calls it a plan."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def help_of(*argv: str) -> str:
    done = subprocess.run([sys.executable, *argv, "--help"], cwd=ROOT, capture_output=True, text=True, env={"PYTHONPATH": str(ROOT)})
    return done.stdout + done.stderr


def engine_load_help() -> str:
    return help_of("-c", "import sys; from bezalel.cli import main; sys.exit(main())", "load").replace("-c", "")


@pytest.mark.parametrize("script", ["infra/scripts/reset-hosted-tables.py", "scripts/ops/sec_daily_capture.py",
                                    "scripts/ops/gleif_daily_capture.py", "skills/data-platform/scripts/exposure/mirror_run.py"])
def test_a_dry_run_of_these_tools_is_a_checklist(script):
    text = help_of(script)
    assert "--checklist" in text
    assert "--plan" not in text


def test_the_engine_load_and_the_load_jobs_say_prerequisites():
    for text in (engine_load_help(), help_of("skills/data-operations/scripts/load_jobs.py")):
        assert "--prerequisites" in text
        assert "--plan" not in text
