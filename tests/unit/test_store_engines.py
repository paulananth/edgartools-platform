"""The databases each store runs on are one list (`control_contract.STORE_ENGINES`): the stores refuse by it, and the
data-platform STORES skill shows it."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from edgar_warehouse.control_contract import Blocked, ENGINE_NAMES, STORE_ENGINES, runs_on

STORES_SKILL = Path(__file__).resolve().parents[2] / "skills/data-platform/STORES.md"


def test_the_skill_shows_the_list_the_stores_refuse_by():
    text = STORES_SKILL.read_text()
    table = text[text.index("| Store |"):].split("\n\n", 1)[0].splitlines()[2:]
    shown = {}
    for row in table:
        store, *cells = [cell.strip() for cell in row.strip("|").split("|")]
        shown[store.strip("`")] = tuple(engine for engine, cell in zip(ENGINE_NAMES, cells) if cell == "yes")
    assert shown == STORE_ENGINES


def test_a_store_refuses_a_database_it_does_not_run_on():
    runs_on("change_journal", "mssql")
    with pytest.raises(Blocked, match=re.escape("silver runs on PostgreSQL and MySQL, not SQL Server")):
        runs_on("silver", "mssql")
    runs_on("rules", "sqlite")
    with pytest.raises(Blocked, match="not SQLite"):
        runs_on("rdm", "sqlite")
    with pytest.raises(Blocked, match="not oracle"):
        runs_on("rdm", "oracle")
