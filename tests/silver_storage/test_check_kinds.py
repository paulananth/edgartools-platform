"""The silver test types that read numbers: `parts_sum`, `at_least` and `out_of_scale`; invented data only."""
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


def yearly(*amounts, patient="p1", unit="mg"):
    """One patient's yearly amounts from 2020 on; None is a year with no amount."""
    return [{"patient": patient, "unit": unit, "year": 2020 + n, "dose": amount} for n, amount in enumerate(amounts)]


def doses(**keys):
    item = {"id": "dose_in_the_scale_of_its_years", "check": "out_of_scale", "column": "dose", "within": ["patient", "unit"], "order": "year",
            "times": 500, "side": "above", "why": "A dose in the wrong unit misleads the total.", "on_fail": "flag"} | keys
    def column(name, kind, nullable=False):
        return {"name": name, "type": kind, "nullable": nullable, "definition": None, "source": f"d.{name}", "sensitivity": "none"}
    return a_spec(columns=[column("patient", "VARCHAR"), column("unit", "VARCHAR", True), column("year", "BIGINT", True), column("dose", "DECIMAL(38,10)", True)],
                  key=["patient"], links=[], partition=["patient"], time={"as_of": None, "as_at": "loaded_at", "event_time": None},
                  load_mode="append", dq_checks=[item])


def out_of_scale(rows, **keys):
    return checks.run(doses(**keys), rows)[1]["checks"]["dose_in_the_scale_of_its_years"]["rows_failed"]


@pytest.mark.parametrize("amounts, above, below", [
    ((2, 2000, 3), 1, 0),                        # a thousand times its neighbours
    ((2000, 2, 3000), 0, 1),                     # filed in thousands
    ((2, 999, 3), 0, 0),                         # 333 times the later year
    ((2, 1500, 3), 1, 0),                        # exactly 500 times the larger of its neighbours
    ((-2, "2000", 3), 1, 0),                     # the size counts, not the sign; an amount delivered as text
    ((2, 2000, 2500, 3), 0, 0),                  # beside a year of its own size: a change that lasted
    ((2, None, 2000, 3), 1, 0),                  # a year with no amount is passed over
    ((0, 2000, 3), 0, 0),                        # nothing has no scale, and one year alone decides nothing
    ((None, 2000, None), 0, 0),
    ((2000, 2), 0, 0),                           # two years cannot say which is wrong
])
def test_a_value_far_from_both_its_nearest_steps_is_out_of_scale(amounts, above, below):
    assert (out_of_scale(yearly(*amounts)), out_of_scale(yearly(*amounts), side="below")) == (above, below)


@pytest.mark.parametrize("amounts, side", [((2000, 2, 3), "above"), ((2, 3, 2000), "above"), ((2, 2000, 3000), "below"), ((3000, 2000, 2), "below")])
def test_an_end_of_the_series_is_judged_by_its_two_nearest_only_when_asked(amounts, side):
    assert (out_of_scale(yearly(*amounts), side=side), out_of_scale(yearly(*amounts), side=side, ends=True)) == (0, 1)


def test_a_series_is_every_column_of_within_an_empty_one_too_in_any_order():
    apart = [*yearly(2, 3, 2), {"patient": "p1", "unit": "g", "year": 2021, "dose": 2000}, *yearly(2000, 2000, 2000, patient="p2")]
    assert out_of_scale(apart) == 0
    assert out_of_scale(yearly(2, 2000, 3, unit=None)[::-1]) == 1


def test_a_row_with_no_place_in_the_order_is_in_no_series():
    assert out_of_scale([*yearly(2, 2000, 3), {"patient": "p1", "unit": "mg", "year": None, "dose": 9000}]) == 1


@pytest.mark.parametrize("keys, message", [
    ({"column": "unit"}, "reads a number column"), ({"within": []}, "within lists"), ({"within": ["ward"]}, "within lists"),
    ({"within": ["patient", "patient"]}, "within lists"), ({"order": "unit"}, "order names a BIGINT column"),
    ({"order": "ward"}, "order names a BIGINT column"), ({"times": 1}, "times is above 1"), ({"side": "beside"}, "side is above or below"),
    ({"ends": "yes"}, "ends is true or false"),
])
def test_a_scale_check_that_cannot_run_is_refused(keys, message):
    spec = doses(**keys)
    with pytest.raises(Blocked, match=message):
        checks.check(spec, columns(spec))
