"""A fund share class is named by its fund and its class (operator, 2026-12-24: "Fund name + class").

Both as filed, "fund/class"; a class name that already holds the fund's name stands alone; with no fund
name there is no name. Invented values only.
"""

from __future__ import annotations

import json

import pytest

from bezalel.rules import files
from bezalel.rules.source_engine import SourceEngine


@pytest.mark.parametrize("class_name, fund_name, expected", [
    ("Class A", "Invented Fund", "Invented Fund/Class A"),
    ("Invented Fund Class A", "Invented Fund", "Invented Fund Class A"),
    ("INVENTED FUND - ADMIRAL", "Invented Fund", "INVENTED FUND - ADMIRAL"),
    ("Invented Fund", "Invented Fund", "Invented Fund"),
    ("Class A", None, None),
    ("", "Invented Fund", None),
])
def test_a_share_class_is_named_by_its_fund_and_class(class_name, fund_name, expected):
    """Operator, 2026-12-24: "Fund name + class"; a class name that holds the fund's name stands alone."""
    row = {"CLASS_ID": "C000000117", "FUND_ID": "0000000117_1", "CLASS_NAME": class_name, "TICKER": ""}
    lookups = {"filed": [("0000000117_1", "2026-01-02T00:00:00+00:00")], "series": [],
               "fund_names": [("0000000117_1", fund_name)] if fund_name else []}
    read = {key: value for key, value in files.source("sec.ncen.class")["read"].items() if key != "stream"}
    reading = SourceEngine({"read": read}).read(json.dumps(row).encode(), lookups=lookups)
    assert reading.tables["share_class"][0]["full_name"] == expected
