#!/usr/bin/env python3
"""A skill hardcodes nothing the platform declares: it points at the file or command that holds it.

Found: a declared table's name; a schema-qualified one (even where the name is also a column); a count of
three or more schemas, stores, databases, line items or code sets; and, outside an ark's own skills, a source's dotted name.
A store's name alone (mdm, silver) is a business word. The names are read from the platform's own declarations,
so this holds none.

    names_in_skills.py            every skill file; exit 1 when one hardcodes something
    names_in_skills.py --hook     the file a repo hook names on standard input; exit 2 tells the agent
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TABLES = {"arks/**/silver-*.yaml": r"(?m)^table: *(\w+)",
          "rules/**/silver-*.yaml": r"(?m)^table: *(\w+)",
          "bezalel/**/*.sql": r"(?i)CREATE TABLE (?:IF NOT EXISTS )?(?:\w+\.)?(\w+)",
          "bezalel/**/*.py": r'(?:CREATE TABLE (?:IF NOT EXISTS )?(?:\w+\.)?|\b[Tt]able\(\s*"|(?m:^(?:TABLE|DRAFT) = "))(\w+)'}
COLUMNS = {"arks/**/silver-*.yaml": r"(?m)^- name: *(\w+)",
           "rules/**/silver-*.yaml": r"(?m)^- name: *(\w+)",
           "bezalel/**/*.sql": r"(?im)^\s+(\w+) +(?:text|varchar|bigint|boolean|timestamp|numeric|jsonb|uuid|date|char)\b",
           "bezalel/**/*.py": r'\bColumn\(\s*"(\w+)"'}
SKILLS = ("skills/", "arks/*/skills/")
KINDS = {".md", ".py", ".sh"}
VIEWS = {"bezalel/**/*.sql": r"(?i)CREATE (?:OR REPLACE )?VIEW (?:\w+\.)?(\w+)"}
SCHEMAS = "bezalel/database_connections.py"  # its SCHEMA_STORES line names the platform's schemas
NUMBER = "three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|[3-9]|[1-9][0-9]+"
COUNT = re.compile(rf"(?i)(?<![\w.-])(?:{NUMBER}) (?:[a-z-]+ )?(?:schemas|stores|databases|line items|code sets)(?![\w-])")
IMPORT = re.compile(r"\s*(from [\w.]+ )?import ")  # a Python name, never a table


def _declared(root: Path, patterns: dict[str, str]) -> set[str]:
    return {name for glob, pattern in patterns.items() for path in root.glob(glob)
            for name in re.findall(pattern, path.read_text(encoding="utf-8"))}


def table_names(root: Path = ROOT) -> set[str]:
    return {name for name in _declared(root, TABLES) - _declared(root, COLUMNS) if "_" in name}


def skill_files(root: Path = ROOT) -> list[Path]:
    return sorted(path for folder in SKILLS for path in root.glob(folder + "**/*")
                  if path.suffix in KINDS and path.is_file())


def _any(names: set[str]) -> str:
    return "|".join(sorted(map(re.escape, names), key=len, reverse=True)) or r"(?!)"


def _schemas(root: Path) -> set[str]:
    path = root / SCHEMAS
    held = re.search(r"(?m)^SCHEMA_STORES = \{(.*)\}", path.read_text(encoding="utf-8")) if path.is_file() else None
    return set(re.findall(r'"(\w+)": *"', held.group(1))) if held else set()


def named(paths: list[Path], root: Path = ROOT) -> list[str]:
    """"file:line: what" for each thing a skill file hardcodes."""
    names = table_names(root)
    if not names:
        raise RuntimeError("No table is declared under " + str(root))
    qualified = _declared(root, TABLES) | _declared(root, VIEWS)
    plain = re.compile(rf"(?<![\w-])(?:{_any(names)})(?![\w(])")
    with_schema = re.compile(rf"(?<![\w.-])(?:{_any(_schemas(root))})\.(?:{_any(qualified)})(?![\w(]|\.\w)")
    sources = {path.name for path in root.glob("arks/*/sources/*") if path.is_dir() and "." in path.name}
    source = re.compile(rf"(?<![\w-])(?:{_any(sources)})(?![\w-])")
    found = []
    for path in paths:
        ark_skill = path.relative_to(root).parts[0] == "arks"
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if IMPORT.match(line):
                continue
            qualified_here = with_schema.findall(line)
            rest = with_schema.sub(" ", line)
            for each in (*qualified_here, *plain.findall(rest), *COUNT.findall(rest),
                         *([] if ark_skill else source.findall(rest))):
                found.append(f"{path.relative_to(root)}:{number}: {each}")
    return found


def main(argv: list[str]) -> int:
    hook = argv == ["--hook"]
    if hook:
        edited = Path(json.load(sys.stdin).get("tool_input", {}).get("file_path") or "/").resolve()
        root = next((up for up in edited.parents if (up / "skills").is_dir() and (up / "bezalel").is_dir()), None)
        if root is None or edited not in skill_files(root):
            return 0
        found = named([edited], root)
    else:
        found = named(skill_files())
    if found:
        print("A skill hardcodes nothing the platform declares; point at the file or command that holds it:\n" + "\n".join(found),
              file=sys.stderr)
    return (2 if hook else 1) if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
