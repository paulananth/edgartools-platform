"""The core installed with no ark checks its rules and renders Gold, and nothing it renders names an ark's source."""

import json
import re
import os
import shutil
import subprocess
import sys
from pathlib import Path

from bezalel import ark
from bezalel.rules import files

CHECKOUT = files.CHECKOUT


def _core_alone(tmp_path: Path) -> Path:
    checkout = tmp_path / "checkout"
    for top in ark.FOLDERS:
        shutil.copytree(CHECKOUT / top, checkout / top)
    ark.assemble(checkout, tmp_path / "install")
    return tmp_path / "install" / "rules"


def _run(rules: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(list(args), env={**os.environ, "BEZALEL_RULES_ROOT": str(rules)},
                          capture_output=True, text=True, cwd=CHECKOUT)


def test_the_core_alone_checks_its_rules_and_renders_gold_naming_no_source(tmp_path):
    rules = _core_alone(tmp_path)
    checked = _run(rules, str(Path(sys.executable).parent / "bezalel"), "rules", "check")
    assert checked.returncode == 0, checked.stderr
    assert json.loads(checked.stdout) == {"merge:platform": "ok"}
    rendered = _run(rules, sys.executable, "-m", "bezalel.gold.views", "write", str(tmp_path / "gold"))
    assert rendered.returncode == 0, rendered.stderr
    views = sorted(path.stem for path in (tmp_path / "gold").rglob("*.sql"))
    assert views and not any(view.startswith("code_set") for view in views)
    sources = {folder.name.split(".")[0] for folder in (CHECKOUT / "arks").glob("*/sources/*") if folder.is_dir()}
    text = "\n".join(path.read_text() for path in (tmp_path / "gold").rglob("*") if path.is_file()).lower()
    assert sources and not [source for source in sources if re.search(rf"\b{re.escape(source)}\b", text)]


def _tree(folder: Path) -> dict:
    return {str(path.relative_to(folder)): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}


def test_the_finance_ark_installed_on_the_core_gives_the_assembled_install_and_its_gold(tmp_path):
    core = tmp_path / "core"
    for top in ark.FOLDERS:
        shutil.copytree(CHECKOUT / top, core / top)
    ark.install(CHECKOUT / "arks" / "finance", core / "rules")
    ark.assemble(CHECKOUT, tmp_path / "install")
    assembled = tmp_path / "install" / "rules"
    assert _tree(core / "rules") == _tree(assembled)
    assert _tree(core / "sources") == _tree(assembled.parent / "sources")
    assert _tree(core / "destination") == _tree(assembled.parent / "destination")
    views = {}
    for name, rules in (("core", core / "rules"), ("assembled", assembled)):
        rendered = _run(rules, sys.executable, "-m", "bezalel.gold.views", "write", str(tmp_path / name))
        assert rendered.returncode == 0, rendered.stderr
        views[name] = sorted(path.stem for path in (tmp_path / name).rglob("*.sql"))
    assert views["core"] == views["assembled"] and len(views["core"]) > 100
