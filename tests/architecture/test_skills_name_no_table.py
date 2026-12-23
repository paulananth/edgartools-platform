"""A skill names no table: it points at the file or command that holds the name."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "data-platform" / "scripts" / "names_in_skills.py"
spec = importlib.util.spec_from_file_location("names_in_skills", SCRIPT)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def _tree(root: Path) -> Path:
    for path, text in (("arks/a/sources/s/silver-x.yaml", "table: invented_thing\ncolumns:\n- name: invented_field\n"),
                       ("bezalel/store/schema.sql", "CREATE TABLE store.invented_ledger (\n  invented_key text\n);\n"),
                       ("bezalel/store/lower.sql", "create table if not exists invented_queue (\n  invented_key text\n);\n"),
                       ("rules/silver/silver-y.yaml", "table: invented_link\n"),
                       ("skills/s/SKILL.md", "Read invented_thing.\nSet invented_field.\nRows of `store.invented_ledger`.\n"
                                             "Drain invented_queue into invented_link.\n")):
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    return root / "skills" / "s" / "SKILL.md"


def test_a_table_is_found_and_a_field_is_not(tmp_path):
    skill = _tree(tmp_path)

    assert check.named([skill], tmp_path) == ["skills/s/SKILL.md:1: invented_thing",
                                              "skills/s/SKILL.md:3: invented_ledger",
                                              "skills/s/SKILL.md:4: invented_queue", "skills/s/SKILL.md:4: invented_link"]


def test_the_repo_hook_tells_the_agent_about_the_file_it_edited(tmp_path):
    skill = _tree(tmp_path)

    done = subprocess.run([sys.executable, "-I", str(SCRIPT), "--hook"], capture_output=True, text=True,
                          input=json.dumps({"tool_input": {"file_path": str(skill)}}))

    assert done.returncode == 2 and "skills/s/SKILL.md:1: invented_thing" in done.stderr


def test_no_skill_names_a_table():
    assert check.named(check.skill_files()) == []
