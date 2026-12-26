"""Ticket 47: silver's `company_measure`, built by its spec's build over `company_line_item` from
measures.yaml, one row per company, measure, fiscal year and window. Every name
and number here is invented."""

from __future__ import annotations

import copy
import shutil
from decimal import Decimal

import pytest
from sqlalchemy import text

from bezalel.rules import files
from bezalel.silver_writer import database as silver
from bezalel.silver_writer import derived
from bezalel.silver_writer.cli import spec_file
from bezalel.silver_writer.sink import PostgresSink
from bezalel.silver_writer.writer import land
from tests.integration.test_company_line_item_silver import fact
from tests.integration.test_silver_writer_postgres import RUNTIME, silver_database
from tests.support.patching import checked

FOLDER = files.sources_root() / "sec.company-facts"
(GROWING, LOSS, STATUTORY, NO_PLACE, NO_RATE, BANK, UNMASTERED, EUROS, MOVED, TWO_ENDS, GAP, MIXED_PARTS, THIRDS,
 ANTARCTIC, HALF_PRICED, EMPTY_CASH) = (f"{n:010d}" for n in range(1, 17))
# The edges of the financial-services SIC ranges, 6000-6199 and 6300-6411, and the codes just outside them.
EDGES = {sic: f"{n:010d}" for n, sic in enumerate(("5999", "6000", "6199", "6200", "6411", "6412"), start=101)}
# Each company's SIC and place of incorporation, as its Company master holds them; UNMASTERED has none.
COMPANIES = {GROWING: ("3571", "DE"), LOSS: ("3571", "DE"), STATUTORY: ("3571", "DE"), NO_PLACE: ("3571", None),
             NO_RATE: ("3571", "1F"), BANK: ("6022", "DE"), EUROS: ("3571", "DE"), MOVED: ("3571", "DE"),
             TWO_ENDS: ("3571", "DE"), GAP: ("3571", "DE"), MIXED_PARTS: ("3571", "DE"), THIRDS: ("3571", "DE"),
             ANTARCTIC: ("3571", "B8"), HALF_PRICED: ("3571", "DE"), EMPTY_CASH: ("3571", "DE"),
             **{key: (sic, "DE") for sic, key in EDGES.items()}}  # DE: Delaware, a US state (US-DE)  # B8 is Antarctica, which ISO 3166 holds as a region


def line(company, year, item, value, currency="USD", end=None):
    return {"company_key": company, "line_item": item, "statement": "income_statement", "fiscal_year": year, "period_start": None,
            "period_end": end or f"{year}-12-31", "line_item_amount": str(value), "unit": currency or "shares",
            "currency": currency, "taxonomy": "us-gaap", "concept": "Invented",
            "accession_number": f"{company}-{year % 100:02d}-000001", "filed": f"{year + 1}-02-01", "computed": False, "basis": None, "industry_kind": None,
            "revenue_quality_check": False,
            "null_reason": None, "rule_version": "invented"}


def year(company, fiscal_year, end=None, **items):
    return [line(company, fiscal_year, item, value, end=end) for item, value in items.items()]


