"""The silver check kinds `at_most`, `not_null`, `unique` and `pattern`; invented data only."""
from decimal import Decimal

import pytest

from bezalel.control_contract import Blocked
from bezalel.silver_writer import checks
from tests.silver_storage.test_check_kinds import row, table

CEILING = {"id": "share_at_most_100", "check": "at_most", "column": "cash_pct", "maximum": 100,
           "why": "A share of a unit is never above the whole unit.", "on_fail": "flag"}
FILLED = {"id": "label_filled", "check": "not_null", "column": "label",
          "why": "Every unit has a label.", "on_fail": "flag"}
ONCE = {"id": "label_once", "check": "unique", "columns": ["label"],
        "why": "A label names one unit.", "on_fail": "flag"}
SHAPE = {"id": "label_shape", "check": "pattern", "column": "label", "regex": "[A-Z]{2}[0-9]+",
         "why": "A label is two capitals and a number.", "on_fail": "flag"}


def labelled(unit_id, label, cash=None):
    return {**row(unit_id, cash, None), "label": label}


def failed_rows(item, rows):
    _, report = checks.run(table(item), rows)
    return report["checks"][item["id"]]["rows_failed"]


def test_a_value_above_the_maximum_fails_and_an_empty_value_passes():
    rows = [row(1, Decimal("100.0001"), None), row(2, Decimal("100"), None), row(3, None, None), row(4, "250", None)]
    assert failed_rows(CEILING, rows) == 2


def test_an_empty_value_fails_not_null_and_a_filled_one_passes():
    rows = [labelled(1, "AB1"), labelled(2, None), labelled(3, "   "), labelled(4, "0")]
    assert failed_rows(FILLED, rows) == 2


def test_the_second_row_of_a_repeated_value_fails_and_an_empty_value_passes():
    rows = [labelled(1, "AB1"), labelled(2, "AB1"), labelled(3, "AB2"), labelled(4, None), labelled(5, None),
            labelled(6, "AB1")]
    kept, report = checks.run(table({**ONCE, "on_fail": "exception"}), rows)
    assert report["checks"]["label_once"]["rows_failed"] == 2
    assert [r["unit_id"] for r in kept] == [1, 3, 4, 5]  # the first row of the value stays


def test_a_combination_of_columns_repeats_only_when_all_of_it_repeats():
    pair = {**ONCE, "columns": ["label", "cash_pct"]}
    rows = [labelled(1, "AB1", Decimal("5")), labelled(2, "AB1", Decimal("6")), labelled(3, "AB1", Decimal("5")),
            labelled(4, "AB1", None)]
    assert failed_rows(pair, rows) == 1


def test_a_label_must_match_the_whole_pattern_and_an_empty_one_passes():
    rows = [labelled(1, "AB12"), labelled(2, "AB12x"), labelled(3, "xAB12"), labelled(4, "ab12"), labelled(5, None)]
    assert failed_rows(SHAPE, rows) == 3


@pytest.mark.parametrize("item, message", [
    ({**CEILING, "maximum": "NaN"}, "maximum"),
    ({**CEILING, "column": "label"}, "number"),
    ({**FILLED, "column": "unit_id"}, "cannot be empty"),
    ({**ONCE, "columns": []}, "one or more"),
    ({**ONCE, "columns": ["label", "label"]}, "twice"),
    ({**ONCE, "columns": ["absent"]}, "names a column"),
    ({**ONCE, "columns": ["unit_id"]}, "whole key"),
    ({**SHAPE, "regex": "[A-Z"}, "compiles"),
    ({**SHAPE, "regex": 7}, "compiles"),
    ({**SHAPE, "column": "cash_pct"}, "VARCHAR"),
])
def test_a_check_that_cannot_run_on_its_columns_is_refused(item, message):
    with pytest.raises(Blocked, match=message):
        checks.check(table(item), ["unit_id", "cash_pct", "other_pct", "label"])
