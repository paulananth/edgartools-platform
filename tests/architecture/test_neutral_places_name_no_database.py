"""Rules, sources, arks, destinations, workers and the engine name no database: database-specific code lives in the
store modules alone."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NEUTRAL = ("rules", "sources", "arks", "destination", "bezalel/workers", "crates")
READ = {".yaml", ".yml", ".sql", ".py", ".rs", ".toml"}
# A driver or dialect import, and syntax only one database reads.
SPECIFIC = re.compile(r"psycopg|pymysql|pymssql|sqlalchemy\.dialects|\bpg_[a-z]|\bsearch_path\b|\bSET LOCAL\b|\bDISTINCT ON\b")
CAST = re.compile(r"::(?:text|jsonb?|bytea|bigint|numeric|regclass|date|timestamp|timestamptz|int)\b")  # not read in Rust, where `::` is a path


def test_neutral_places_name_no_database():
    found = [f"{path.relative_to(ROOT)}:{number}: {line.strip()}"
             for place in NEUTRAL for path in sorted((ROOT / place).rglob("*"))
             if path.suffix in READ and "target" not in path.parts
             for number, line in enumerate(path.read_text().splitlines(), 1)
             if SPECIFIC.search(line) or path.suffix != ".rs" and CAST.search(line)]
    assert found == []
