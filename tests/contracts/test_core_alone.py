"""The core installed with no ark checks its rules and renders Gold, and nothing it renders names an ark's source."""

import json
import re
import os
import shutil
import subprocess
import sys
from pathlib import Path

from edgar_warehouse import ark
from edgar_warehouse.rules import files

CHECKOUT = files.CHECKOUT


def _core_alone(tmp_path: Path) -> Path:
    checkout = tmp_path / "checkout"
    for top in ark.FOLDERS:
        shutil.copytree(CHECKOUT / top, checkout / top)
    ark.assemble(checkout, tmp_path / "install")
    return tmp_path / "install" / "rules"


def _run(rules: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(list(args), env={**os.environ, "EDGAR_RULES_ROOT": str(rules)},
                          capture_output=True, text=True, cwd=CHECKOUT)


def test_the_core_alone_checks_its_rules_and_renders_gold_naming_no_source(tmp_path):
    rules = _core_alone(tmp_path)
    checked = _run(rules, str(Path(sys.executable).parent / "edgar-warehouse"), "rules", "check")
    assert checked.returncode == 0, checked.stderr
    assert json.loads(checked.stdout) == {"merge:platform": "ok"}
    rendered = _run(rules, sys.executable, "-m", "edgar_warehouse.gold.views", "write", str(tmp_path / "gold"))
    assert rendered.returncode == 0, rendered.stderr
    views = sorted(path.stem for path in (tmp_path / "gold").rglob("*.sql"))
    assert views and not any(view.startswith("code_set") for view in views)
    sources = {folder.name.split(".")[0] for folder in (CHECKOUT / "arks").glob("*/sources/*") if folder.is_dir()}
    text = "\n".join(path.read_text() for path in (tmp_path / "gold").rglob("*") if path.is_file()).lower()
    assert sources and not [source for source in sources if re.search(rf"\b{re.escape(source)}\b", text)]
