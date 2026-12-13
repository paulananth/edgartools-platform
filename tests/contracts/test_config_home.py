"""The configuration folder: the product's own, or the held folder while only that one exists. Python and the shell
find the same folder."""

import subprocess
from pathlib import Path

from bezalel.config_home import config_home

SHELL = Path(__file__).resolve().parents[2] / "infra" / "scripts" / "config-home.sh"


def _shell(home: Path, config_home_set: str = "") -> Path:
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin", **({"CONFIG_HOME": config_home_set} if config_home_set else {})}
    done = subprocess.run(["bash", "-c", f'. "{SHELL}"; printf %s "$CONFIG_HOME"'], env=env,
                          capture_output=True, text=True, check=True)
    return Path(done.stdout)


def test_the_held_folder_is_read_only_while_the_products_folder_is_missing(tmp_path):
    def both(expected: Path, environ: dict | None = None):
        assert config_home(tmp_path, environ or {}) == expected
        assert _shell(tmp_path, (environ or {}).get("CONFIG_HOME", "")) == expected

    both(tmp_path / ".config" / "bezalel")  # neither exists
    (tmp_path / ".config" / "edgartools").mkdir(parents=True)
    both(tmp_path / ".config" / "edgartools")
    (tmp_path / ".config" / "bezalel").mkdir()
    both(tmp_path / ".config" / "bezalel")
    both(Path("/elsewhere"), {"CONFIG_HOME": "/elsewhere"})
