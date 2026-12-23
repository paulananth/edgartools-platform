"""A load asked for while another runs starts by itself, under a new run label, and its own failure is not retried."""
import os
import shutil
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "infra/load-pipeline/load-when-free.sh"


def waited(tmp_path, *asked, refusals: int, ends: int):
    """The script beside a load.sh that cannot start `refusals` times (exit 2) and then ends with `ends`."""
    shutil.copy(SCRIPT, tmp_path / "load-when-free.sh")
    (tmp_path / "load.sh").write_text(f'echo "${{RUN:-new}} $*" >> "{tmp_path}/loads"\n'
                                      f'[ "$(wc -l < "{tmp_path}/loads")" -gt {refusals} ] || exit 2\nexit {ends}\n')
    env = {**os.environ, "LOAD_POLL_SECONDS": "0", "RUN": "the-failed-run"}
    done = subprocess.run(["bash", str(tmp_path / "load-when-free.sh"), *asked], env=env, capture_output=True, text=True,
                          timeout=30)
    return done.returncode, (tmp_path / "loads").read_text().splitlines()


def test_it_tries_again_until_the_load_starts_and_keeps_the_arguments(tmp_path):
    assert waited(tmp_path, "--force", "part-8", refusals=2, ends=0) == (0, ["new --force part-8"] * 3)


def test_a_load_that_started_and_failed_is_not_started_again(tmp_path):
    assert waited(tmp_path, refusals=0, ends=1) == (1, ["new "])
