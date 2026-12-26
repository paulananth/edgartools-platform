"""A business date later than the day its filing was made lands flagged, in every silver table that holds both, whatever
form each date is delivered in; a part larger than its whole is flagged as a number. Invented rows."""
from datetime import date, datetime

import pytest

from bezalel.rules import files
from bezalel.silver_writer import checks
from bezalel.silver_writer.cli import spec_file

FINANCE = files.sources_root()
TABLES = [
    ("sec.ownership/silver-line.yaml", "transaction_date", "filed"),
    ("sec.filing/silver-filing.yaml", "report_date", "filing_date"),
    ("sec.thirteenf.filings/silver-filing.yaml", "report_date", "filing_date"),
]


def date_rule(spec: str, business: str, recorded: str) -> dict:
    rule, = (item for item in spec_file(FINANCE / spec, None)["dq_checks"]
             if item["check"] == "not_after" and item["column"] == business and item["later"] == recorded)
    return rule


@pytest.mark.parametrize(("spec", "business", "recorded"), TABLES)
@pytest.mark.parametrize("filed", [date(2026, 3, 2), "2026-03-02", "20260302"])
def test_only_a_date_after_the_filing_is_flagged(spec, business, recorded, filed):
    rows = [{business: date(2026, 3, 1), recorded: filed}, {business: date(2026, 3, 2), recorded: filed},
            {business: date(2026, 3, 3), recorded: filed}, {business: date(2031, 8, 7), recorded: filed},
            {business: None, recorded: filed}]
    assert checks.TEST_TYPES["not_after"].fails(date_rule(spec, business, recorded), rows, date(2026, 12, 20)) == [2, 3]


@pytest.mark.parametrize(("spec", "business", "recorded"), TABLES)
def test_a_flagged_row_lands(spec, business, recorded):
    # A title, which a Form 4 line's own checks ask for, so only the date is at fault.
    rows = [{business: date(2026, 3, 1), recorded: "20260302", "security_title": "Common Stock"},
            {business: date(2026, 3, 3), recorded: "20260302", "security_title": "Common Stock"}]
    kept, report = checks.run(spec_file(FINANCE / spec, None), rows)
    assert len(kept) == 2 and report["rows_flagged"] == 1
    assert report["checks"][date_rule(spec, business, recorded)["id"]]["rows_failed"] == 1


@pytest.mark.parametrize("spec", ["sec.prospectus/silver-offering.yaml", "sec.registration/silver-offering.yaml"])
def test_a_part_is_compared_with_its_whole_as_a_number(spec):
    rule = date_rule(spec, "over_allotment_shares", "shares_offered")
    rows = [{"over_allotment_shares": 900, "shares_offered": "1000"}, {"over_allotment_shares": "1500", "shares_offered": 1000},
            {"over_allotment_shares": 1000, "shares_offered": 1000}]
    assert checks.TEST_TYPES["not_after"].fails(rule, rows, date(2026, 12, 20)) == [1]


@pytest.mark.parametrize("later", [datetime(2026, 3, 2, 9), "2026-03-02T09:00:00"])
def test_a_moment_later_the_same_day_is_flagged(later):
    rule = {"id": "event_not_after_recorded", "check": "not_after", "column": "event", "later": "recorded"}
    rows = [{"event": datetime(2026, 3, 2, 8), "recorded": later}, {"event": datetime(2026, 3, 2, 9), "recorded": later},
            {"event": datetime(2026, 3, 2, 18), "recorded": later}, {"event": "2026-03-02T18:00:00", "recorded": later}]
    assert checks.TEST_TYPES["not_after"].fails(rule, rows, date(2026, 12, 20)) == [2, 3]


@pytest.mark.parametrize("filed", [date(2026, 3, 2), "2026-03-02", "20260302"])
def test_a_time_on_the_day_of_a_date_bound_is_not_flagged(filed):
    rule = {"id": "event_not_after_filed", "check": "not_after", "column": "event", "later": "filed"}
    rows = [{"event": datetime(2026, 3, 2, 18), "filed": filed}, {"event": "2026-03-03T01:00:00", "filed": filed}]
    assert checks.TEST_TYPES["not_after"].fails(rule, rows, date(2026, 12, 20)) == [1]


def test_a_time_with_a_zone_is_compared_with_one_without():
    rule = {"id": "event_not_after_recorded", "check": "not_after", "column": "event", "later": "recorded"}
    rows = [{"event": "2026-03-02T18:00:00+00:00", "recorded": datetime(2026, 3, 2, 9)},
            {"event": "2026-03-02T08:00:00+00:00", "recorded": datetime(2026, 3, 2, 9)}]
    assert checks.TEST_TYPES["not_after"].fails(rule, rows, date(2026, 12, 20)) == [0]


@pytest.mark.parametrize("later", [2026030200900, "2026030200900"])
def test_whole_numbers_that_look_like_times_compare_as_amounts(later):
    rule = {"id": "count_not_after_bound", "check": "not_after", "column": "count", "later": "bound"}
    rows = [{"count": 2026030290100, "bound": later}, {"count": "2026030200800", "bound": later}]
    assert checks.TEST_TYPES["not_after"].fails(rule, rows, date(2026, 12, 20)) == [0]


def test_an_iso_week_date_orders_as_its_day_and_keeps_a_time_it_states():
    rule = {"id": "event_not_after_recorded", "check": "not_after", "column": "event", "later": "recorded"}
    rows = [{"event": "2026-W10-1", "recorded": "2026-03-02"}, {"event": "2026W10", "recorded": date(2026, 3, 1)},
            {"event": "2026W101T18", "recorded": datetime(2026, 3, 2, 9)}, {"event": "2026W101T08", "recorded": datetime(2026, 3, 2, 9)}]
    assert checks.TEST_TYPES["not_after"].fails(rule, rows, date(2026, 12, 20)) == [1, 2]


def test_a_time_after_a_lowercase_t_is_a_time():
    rule = {"id": "event_not_after_recorded", "check": "not_after", "column": "event", "later": "recorded"}
    rows = [{"event": "2026-03-02t08:00:00", "recorded": "2026-03-02T09:00:00"}, {"event": "2026-03-02t10:00:00", "recorded": "2026-03-02T09:00:00"}]
    assert checks.TEST_TYPES["not_after"].fails(rule, rows, date(2026, 12, 20)) == [1]
