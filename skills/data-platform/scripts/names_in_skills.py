#!/usr/bin/env python3
"""A skill names no table: it points at the file or command that holds the name.

The names are read from the platform's own declarations, so this holds none. A name of one word is an English
word too, and a name that is also a column means the column; neither is looked for.

    names_in_skills.py            every skill file; exit 1 when one names a table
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
IMPORT = re.compile(r"\s*(from [\w.]+ )?import ")  # a Python name, never a table


def _declared(root: Path, patterns: dict[str, str]) -> set[str]:
    return {name for glob, pattern in patterns.items() for path in root.glob(glob)
            for name in re.findall(pattern, path.read_text(encoding="utf-8"))}


def table_names(root: Path = ROOT) -> set[str]:
    return {name for name in _declared(root, TABLES) - _declared(root, COLUMNS) if "_" in name}


def skill_files(root: Path = ROOT) -> list[Path]:
    return sorted(path for folder in SKILLS for path in root.glob(folder + "**/*")
                  if path.suffix in KINDS and path.is_file())


def named(paths: list[Path], root: Path = ROOT) -> list[str]:
    """"file:line: name" for each table a skill file spells out."""
    names = table_names(root)
    if not names:
        raise RuntimeError("No table is declared under " + str(root))
    wanted = re.compile(r"(?<![\w-])(" + "|".join(sorted(names, key=len, reverse=True)) + r")(?![\w(])")
    return [f"{path.relative_to(root)}:{number}: {found}"
            for path in paths
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
            for found in ([] if IMPORT.match(line) else wanted.findall(line))]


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
        print("A skill names no table; point at the file or command that holds it:\n" + "\n".join(found),
              file=sys.stderr)
    return (2 if hook else 1) if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
