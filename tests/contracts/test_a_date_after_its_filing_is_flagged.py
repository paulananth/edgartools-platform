"""A business date later than the day its filing was made lands flagged, in every silver table that holds both. Invented rows."""
from datetime import date

import pytest

from bezalel.rules import files
from bezalel.silver_writer import checks
from bezalel.silver_writer.cli import spec_file

FINANCE = files.sources_root()


@pytest.mark.parametrize(("spec", "business", "recorded"), [
    ("sec.ownership/silver-line.yaml", "transaction_date", "filed"),
    ("sec.filing/silver-filing.yaml", "report_date", "filing_date"),
    ("sec.thirteenf.filings/silver-filing.yaml", "report_date", "filing_date"),
])
def test_a_date_after_the_filing_is_flagged_and_one_on_or_before_it_is_not(spec, business, recorded):
    rows = [{business: date(2026, 3, 1), recorded: date(2026, 3, 2)}, {business: date(2026, 3, 2), recorded: date(2026, 3, 2)},
            {business: date(2031, 8, 7), recorded: date(2026, 3, 2)}, {business: None, recorded: date(2026, 3, 2)}]
    kept, report = checks.run(spec_file(FINANCE / spec, None), rows)
    failed = {name for name, held in report["checks"].items() if held["rows_failed"]}
    assert len(kept) == 4 and report["rows_flagged"] == 1 and len(failed) == 1
