"""The monitor keeper refreshes its dashboard from the checkout it is given (`REPO`), never from a folder it assumes."""
import subprocess
from pathlib import Path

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
