"""The silver check kinds that read numbers: `parts_sum` and `at_least`; invented data only."""
from decimal import Decimal

import pytest

from bezalel.control_contract import Blocked
from bezalel.silver_writer import checks
from bezalel.silver_writer.spec import columns
from tests.support.silver_spec import a_spec


def table(*dq_checks, load_mode="append"):
    return a_spec(columns=[
        {"name": "unit_id", "type": "BIGINT", "nullable": False, "definition": None, "source": "u.unit_id",
         "sensitivity": "none"},
        {"name": "cash_pct", "type": "DECIMAL(9,4)", "nullable": True, "definition": None, "source": "u.cash",
         "sensitivity": "none"},
        {"name": "other_pct", "type": "DECIMAL(9,4)", "nullable": True, "definition": None, "source": "u.other",
         "sensitivity": "none"},
        {"name": "label", "type": "VARCHAR", "nullable": True, "definition": None, "source": "u.label",
         "sensitivity": "none"}],
        key=["unit_id"], links=[], partition=["unit_id"], time={"as_of": None, "as_at": "loaded_at", "event_time": None},
        load_mode=load_mode, dq_checks=list(dq_checks))


SUM = {"id": "parts_make_100", "check": "parts_sum", "parts": ["cash_pct", "other_pct"], "total": 100, "tolerance": "0.001",
       "why": "Cash and non-cash share of a creation unit make the whole unit.", "on_fail": "flag"}
FLOOR = {"id": "share_not_negative", "check": "at_least", "column": "other_pct", "minimum": 0,
         "why": "A share of a unit is never below nothing.", "on_fail": "flag"}


def row(unit_id, cash, other):
    return {"unit_id": unit_id, "cash_pct": cash, "other_pct": other, "label": None}


def failed(check_item, rows):
    _, report = checks.run(table(check_item), rows)
    return report["checks"][check_item["id"]]["rows_failed"]


def test_parts_that_do_not_sum_to_the_total_fail_and_all_zero_or_empty_parts_pass():
    rows = [row(1, Decimal("60.0"), Decimal("40.0")),   # sums to 100
            row(2, Decimal("60.0"), Decimal("30.0")),   # 90
            row(3, Decimal("0"), Decimal("0")),         # no units that quarter
            row(4, None, None),                         # nothing split
            row(5, Decimal("100"), None),               # an empty part counts as nothing
            row(6, "55.5", "44.5"),                     # delivered as text
            row(7, Decimal("120"), Decimal("-20")),     # sums to 100 with a negative part
            row(8, Decimal("33.3333"), Decimal("66.6666")),  # 99.9999: the filer's rounding, inside the tolerance
            row(9, Decimal("33.3333"), Decimal("66.6"))]     # 99.9333: outside it
    kept, report = checks.run(table(SUM), rows)
    assert report["checks"]["parts_make_100"]["rows_failed"] == 2
    assert len(kept) == 9 and report["rows_flagged"] == 2


def test_a_value_below_the_minimum_fails_and_an_empty_value_passes():
    rows = [row(1, None, Decimal("-0.5")), row(2, None, Decimal("0")), row(3, None, None), row(4, None, "-3")]
    assert failed(FLOOR, rows) == 2


def test_an_exception_on_a_failed_sum_refuses_the_row():
    refusing = {**SUM, "on_fail": "exception"}
    kept, report = checks.run(table(refusing), [row(1, Decimal("50"), Decimal("40")), row(2, Decimal("50"), Decimal("50"))])
    assert [r["unit_id"] for r in kept] == [2] and report["rows_refused"] == 1


@pytest.mark.parametrize("item, message", [
    ({**SUM, "parts": ["cash_pct"]}, "at least two"),
    ({**SUM, "parts": ["cash_pct", "cash_pct"]}, "twice"),
    ({**SUM, "parts": ["cash_pct", "label"]}, "number"),
    ({**SUM, "parts": ["cash_pct", "absent"]}, "names a column"),
    ({**SUM, "total": "many"}, "total"),
    ({**SUM, "total": 1.5}, "total"),
    ({**SUM, "total": "NaN"}, "total"),
    ({**SUM, "tolerance": "Infinity"}, "tolerance"),
    ({**FLOOR, "minimum": "NaN"}, "minimum"),
    ({**SUM, "tolerance": "-1"}, "tolerance"),
    ({**SUM, "tolerance": 0.1}, "tolerance"),
    ({**FLOOR, "column": "label"}, "number"),
    ({**FLOOR, "minimum": "low"}, "minimum"),
])
def test_a_check_that_cannot_run_on_its_columns_is_refused(item, message):
    spec = table(item)
    with pytest.raises(Blocked, match=message):
        checks.check(spec, columns(spec))
