"""The monitor keeper refreshes its dashboard from the checkout it is given (`REPO`), never from a folder it assumes."""
import json
import os
import plistlib
import shutil
import subprocess
import time
from pathlib import Path

import pytest

KEEPER = Path(__file__).resolve().parents[2] / "skills/load-monitoring/scripts/monitor_when_loading.sh"


def test_a_keeper_given_no_checkout_stops_and_names_it(tmp_path):
    ran = subprocess.run(["bash", str(KEEPER)], env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)},
                         capture_output=True, text=True)
    assert ran.returncode == 2
    assert "REPO" in ran.stderr


def test_the_installer_outside_a_checkout_stops(tmp_path):
    copy = tmp_path / "scripts"
    copy.mkdir()
    (copy / "install_keeper.sh").write_bytes((KEEPER.parent / "install_keeper.sh").read_bytes())
    ran = subprocess.run(["bash", str(copy / "install_keeper.sh")],
                         env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "GIT_CEILING_DIRECTORIES": str(tmp_path.parent)},
                         capture_output=True, text=True, cwd=tmp_path)
    assert ran.returncode == 2
    assert not (tmp_path / "Library").exists()


def checkout(folder: Path, *options: str) -> Path:
    """A checkout holding the skill's scripts and what the installer copies beside them."""
    subprocess.run(["git", "init", "-q", *options, str(folder)], check=True)
    shutil.copytree(KEEPER.parent, folder / "skills/load-monitoring/scripts")
    (folder / "infra/monitoring").mkdir(parents=True)
    return folder / "skills/load-monitoring/scripts"


def environment(tmp_path: Path) -> dict:
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    (stubs / "launchctl").write_text("#!/bin/sh\n")
    (stubs / "launchctl").chmod(0o755)
    return {"PATH": f"{stubs}:{os.environ['PATH']}", "HOME": str(tmp_path / "home"), "GIT_CEILING_DIRECTORIES": str(tmp_path.parent)}


def agent(env: dict) -> Path:
    return Path(env["HOME"]) / "Library/LaunchAgents/com.edgartools.monitor-when-loading.plist"


def test_the_launch_agent_names_a_checkout_whatever_characters_its_path_holds(tmp_path):
    env, scripts = environment(tmp_path), checkout(tmp_path / "wards & <beds>")
    subprocess.run(["bash", str(scripts / "install_keeper.sh")], env=env, check=True, capture_output=True)
    held = plistlib.loads(agent(env).read_bytes())
    assert held["EnvironmentVariables"]["REPO"] == str((tmp_path / "wards & <beds>").resolve())
    assert (held["StartInterval"], held["RunAtLoad"]) == (300, True)


def test_the_installer_stops_when_the_git_folder_is_kept_apart_from_its_checkout(tmp_path):
    (tmp_path / "kept").mkdir()
    env, scripts = environment(tmp_path), checkout(tmp_path / "ward", "--separate-git-dir", str(tmp_path / "kept/ward.git"))
    ran = subprocess.run(["bash", str(scripts / "install_keeper.sh")], env=env, capture_output=True, text=True)
    assert ran.returncode == 2 and not agent(env).exists()


def test_a_keeper_installed_for_another_checkout_is_installed_again(tmp_path):
    env, scripts = environment(tmp_path), checkout(tmp_path / "ward")
    (scripts / "monitor_when_loading.sh").write_text("echo monitor up for an invented load\n")
    (scripts / "install_keeper.sh").write_text(f"echo installed >> {tmp_path}/installs\n")
    keeper = Path(env["HOME"]) / ".local/share/edgartools/monitoring-stack/bin/monitor-when-loading.sh"
    keeper.parent.mkdir(parents=True)
    (Path(env["HOME"]) / ".local/state/edgartools").mkdir(parents=True)
    shutil.copy(scripts / "monitor_when_loading.sh", keeper)
    agent(env).parent.mkdir(parents=True)
    started = json.dumps({"tool_input": {"command": "aws stepfunctions start-execution --name edgartools-prod-load-run"}})
    for repo in ("ward", "a deleted ward"):
        agent(env).write_bytes(plistlib.dumps({"EnvironmentVariables": {"REPO": str(tmp_path.resolve() / repo)}}))
        subprocess.run(["bash", str(scripts / "monitor_on_load_start.sh")], env=env, input=started, text=True, check=True)
    assert (tmp_path / "installs").read_text() == "installed\n"  # only for the other checkout


@pytest.mark.parametrize("command, starts", [
    ("nohup caffeinate -i bash infra/load-pipeline/load.sh ward-a ward-b > /tmp/log 2>&1 &", True),
    ("cd ward && infra/load-pipeline/load.sh", True),
    ("grep -n finish infra/load-pipeline/load.sh", False),
])
def test_a_load_started_on_this_machine_brings_the_monitor_up(tmp_path, command, starts):
    env, scripts = environment(tmp_path), checkout(tmp_path / "ward")
    calls = tmp_path / "calls"
    for name, body in {"curl": "exit 0", "uv": f'shift 5; shift; echo "$@" >> "{calls}"'}.items():
        (tmp_path / "stubs" / name).write_text(f"#!/bin/sh\n{body}\n")
        (tmp_path / "stubs" / name).chmod(0o755)
    subprocess.run(["bash", str(scripts / "monitor_on_load_start.sh")], env=env, text=True, check=True,
                   input=json.dumps({"tool_input": {"command": command}}))
    end = time.monotonic() + (10 if starts else 1)
    while time.monotonic() < end and not (calls.exists() and len(calls.read_text().split()) == 3):
        time.sleep(0.05)
    assert (calls.read_text().split() if calls.exists() else []) == (["up", "target", "status"] if starts else [])
