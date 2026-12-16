"""The test types that judge a whole delivery, `row_count` and `newest`; invented data only."""
from datetime import date, datetime

import pytest

from bezalel.control_contract import Blocked
from bezalel.silver_writer import checks
from tests.silver_storage.test_check_kinds import table

VOLUME = {"id": "units_per_delivery", "check": "row_count", "minimum": 3, "maximum": 5,
          "why": "A delivery holds three to five units.", "on_fail": "flag"}
FRESH = {"id": "label_date_recent", "check": "newest", "column": "seen_on", "days": 7,
         "why": "Some unit was seen in the last week.", "on_fail": "flag"}
TODAY = date(2026, 12, 15)


def with_dates(*dq_checks):
    from tests.support.silver_spec import a_spec
    base = table()
    return a_spec(columns=[*base["columns"], {"name": "seen_on", "type": "DATE", "nullable": True, "definition": None,
                                              "source": "u.seen", "sensitivity": "none"},
                           {"name": "seen_at", "type": "TIMESTAMP", "nullable": True, "definition": None,
                            "source": "u.seen_at", "sensitivity": "none"}],
                  key=["unit_id"], links=[], partition=["unit_id"],
                  time={"as_of": None, "as_at": "loaded_at", "event_time": None}, load_mode="append",
                  dq_checks=list(dq_checks))


def rows(count, seen=None):
    return [{"unit_id": n, "cash_pct": None, "other_pct": None, "label": None, "seen_on": seen, "seen_at": None}
            for n in range(1, count + 1)]


def failed(item, delivery, today=TODAY):
    kept, report = checks.run(with_dates(item), delivery, today)
    assert len(kept) == len(delivery)
    return report["checks"][item["id"]]["rows_failed"], report["rows_flagged"]


@pytest.mark.parametrize("count, expected", [(2, 2), (3, 0), (5, 0), (6, 6), (0, 0)])
def test_a_delivery_outside_its_row_range_fails_every_row_of_it(count, expected):
    assert failed(VOLUME, rows(count)) == (expected, expected)


def test_a_delivery_whose_newest_date_is_too_old_fails_every_row_and_an_edge_day_passes():
    assert failed(FRESH, rows(3, date(2026, 12, 8))) == (0, 0)  # exactly 7 days before
    assert failed(FRESH, rows(3, date(2026, 12, 7))) == (3, 3)  # 8 days before
    mixed = [{**r, "seen_on": d} for r, d in zip(rows(3), [date(2020, 1, 1), "2026-12-14", None])]
    assert failed(FRESH, mixed) == (0, 0)  # the newest of the delivery counts, and text dates read as dates


def test_a_delivery_with_no_date_passes_and_a_timestamp_reads_as_its_day():
    assert failed(FRESH, rows(3, None)) == (0, 0)
    stamped = {**FRESH, "id": "stamp_recent", "column": "seen_at"}
    old = [{**r, "seen_at": datetime(2026, 11, 1, 23, 59)} for r in rows(2)]
    assert failed(stamped, old) == (2, 2)


def test_the_clock_is_the_date_when_none_is_given():
    _, report = checks.run(with_dates(FRESH), rows(2, date(2001, 1, 1)))
    assert report["checks"]["label_date_recent"]["rows_failed"] == 2


@pytest.mark.parametrize("item, message", [
    ({**VOLUME, "on_fail": "exception"}, "whole delivery"),
    ({**VOLUME, "minimum": 6}, "not above"),
    ({**VOLUME, "minimum": -1}, "whole number"),
    ({**VOLUME, "maximum": "5"}, "whole number"),
    ({**VOLUME, "maximum": True}, "whole number"),
    ({**FRESH, "on_fail": "exception"}, "whole delivery"),
    ({**FRESH, "column": "label"}, "DATE"),
    ({**FRESH, "days": 1.5}, "whole number"),
    ({**FRESH, "column": "absent"}, "names a column"),
])
def test_a_delivery_check_that_cannot_run_is_refused(item, message):
    spec = with_dates(item)
    with pytest.raises(Blocked, match=message):
        checks.check(spec, [c["name"] for c in spec["columns"]])
