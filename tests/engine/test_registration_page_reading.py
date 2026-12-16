"""The committed registration reading (ticket 149) on an invented page, from inside a capture snapshot as
`provider.capture` keeps it: the offering terms the cover states and the valuation statement lines, with the
accession number and CIK taken from the snapshot's own metadata. Every name and number here is invented."""
import io
import json
import zipfile

import yaml

from bezalel.rules.source_engine import SourceEngine
from bezalel.rules import files

CONTRACT = yaml.safe_load((files.sources_root() / "sec.registration" / "registration-page.yaml").read_text())

PAGE = ("<html><head><title>Invented Holdings Inc. Form S-1</title></head><body>"
        "<p>Invented Holdings Inc.</p><p>2,500,000 Shares of Common Stock</p>"
        "<p>The initial public offering price is expected to be between $14.00 and $16.00 per share. "
        "We have applied to list on the Nasdaq Capital Market under the symbol \"INVT\".</p>"
        "<p>The underwriters have an option to purchase up to 375,000 additional shares of common stock.</p>"
        "<p>CONSOLIDATED BALANCE SHEETS</p><p>(in thousands)</p>"
        "<table><tr><td></td><td>December 31, 2025</td><td></td><td>December 31, 2024</td></tr>"
        "<tr><td>Cash and cash equivalents</td><td>$</td><td>1,234</td><td>$</td><td>987</td></tr>"
        "<tr><td>Total assets</td><td>$</td><td>9,000</td><td>$</td><td>(56</td><td>)</td></tr>"
        "<tr><td>Prepaid expenses</td><td>3</td><td>4</td></tr></table>"
        "<p>CONSOLIDATED STATEMENTS OF OPERATIONS</p>"
        "<table><tr><td></td><td>2025</td><td>2024</td></tr>"
        "<tr><td>Revenues</td><td>$ 5,000</td><td>$ 4,000</td></tr>"
        "<tr><td>Net loss</td><td>(2,000)</td><td>(1,500)</td></tr></table></body></html>")


def snapshot(page: str, metadata: dict) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("metadata.json", json.dumps(metadata))
        archive.writestr("payload", page.encode())
    return out.getvalue()


def read(page: str = PAGE):
    metadata = {"scope": {"accession": "0000000000-26-000001", "cik": "0000000001"},
                "captured_at": "2026-10-30T11:27:18.747439+00:00"}
    return SourceEngine(CONTRACT).read(snapshot(page, metadata)).tables


def test_the_cover_terms_are_found_and_the_snapshot_names_the_filing():
    (offering,) = read()["offering"]
    assert (offering["accession_number"], offering["cik"]) == ("0000000000-26-000001", "0000000001")
    assert offering["captured_at"] == "2026-10-30T11:27:18.747439+00:00"  # the moment the snapshot was taken
    assert (offering["shares_offered"], offering["price_low"], offering["price_high"]) == ("2500000", "14.00", "16.00")
    assert (offering["ticker"], offering["exchange"], offering["over_allotment_shares"]) == ("INVT", "Nasdaq Capital Market", "375000")
    assert offering["price_fixed"] is None  # a range, not a fixed price


def test_a_cover_that_states_nothing_gives_empty_terms_not_zero():
    (offering,) = read("<html><body><p>Invented Holdings Inc.</p></body></html>")["offering"]
    assert [offering[k] for k in ("shares_offered", "price_low", "ticker", "exchange", "over_allotment_shares")] == [None] * 5


def numbers(tables, statement):
    found = {}
    for n in range(1, 5):
        for row in tables[f"{statement}_number_{n}"]:
            found[row["label"], row["period_heading"]] = row
    return found


def test_each_statement_gets_its_own_line_items_one_row_for_each_number():
    tables = read()
    balance, income = numbers(tables, "balance_sheet"), numbers(tables, "income_statement")
    assert {label for label, _ in balance} == {"Cash and cash equivalents", "Total assets"}  # prepaid is no line item
    assert {label for label, _ in income} == {"Revenues", "Net loss"}
    assert numbers(tables, "cash_flow") == {}
    cash = balance["Cash and cash equivalents", "December 31, 2025"]
    assert (cash["line_item"], cash["scale"], cash["period_year"], cash["period_end"], cash["amount"]) == (
        "cash", "thousands", "2025", "2025-12-31", "1234")
    assert balance["Cash and cash equivalents", "December 31, 2024"]["amount"] == "987"
    assert balance["Total assets", "December 31, 2024"]["amount"] == "-56"  # in brackets
    assert (income["Revenues", "2025"]["amount"], income["Revenues", "2024"]["amount"], income["Revenues", "2025"]["period_end"]) == ("5000", "4000", None)
    assert (income["Net loss", "2025"]["line_item"], income["Net loss", "2025"]["amount"], income["Net loss", "2024"]["amount"]) == ("net_income", "-2000", "-1500")
    assert len(balance) == 4 and len(income) == 4  # a row with two numbers gives no third or fourth cell


def test_a_cash_flow_line_goes_to_the_cash_flow_table_only():
    page = ("<html><body><p>CONSOLIDATED STATEMENTS OF CASH FLOWS</p><table><tr><td></td><td>2025</td></tr>"
            "<tr><td>Stock-based compensation</td><td>12</td></tr></table></body></html>")
    tables = read(page)
    assert [row["line_item"] for row in tables["cash_flow_number_1"]] == ["stock_based_compensation"]
    assert tables["balance_sheet_number_1"] == [] and tables["income_statement_number_1"] == []


def test_a_table_whose_heading_rows_name_no_year_gives_the_period_as_not_stated():
    page = ("<html><body><p>CONSOLIDATED BALANCE SHEETS</p><table><tr><td></td><td>Actual</td></tr>"
            "<tr><td>Total assets</td><td>9,000</td></tr></table></body></html>")
    (line,) = read(page)["balance_sheet_number_1"]
    assert (line["period_heading"], line["period_year"], line["amount"]) == ("not stated", None, "9000")


def test_a_heading_with_an_abbreviated_month_and_a_single_digit_day_gives_its_date():
    page = ("<html><body><p>CONSOLIDATED BALANCE SHEETS</p><table><tr><td></td><td>Sept. 5, 2025</td><td>Mar 31, 2024</td></tr>"
            "<tr><td>Total assets</td><td>9,000</td><td>8,000</td></tr></table></body></html>")
    tables = read(page)
    ends = {row["amount"]: row["period_end"] for name in ("balance_sheet_number_1", "balance_sheet_number_2") for row in tables[name]}
    assert ends == {"9000": "2025-09-05", "8000": "2024-03-31"}


def test_two_cells_of_one_row_with_the_same_amount_and_no_stated_heading_are_two_rows():
    page = ("<html><body><p>CONSOLIDATED BALANCE SHEETS</p><table><tr><td></td><td>Actual</td><td>Pro forma</td></tr>"
            "<tr><td>Total assets</td><td>5</td><td>5</td></tr></table></body></html>")
    tables = read(page)

    rows = [(n, row["cell_number"], row["period_heading"], row["amount"]) for n in range(1, 5) for row in tables[f"balance_sheet_number_{n}"]]
    assert rows == [(1, 1, "not stated", "5"), (2, 2, "not stated", "5")]
