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


def test_a_table_named_with_its_schema_a_count_and_a_source_are_found_and_plain_prose_is_not(tmp_path):
    _tree(tmp_path)
    text = ("Read `store.invented_field`.\n"                  # a column alone, under a schema that holds no such table
            "Read `store.invented_key_set`.\n"               # a table that is also a column name, with its schema
            "The Five store schemas, 23 line items.\n"
            "Load acme.filings.\n"
            "Read store.invented_view_of_set.\n"
            "Run `store.prepare` on two sources and two tables; a step takes 3 minutes.\n")
    for path, body in (("bezalel/database_connections.py", 'SCHEMA_STORES = {"store": "store"}\n'),
                       ("bezalel/store/set.sql", "CREATE TABLE store.invented_key_set (\n  invented_key_set text\n);\n"),
                       ("bezalel/store/view.sql", "CREATE VIEW store.invented_view_of_set AS SELECT 1;\n"),
                       ("arks/a/sources/acme.filings/source.yaml", "source: acme.filings\n"),
                       ("skills/t/SKILL.md", text), ("arks/a/skills/u/SKILL.md", "Load acme.filings.\n")):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body)

    assert check.named([tmp_path / "skills/t/SKILL.md", tmp_path / "arks/a/skills/u/SKILL.md"], tmp_path) == [
        "skills/t/SKILL.md:2: store.invented_key_set",
        "skills/t/SKILL.md:3: Five store schemas", "skills/t/SKILL.md:3: 23 line items",
        "skills/t/SKILL.md:4: acme.filings", "skills/t/SKILL.md:5: store.invented_view_of_set"]  # an ark's own skill states rules about its sources


def test_the_repo_hook_tells_the_agent_about_the_file_it_edited(tmp_path):
    skill = _tree(tmp_path)

    done = subprocess.run([sys.executable, "-I", str(SCRIPT), "--hook"], capture_output=True, text=True,
                          input=json.dumps({"tool_input": {"file_path": str(skill)}}))

    assert done.returncode == 2 and "skills/s/SKILL.md:1: invented_thing" in done.stderr


def test_no_skill_hardcodes_what_the_platform_declares():
    assert check.named(check.skill_files()) == []
