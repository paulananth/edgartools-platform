"""The published code set files reload into RDM as their pins, and a reload run again drafts nothing."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from bezalel.rdm import database
from bezalel.rdm.store import RDM
from tests.integration.test_rdm_postgres import server

ROOT = Path(__file__).resolve().parents[2]


def test_every_version_of_the_line_items_publishes_to_its_pin_and_a_second_reload_drafts_nothing():
    spec = importlib.util.spec_from_file_location("reload_rdm", ROOT / "scripts/dev/reload_rdm.py")
    reload_rdm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reload_rdm)
    with server() as engine:
        database.migrate(engine("rdm"), runtime_role="rdm_runtime")
        rdm = RDM(engine("rdm", "rdm_runtime"))

        first = reload_rdm.reload(rdm, "financial-line-items")

        assert [version for _, version, _ in first] == ["1", "2"]  # `reload` stops on bytes other than the pin
        assert reload_rdm.reload(rdm, "financial-line-items") == []
