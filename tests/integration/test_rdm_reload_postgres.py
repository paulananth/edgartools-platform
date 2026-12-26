"""A published code set file reloads into RDM as its pin, over the version a store holds."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from bezalel.rdm import database
from bezalel.rdm.store import RDM
from tests.integration.test_rdm_postgres import OPERATOR, server

ROOT = Path(__file__).resolve().parents[2]


def test_a_store_holding_the_version_before_takes_the_new_one_and_a_second_reload_drafts_nothing(tmp_path):
    spec = importlib.util.spec_from_file_location("reload_rdm", ROOT / "scripts/dev/reload_rdm.py")
    reload_rdm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reload_rdm)
    with server() as engine:
        database.migrate(engine("rdm"), runtime_role="rdm_runtime")
        rdm = RDM(engine("rdm", "rdm_runtime"))
        words = reload_rdm.WORDS["financial-line-items"]
        rdm.draft({"code_set": "financial-line-items", "steward": "operator",
                   **{name: words[name] for name in ("name", "definition", "authority")}},
                  "1", [{"code": "revenue", "label": "Revenue"}], created_by="test")
        rdm.approve("financial-line-items", "1", **OPERATOR)
        rdm.publish("financial-line-items", "1", out=tmp_path)

        first = reload_rdm.reload(rdm, "financial-line-items")

        assert [version for _, version, _ in first] == ["2"]  # `reload` stops on bytes other than the pin
        assert reload_rdm.reload(rdm, "financial-line-items") == []


def test_a_reload_never_replaces_a_newer_version_with_an_older_one(tmp_path):
    spec = importlib.util.spec_from_file_location("reload_rdm", ROOT / "scripts/dev/reload_rdm.py")
    reload_rdm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reload_rdm)
    with server() as engine:
        database.migrate(engine("rdm"), runtime_role="rdm_runtime")
        rdm = RDM(engine("rdm", "rdm_runtime"))
        words = reload_rdm.WORDS["financial-line-items"]
        rdm.draft({"code_set": "financial-line-items", "steward": "operator",
                   **{name: words[name] for name in ("name", "definition", "authority")}},
                  "3", [{"code": "revenue", "label": "Revenue"}], created_by="test")
        rdm.approve("financial-line-items", "3", **OPERATOR)
        rdm.publish("financial-line-items", "3", out=tmp_path)

        with pytest.raises(reload_rdm.Blocked, match="holds the newer financial-line-items 3"):
            reload_rdm.reload(rdm, "financial-line-items")

        assert rdm.version("financial-line-items", "3")["status"] == "published"