LINES = [
    # Growth of 10% a year; returns on the average and the beginning balance; ROIC on its own tax rate.
    *year(GROWING, 2021, revenue=100, net_income=5, book_value=50),
    *year(GROWING, 2022, revenue=110),
    *year(GROWING, 2023, revenue=121),
    *year(GROWING, 2024, revenue="133.1", net_income=10, book_value=80, total_debt=40, cash=20, ocf=30, capex=10),
    *year(GROWING, 2025, revenue="146.41", gross_profit="58.564", net_income=12, book_value=120, current_assets=50,
          operating_income=100, pretax_income=80, income_tax=20, total_debt=60, cash=30, ocf=40, capex=15),
    line(GROWING, 2025, "shares_outstanding", 10, currency=None),
    # A negative denominator, and growth from a loss.
    *year(LOSS, 2024, net_income=-3),
    *year(LOSS, 2025, net_income=4, book_value=-10, total_debt=5),
    # A loss before tax: ROIC takes the country's statutory rate.
    *year(STATUTORY, 2024, total_debt=50, book_value=50, cash=0),
    *year(STATUTORY, 2025, operating_income=100, pretax_income=-20, income_tax=2, total_debt=50, book_value=50, cash=0),
    *year(NO_PLACE, 2025, operating_income=10, pretax_income=0, income_tax=0),
    *year(NO_RATE, 2025, operating_income=10, pretax_income=-1, income_tax=0),
    *year(ANTARCTIC, 2025, operating_income=10, pretax_income=-1, income_tax=0),
    *year(BANK, 2025, revenue=100, gross_profit=40, net_income=10),
    *year(UNMASTERED, 2025, revenue=100, gross_profit=40, net_income=10),
    *year(EUROS, 2025, revenue=100),
    line(EUROS, 2025, "gross_profit", 40, currency="EUR"),
    # A year with no annual period: the year end moved from December to June, or a year held two annual
    # periods, or neither.
    *year(MOVED, 2021, revenue=100),
    *year(MOVED, 2023, end="2023-06-30", revenue=120),
    *year(TWO_ENDS, 2021, revenue=100),
    *year(TWO_ENDS, 2023, revenue=120),
    *year(GAP, 2021, revenue=100),
    *year(GAP, 2023, revenue=120),
    # A tax rate that does not end: one third.
    *year(THIRDS, 2025, operating_income=100, pretax_income=3, income_tax=1, total_debt=50, book_value=50, cash=0),
    # A computed input whose parts are in two currencies: free cash flow, and invested capital.
    *year(MIXED_PARTS, 2024, revenue=100, ocf=30, total_debt=50, book_value=50, cash=0, operating_income=10,
          pretax_income=8, income_tax=2),
    *year(MIXED_PARTS, 2025, revenue=100, ocf=30, total_debt=50, book_value=50, operating_income=10,
          pretax_income=8, income_tax=2),
    line(MIXED_PARTS, 2024, "capex", 10, currency="EUR"),
    line(MIXED_PARTS, 2025, "capex", 10),
    line(MIXED_PARTS, 2025, "cash", 5, currency="EUR"),
    # Invested capital whose debt has a currency and whose equity and cash have none.
    *year(HALF_PRICED, 2025, operating_income=10, pretax_income=8, income_tax=2, total_debt=50),
    line(HALF_PRICED, 2025, "book_value", 50, currency=None),
    line(HALF_PRICED, 2025, "cash", 0, currency=None),
    # A line item held with its null reason and no figure.
    *year(EMPTY_CASH, 2025, operating_income=10, pretax_income=8, income_tax=2, total_debt=50, book_value=50),
    line(EMPTY_CASH, 2025, "cash", 0) | {"line_item_amount": None, "null_reason": "no concept filed"},
    *[row for key in EDGES.values() for row in year(key, 2025, revenue=100, gross_profit=40)],
]
FACTS = [fact(TWO_ENDS, "Revenues", 110, "2023-06-30", "2022-07-01"),
         fact(TWO_ENDS, "Revenues", 120, "2023-12-31", "2023-01-01"),
         # A year end that passed, and a year still to come when it was filed: the second is no annual period.
         fact(GAP, "Revenues", 90, "2022-06-30", "2021-07-01"),
         fact(GAP, "Revenues", 95, "2022-12-31", "2022-01-01") | {"filed": "2022-03-01", "accession_number": "0000000001-22-000001"}]


