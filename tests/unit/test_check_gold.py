"""The Gold check's measures: a link's resolved share once held-back keys leave the count, and a masked identifier found
in a value or inside one. Every value here is invented."""
from __future__ import annotations

import importlib.util
from decimal import Decimal
from pathlib import Path

from edgar_warehouse.mdm import identifier_types

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("check_gold", ROOT / "skills/production-support/scripts/check_gold.py")
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)


def test_a_held_back_key_leaves_the_link_s_count():
    # 100 keys given; 30 rows of one unresolved key are held back, 2 rows of another are not: 68 of 70 resolve.
    measure = check.resolution(100, {"0000000001": 30, "0000000002": 2}, {"0000000001"}, Decimal("0.99"))
    assert measure == {"given": 100, "held_back": 30, "in_scope": 70, "resolved": 68, "meets": False}
    assert check.resolution(100, {"0000000001": 30}, {"0000000001"}, Decimal("0.99"))["meets"]


def test_a_masked_identifier_is_found_whole_or_inside_a_value_and_the_mask_is_not():
    kinds = {"cusip": identifier_types.load()["cusip"]}
    # 987654324 is all digits (left out); 99X12A349 is a valid CUSIP with a letter; 99X12A340 fails its check digit.
    values = ["99X12A349", "INVENTED CORP 99X12A349 CL A", "99X12A340", "987654324", "*********", None]
    assert check.shown_identifiers(values, kinds, "*********") == {"cusip": (3, 2)}  # shaped, and passing the check digit


def test_identifiers_are_shown_when_most_shaped_tokens_pass_and_not_at_the_chance_rate():
    assert check.shown(shaped=100, valid=97)
    assert not check.shown(shaped=100, valid=11)  # file names and words pass one time in ten
    assert not check.shown(shaped=0, valid=0)


class _Gold:
    """A Gold that answers the check's statements: every expected view, one text column of invented identifiers."""

    def __init__(self, views: set[str], view: str):
        self.views, self.view, self.rows = views, view, []

    def cursor(self):
        return self

    def close(self):
        pass

    def execute(self, statement: str):
        if statement.startswith("SHOW VIEWS"):
            self.rows = [(None, name) for name in self.views]
        elif "information_schema.columns" in statement:
            self.rows = [(self.view, "TITLE", "TEXT")]
        elif " sample (" in statement:
            self.rows = [("99X12A349",)] * 3
        else:
            self.rows = [(0,)]
        return self

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0]


class _Store:
    def connect(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, statement):
        return []


def test_the_check_reports_a_shown_identifier_after_measuring_the_links(monkeypatch, capsys):
    import json

    import load_jobs
    import snowflake.connector

    from edgar_warehouse import database_connections
    from edgar_warehouse.gold import views

    expected = {name.removesuffix(".sql").upper() for name in views.render_models(views.load())}
    view = sorted(expected)[0]
    monkeypatch.setattr(load_jobs, "load_env", lambda path: {key: "" for key in (
        "SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PRIVATE_KEY_FILE", "SNOWFLAKE_ROLE", "SNOWFLAKE_WAREHOUSE")})
    monkeypatch.setattr(snowflake.connector, "connect", lambda **_: _Gold(expected, view))
    monkeypatch.setattr(database_connections, "store_engine", lambda store: _Store())

    assert check.main([]) == 1
    assert json.loads(capsys.readouterr().out)["findings"] == [
        f"{view}.TITLE: 3 of 3 cusip-shaped tokens in a sample pass its check digit"]
