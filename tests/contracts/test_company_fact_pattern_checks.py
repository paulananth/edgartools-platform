"""The company_fact spec states pattern checks for accession number, period and frame; invented values only."""
import yaml

from bezalel.rules import files
from bezalel.silver_writer import checks


def spec():
    return yaml.safe_load((files.INSTALL / "sources" / "sec.company-facts" / "silver-company-fact.yaml").read_text())


def row(**given):
    return {"accession_number": "0000000001-20-000001", "period": "2020-01-01/2020-03-31", "frame": "CY2020Q1", **given}


def failed(rows):
    _, report = checks.run(spec(), rows)
    return {name: found["rows_failed"] for name, found in report["checks"].items()
            if name in {"accession_number_is_10_2_6_digits_joined_by_hyphens", "period_is_a_day_or_a_span", "frame_is_a_calendar_frame"}}


def test_the_spec_checks_run_on_its_columns():
    held = spec()

    checks.check(held, [c["name"] for c in held["columns"]])


def test_valid_values_pass_and_each_wrong_shape_fails_its_check_only():
    rows = [row(), row(period="2020-03-31", frame=None), row(frame="CY2020"), row(frame="CY2020Q1I"),
            row(accession_number="000000000120000001"), row(period="2020-03"), row(frame="FY2020"),
            row(period="2020-01-01/2020-03-31/2020-06-30"), row(frame="")]

    assert failed(rows) == {"accession_number_is_10_2_6_digits_joined_by_hyphens": 1, "period_is_a_day_or_a_span": 2, "frame_is_a_calendar_frame": 1}