@pytest.fixture
def built(postgres, monkeypatch):
    admin, _ = postgres
    asked = []

    def masters(mdm, source_code, keys, fields):  # each key's Company master, as MDM holds them
        assert (source_code, fields) == ("sec.company.v1", ["sic", "state_of_incorporation"])
        asked.append(keys)
        return {k: dict(zip(fields, COMPANIES[k])) for k in keys if k in COMPANIES}

    monkeypatch.setattr(derived, "masters", masters)
    with silver_database(admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        sink = PostgresSink(runtime)
        for name in ("silver-company-fact.yaml", "silver-stock-split.yaml", "silver-company-line-item.yaml",
                     "silver-company-measure.yaml",
                     "silver-company-measure-input.yaml"):
            silver.register(owner, spec_file(FOLDER / name, None), runtime_role=RUNTIME)
        land(sink, "company_fact", copy.deepcopy(FACTS))
        land(sink, "company_line_item", copy.deepcopy(LINES))
        landed = derived.run(runtime, object(), sink, "company_measure", together=True, every=True)
        result = landed["company_measure"]
        with runtime.connect() as conn:
            rows = [dict(r._mapping) for r in conn.execute(text("SELECT * FROM silver.company_measure"))]
            inputs = [dict(r._mapping) for r in conn.execute(text("SELECT * FROM silver.company_measure_input"))]
        assert landed["company_measure_input"]["inserted"] == len(inputs)
        read = {}
        for r in inputs:
            read.setdefault((r["company_key"], r["measure"], r["fiscal_year"], r["window_years"]), {})[
                (r["role"], r["part"])] = r
        yield result, asked, {(r["company_key"], r["measure"], r["fiscal_year"], r["window_years"]): r | {
            "inputs": read.get((r["company_key"], r["measure"], r["fiscal_year"], r["window_years"]), {})} for r in rows}


def got(rows, company, measure, fiscal_year, window=1):
    row = rows[(company, measure, fiscal_year, window)]
    return row["measure_value"], row["null_reason"]


def test_one_row_per_company_measure_fiscal_year_and_window(built):
    result, asked, rows = built
    definitions = files.load(FOLDER / "measures.yaml")
    per_year = (len(definitions["ratios"]) + 2 * len(definitions["returns"])
                + len(definitions["growth_series"]) * len(definitions["growth_windows"]))
    years = {(r["company_key"], r["fiscal_year"]) for r in LINES}
    assert result["inserted"] == len(rows) == per_year * len(years)
    assert asked == [{k for k, _ in years}]
    assert {r["definition_version"] for r in rows.values()} == {definitions["version"]}


def test_a_ratio_and_its_reasons(built):
    _, _, rows = built
    assert got(rows, GROWING, "gross_margin", 2025) == (Decimal("0.4"), None)
    assert got(rows, GROWING, "current_ratio", 2025) == (None, "no concept filed")
    assert got(rows, EUROS, "gross_margin", 2025) == (None, "mixed currencies")
    assert got(rows, LOSS, "debt_to_equity", 2025) == (None, "denominator zero or negative")
    per_share = rows[(GROWING, "book_value_per_share", 2025, 1)]
    assert (per_share["measure_value"], per_share["currency"]) == (Decimal(12), "USD")
    assert rows[(GROWING, "gross_margin", 2025, 1)]["currency"] is None
    margin = rows[(GROWING, "gross_margin", 2025, 1)]["inputs"]
    revenue = margin[("revenue", "figure")]
    assert (revenue["input_fiscal_year"], revenue["input_value"], revenue["concept"], revenue["accession_number"]) == (
        2025, Decimal("146.41"), "Invented", f"{GROWING}-25-000001")


def test_the_statement_format_decides_what_is_meaningful(built):
    _, _, rows = built
    assert {sic: got(rows, key, "gross_margin", 2025) for sic, key in EDGES.items()} == {
        "5999": (Decimal("0.4"), None), "6000": (None, "not meaningful for financial services"),
        "6199": (None, "not meaningful for financial services"), "6200": (Decimal("0.4"), None),
        "6411": (None, "not meaningful for financial services"), "6412": (Decimal("0.4"), None)}
    assert got(rows, BANK, "gross_margin", 2025) == (None, "not meaningful for financial services")
    assert got(rows, BANK, "roic_average", 2025) == (None, "not meaningful for financial services")
    assert got(rows, BANK, "net_margin", 2025) == (Decimal("0.1"), None)
    assert got(rows, UNMASTERED, "gross_margin", 2025) == (None, "statement format unknown")
    assert got(rows, UNMASTERED, "net_margin", 2025) == (Decimal("0.1"), None)


def test_returns_on_the_average_and_the_beginning_balance(built):
    _, _, rows = built
    assert got(rows, GROWING, "roe_average", 2025) == (Decimal("0.12"), None)
    assert got(rows, GROWING, "roe_beginning", 2025) == (Decimal("0.15"), None)
    assert got(rows, GROWING, "roe_average", 2021) == (None, "missing year")
    assert got(rows, GROWING, "roa_average", 2025) == (None, "no concept filed")


def test_roic_after_tax_on_its_own_rate_or_the_statutory_rate(built):
    _, _, rows = built
    # 100 x (1 - 20/80) over debt + equity - cash: 150 at the year's end, 100 at its beginning.
    assert got(rows, GROWING, "roic_average", 2025) == (Decimal("0.6"), None)
    assert got(rows, GROWING, "roic_beginning", 2025) == (Decimal("0.75"), None)
    assert rows[(GROWING, "roic_beginning", 2025, 1)]["inputs"][("return", "tax_rate")]["basis"] == "filed"
    pin = files.load(FOLDER / "silver-company-measure.yaml")["build"]["values"]["tax_rate"]["from"]
    rate = next(Decimal(r["value"]) for r in files.published_reference(pin) if r["code"] == "US:2025") / 100
    assert got(rows, STATUTORY, "roic_beginning", 2025) == (round(1 - rate, 10), None)
    assert rows[(STATUTORY, "roic_beginning", 2025, 1)]["inputs"][("return", "tax_rate")]["basis"] == "statutory: US"
    assert got(rows, NO_PLACE, "roic_average", 2025) == (None, "no country of incorporation")
    assert got(rows, NO_RATE, "roic_average", 2025) == (None, "no statutory rate for the country and year")
    assert got(rows, ANTARCTIC, "roic_average", 2025) == (None, "no statutory rate for the country and year")


def test_each_figure_a_measure_read_is_a_row_with_the_parts_a_computed_input_was_made_from(built):
    _, _, rows = built
    filing = {year: f"{GROWING}-{year % 100:02d}-000001" for year in (2022, 2024, 2025)}

    def part(year, value, computed=False):
        return (year, Decimal(value), "computed" if computed else "Invented", None if computed else filing[year], None)

    def held(measure, window=1):
        return {k: (r["input_fiscal_year"], r["input_value"], r["concept"], r["accession_number"], r["basis"])
                for k, r in rows[(GROWING, measure, 2025, window)]["inputs"].items()}

    # 100 x (1 - 20/80) over debt + equity - cash: 60 + 120 - 30 this year, 40 + 80 - 20 the year before.
    assert held("roic_average") == {
        ("return", "figure"): part(2025, 75, computed=True),
        ("return", "operating_income"): part(2025, 100), ("return", "pretax_income"): part(2025, 80),
        ("return", "income_tax"): part(2025, 20), ("return", "tax_rate"): (2025, Decimal("0.25"), None, None, "filed"),
        ("balance", "figure"): part(2025, 150, computed=True), ("balance", "total_debt"): part(2025, 60),
        ("balance", "book_value"): part(2025, 120), ("balance", "cash"): part(2025, 30),
        ("prior_balance", "figure"): part(2024, 100, computed=True), ("prior_balance", "total_debt"): part(2024, 40),
        ("prior_balance", "book_value"): part(2024, 80), ("prior_balance", "cash"): part(2024, 20)}
    assert held("revenue_cagr", 3) == {("start", "figure"): part(2022, 110), ("end", "figure"): part(2025, "146.41")}
    # A ratio's roles are the line items it divides; a missing one is no row.
    assert held("current_ratio") == {("current_assets", "figure"): part(2025, 50)}
    # A part held with no figure is no row, nor is the input it leaves uncomputed.
    empty = {k for k in rows[(EMPTY_CASH, "roic_beginning", 2025, 1)]["inputs"] if k[0] == "balance"}
    assert empty == {("balance", "total_debt"), ("balance", "book_value")}


def test_a_tax_rate_that_does_not_end_is_stored_to_ten_places(built):
    _, _, rows = built
    rate = rows[(THIRDS, "roic_beginning", 2025, 1)]["inputs"][("return", "tax_rate")]
    assert (rate["input_value"], rate["basis"]) == (Decimal("0.3333333333"), "filed")


def test_growth_over_exactly_n_years(built):
    _, _, rows = built
    assert got(rows, GROWING, "revenue_cagr", 2025, 1) == (Decimal("0.1"), None)
    assert got(rows, GROWING, "revenue_cagr", 2025, 3) == (Decimal("0.1"), None)
    assert got(rows, GROWING, "net_income_cagr", 2025, 1) == (Decimal("0.2"), None)
    assert got(rows, GROWING, "fcf_cagr", 2025, 1) == (Decimal("0.25"), None)  # (40 - 15) / (30 - 10)
    assert got(rows, GROWING, "revenue_cagr", 2025, 10) == (None, "missing year")
    assert got(rows, GROWING, "book_value_cagr", 2023, 1) == (None, "no concept filed")
    assert got(rows, LOSS, "net_income_cagr", 2025, 1) == (None, "not meaningful")


def test_a_gap_where_the_year_end_moved_is_a_changed_fiscal_year(built):
    _, _, rows = built
    assert got(rows, MOVED, "revenue_cagr", 2023, 1) == (None, "fiscal year changed")
    assert got(rows, TWO_ENDS, "revenue_cagr", 2023, 1) == (None, "fiscal year changed")
    assert got(rows, GAP, "revenue_cagr", 2023, 1) == (None, "missing year")
    assert got(rows, GAP, "revenue_cagr", 2023, 3) == (None, "missing year")


def test_a_computed_input_in_two_currencies_says_so(built):
    _, _, rows = built
    assert got(rows, MIXED_PARTS, "fcf_margin", 2024) == (None, "mixed currencies")
    assert got(rows, MIXED_PARTS, "fcf_margin", 2025) == (Decimal("0.2"), None)
    assert got(rows, MIXED_PARTS, "fcf_cagr", 2025, 1) == (None, "mixed currencies")  # the start year's
    assert got(rows, MIXED_PARTS, "roic_beginning", 2025) == (None, "mixed currencies")  # this year's capital
    assert got(rows, HALF_PRICED, "roic_average", 2025) == (None, "mixed currencies")
    read = rows[(MIXED_PARTS, "fcf_margin", 2025, 1)]["inputs"]
    capex = read[("fcf", "capex")]
    assert read[("fcf", "figure")]["concept"] == "computed"
    assert (capex["input_value"], capex["concept"], capex["accession_number"]) == (
        Decimal(10), "Invented", f"{MIXED_PARTS}-25-000001")


def test_a_changed_ratio_changes_the_measure(postgres, monkeypatch, tmp_path):
    """measures.yaml is the build's configuration: gross margin over net income instead of gross profit is GROWING's
    12 / 146.41 in 2025, with no code changed."""
    folder = tmp_path / "sec.company-facts"
    shutil.copytree(FOLDER, folder)
    definitions = folder / "measures.yaml"
    ratio = "{measure: gross_margin, numerator: gross_profit, denominator: revenue}"
    assert ratio in definitions.read_text()
    definitions.write_text(definitions.read_text().replace(ratio, ratio.replace("gross_profit", "net_income")))
    checked(monkeypatch, derived, "masters", lambda mdm, source_code, keys, fields: {
        k: dict(zip(fields, COMPANIES[k])) for k in keys if k in COMPANIES})
    admin, _ = postgres
    with silver_database(admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        for name in ("silver-company-fact.yaml", "silver-stock-split.yaml", "silver-company-line-item.yaml"):
            silver.register(owner, spec_file(FOLDER / name, None), runtime_role=RUNTIME)
        silver.register(owner, spec_file(folder / "silver-company-measure.yaml", None), runtime_role=RUNTIME)
        sink = PostgresSink(runtime)
        land(sink, "company_fact", copy.deepcopy(FACTS))
        land(sink, "company_line_item", copy.deepcopy(LINES))
        derived.run(runtime, object(), sink, "company_measure", every=True)
        with runtime.connect() as conn:
            margin = conn.execute(text("SELECT measure_value, null_reason FROM silver.company_measure WHERE company_key = :c "
                                       "AND measure = 'gross_margin' AND fiscal_year = 2025"), {"c": GROWING}).one()
    assert tuple(margin) == (Decimal("0.0819616146"), None)
