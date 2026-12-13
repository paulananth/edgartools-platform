"""The private configuration folder outside every checkout: the logins, keys and stores folder. Standard library only,
so a script run without the package's dependencies reads it too (`infra/scripts/config-home.sh` is the shell's)."""

import os
from pathlib import Path


def config_home(home: Path | None = None, environ=os.environ) -> Path:
    """`CONFIG_HOME` when set, else `~/.config/bezalel`, or `~/.config/edgartools` while only that folder exists."""
    if environ.get("CONFIG_HOME"):
        return Path(environ["CONFIG_HOME"])
    home = Path.home() if home is None else Path(home)
    folder, held = home / ".config" / "bezalel", home / ".config" / "edgartools"
    return held if held.is_dir() and not folder.exists() else folder
