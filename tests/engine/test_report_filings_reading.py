"""The committed report-filing reading on invented SEC submissions documents: each 10-K, 10-Q and 8-K filing, its
amendments and the SEC's variants of these forms, and each Form 3, 4 and 5 with its amendment, become a row with its kind,
dates and items; every other form gives none.
Every name and number here is invented."""
import json

import yaml

from edgar_warehouse.rules.source_engine import SourceEngine
from edgar_warehouse.rules import files

FOLDER = files.sources_root() / "sec.filing"
CONTRACT = yaml.safe_load((FOLDER / "filings.yaml").read_text())
FILINGS = [  # (form, filing date, report date, items)
    ("8-K", "2026-08-20", "2026-08-19", "2.02,9.01"), ("10-Q", "2026-08-10", "2026-06-30", ""),
    ("S-8", "2026-07-01", "", ""), ("8-K/A", "2026-06-15", "2026-06-01", "5.02"),
    ("10-K/A", "2026-04-01", "2025-12-31", ""), ("10-K", "2026-03-01", "2025-12-31", ""),
    ("10-KT", "2025-09-01", "2025-06-30", ""), ("8-K12B", "2025-05-01", "2025-05-01", "3.03"),
    ("4", "2026-02-01", "2026-01-30", ""), ("4/A", "2026-02-05", "2026-01-30", ""), ("3", "2025-11-01", "2025-11-01", ""),
    ("5", "2026-02-14", "2025-12-31", ""), ("144", "2026-02-02", "", ""), ("10-QT", "2025-02-01", "2024-12-31", ""), ("10-KSB", "2000-03-01", "1999-12-31", "")]


def document(cik: str, filings) -> bytes:
    recent = {"accessionNumber": [f"0000000009-26-{n:06d}" for n in range(len(filings))],
              "form": [f[0] for f in filings], "filingDate": [f[1] for f in filings],
              "reportDate": [f[2] for f in filings], "items": [f[3] for f in filings],
              "acceptanceDateTime": [f"{f[1]}T16:05:12.000Z" for f in filings],
              "fileNumber": ["001-99999"] * len(filings), "primaryDocument": [f"doc{n}.htm" for n in range(len(filings))]}
    return json.dumps({"cik": cik, "name": "INVENTED ROCKETS INC", "filings": {"recent": recent}}).encode()


def read(doc: bytes):
    return SourceEngine(CONTRACT).read(doc, context={"observed_at": "2026-09-30T00:00:00+00:00"}).tables.get("filing", [])


def test_each_report_form_is_a_row_with_its_kind_and_amendment_flag_and_other_forms_give_none():
    rows = read(document("9999", FILINGS))
    assert [(r["form"], r["report_kind"], r["amendment"]) for r in rows] == [
        ("8-K", "current", "false"), ("10-Q", "quarterly", "false"), ("8-K/A", "current", "true"),
        ("10-K/A", "annual", "true"), ("10-K", "annual", "false"), ("10-KT", "annual", "false"),
        ("8-K12B", "current", "false"), ("4", "ownership", "false"), ("4/A", "ownership", "true"), ("3", "ownership", "false"),
        ("5", "ownership", "false"), ("10-QT", "quarterly", "false"), ("10-KSB", "annual", "false")]


def test_dates_and_items_are_kept_as_filed_and_an_empty_value_is_null():
    by_form = {r["form"]: r for r in read(document("9999", FILINGS))}
    assert (by_form["8-K"]["filing_date"], by_form["8-K"]["report_date"], by_form["8-K"]["items"]) == ("2026-08-20", "2026-08-19", "2.02,9.01")
    assert by_form["10-Q"]["items"] is None
    assert by_form["10-K"]["primary_document"] is not None


def test_the_cik_is_the_companys_record_key_with_its_zeros_and_each_row_names_its_filing():
    rows = read(document("9999", FILINGS))
    assert {r["cik"] for r in rows} == {"0000009999"}
    assert len({r["accession_number"] for r in rows}) == len(rows)


def test_a_company_with_no_report_forms_has_no_rows():
    assert read(document("8888", [("144", "2026-02-01", "2026-01-30", ""), ("S-8", "2026-07-01", "", "")])) == []
