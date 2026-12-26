"""A load reads its captures where it is told to and nowhere else: with no captures place given it stops and says so."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/data-operations/scripts"


def unset(code: str) -> subprocess.CompletedProcess:
    env = {key: value for key, value in os.environ.items() if key != "CAPTURES"}
    return subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(SCRIPTS)!r}); {code}"],
                          env=env, capture_output=True, text=True, cwd=ROOT)


def test_no_captures_place_is_assumed():
    assert unset("import capture_folders; print(capture_folders.CAPTURES)").stdout.strip() == "None"


def test_a_load_with_no_captures_place_stops_naming_it():
    stopped = unset("import load_jobs; load_jobs.capture_of({'capture': 'ward/daily-1'})")
    assert stopped.returncode != 0 and "CAPTURES is not set" in stopped.stderr


def test_the_load_jobs_list_only_once_a_place_is_given(tmp_path):
    env = {key: value for key, value in os.environ.items() if key != "CAPTURES"}
    listing = [sys.executable, "load_jobs.py", "--list"]
    stopped = subprocess.run(listing, env=env, capture_output=True, text=True, cwd=SCRIPTS)
    listed = subprocess.run(listing, env={**env, "CAPTURES": str(tmp_path)}, capture_output=True, text=True, cwd=SCRIPTS)
    assert stopped.returncode != 0 and "CAPTURES is not set" in stopped.stderr
    assert listed.returncode == 0 and listed.stdout.strip()


@pytest.mark.parametrize("script", ["scripts/ops/sec_daily_capture.py", "scripts/ops/gleif_daily_capture.py"])
def test_a_capture_with_no_place_given_stops_before_any_request(script):
    env = {key: value for key, value in os.environ.items() if key != "CAPTURES"}
    stopped = subprocess.run([sys.executable, script, "--checklist"], env=env, capture_output=True, text=True, cwd=ROOT)
    assert stopped.returncode == 2 and "--captures" in stopped.stderr


@pytest.mark.parametrize("place", ["", "  "])
def test_an_empty_captures_place_names_no_folder(place):
    import capture_folders
    with pytest.raises(ValueError, match="captures place is empty"):
        capture_folders.located(place)


def test_a_named_place_is_read_as_named(tmp_path):
    import capture_folders
    folder = tmp_path / " captures "
    assert capture_folders.located(str(folder)).root == folder


@pytest.mark.parametrize("place", [" s3://bucket/prefix", "s3://bucket/prefix "])
def test_a_bucket_named_with_spaces_around_it_is_refused(place):
    import capture_folders
    with pytest.raises(ValueError, match="spaces around"):
        capture_folders.located(place)


def test_a_load_on_this_machine_given_a_bucket_stops_saying_it_reads_a_folder():
    """This pipeline mounts its captures and holds no AWS login; a bucket is read by the load on AWS."""
    stopped = subprocess.run(["bash", "infra/load-pipeline/load.sh"], cwd=ROOT, capture_output=True, text=True, timeout=60,
                             env={**os.environ, "CAPTURES": "s3://invented-bucket/captures", "PATH": "/usr/bin:/bin"})
    assert stopped.returncode == 64 and "reads a folder" in stopped.stderr  # not 2, which the waiting script retries
