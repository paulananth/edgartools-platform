"""Stock splits: a split is found where one filing restates a company's share counts by a whole ratio, and each
share count and per-share figure is put on the share basis of today. Every name and number here is invented."""

from __future__ import annotations

import copy
from decimal import Decimal

import pytest
from sqlalchemy import text

from edgar_warehouse.financials import line_items
from edgar_warehouse.silver_writer import database as silver
from edgar_warehouse.silver_writer import derived
from edgar_warehouse.silver_writer.cli import spec_file
from edgar_warehouse.silver_writer.sink import PostgresSink
from edgar_warehouse.silver_writer.writer import land
from tests.integration.test_company_line_item_silver import FOLDER, fact
from tests.integration.test_silver_writer_postgres import RUNTIME, silver_database

TWICE, REVERSE, TAG_ONLY, THIRDS = "0000000011", "0000000012", "0000000013", "0000000014"


def year(company, n, concept, value, unit, accession, filed):
    return fact(company, concept, value, f"{n}-12-31", f"{n}-01-01", unit=unit, accession_number=accession, filed=filed)


def report(company, accession, filed, years: dict, ratio=None):
    """A 10-K: per year shown, diluted and basic share counts and diluted EPS; with `ratio`, a filed split ratio."""
    rows = []
    for n, (shares, eps) in years.items():
        rows += [year(company, n, "WeightedAverageNumberOfDilutedSharesOutstanding", shares, "shares", accession, filed),
                 year(company, n, "WeightedAverageNumberOfSharesOutstandingBasic", shares, "shares", accession, filed),
                 year(company, n, "EarningsPerShareDiluted", eps, "USD/shares", accession, filed),
                 year(company, n, "NetIncomeLoss", 1000, "USD", accession, filed)]
    if ratio is not None:
        rows.append(fact(company, "StockholdersEquityNoteStockSplitConversionRatio1", ratio, filed, unit="pure",
                         accession_number=accession, filed=filed))
    return rows


FACTS = [
    # A 4-for-1 split, first shown restated in the report filed in 2021, then a 2-for-1 shown in 2023.
    *report(TWICE, "0000000011-20-000001", "2020-02-01", {2019: (100, "4.00"), 2018: (100, "3.00"), 2017: (100, "2.00")}),
    *report(TWICE, "0000000011-21-000001", "2021-02-01", {2020: (400, "1.25"), 2019: (400, "1.00"), 2018: (400, "0.75")}),
    *report(TWICE, "0000000011-22-000001", "2022-02-01", {2021: (400, "1.50"), 2020: (400, "1.25"), 2019: (400, "1.00")}),
    *report(TWICE, "0000000011-23-000001", "2023-02-01", {2022: (800, "1.00"), 2021: (800, "0.75"), 2020: (800, "0.625")}),
    # A 1-for-10 reverse split: one year restated (two share counts) and the filed ratio.
    *report(REVERSE, "0000000012-20-000001", "2020-02-01", {2019: (1000, "0.10"), 2018: (1000, "0.05")}),
    *report(REVERSE, "0000000012-21-000001", "2021-02-01", {2020: (100, "1.00"), 2019: (100, "1.00")}, ratio="0.1"),
    # A filed ratio no share count bears out changes nothing.
    *report(TAG_ONLY, "0000000013-20-000001", "2020-02-01", {2019: (300, "2.00"), 2018: (300, "1.00")}, ratio="3"),
    # A 3-for-1 split: a per-share figure divided by 3 does not end.
    *report(THIRDS, "0000000014-20-000001", "2020-02-01", {2019: (100, "1.30"), 2018: (100, "1.20"), 2017: (100, "1.25")}),
    *report(THIRDS, "0000000014-21-000001", "2021-02-01", {2020: (300, "0.50"), 2019: (300, "0.4333333333"),
                                                            2018: (300, "0.40")}),
]


@pytest.fixture(params=["query", "configured"])
def built(postgres, request):
    """The line items built by their SQL query, or by the build their spec declares (`derived.run`)."""
    admin, _ = postgres
    with silver_database(admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        sink = PostgresSink(runtime)
        for name in ("silver-company-fact.yaml", "silver-company-split.yaml", "silver-company-line-item.yaml"):
            silver.register(owner, spec_file(FOLDER / name, None), runtime_role=RUNTIME)
        land(sink, "company_fact", copy.deepcopy(FACTS))
        derived.run(runtime, None, sink, "company_split")
        if request.param == "query":
            line_items.build(runtime, sink)
        else:
            derived.run(runtime, None, sink, "company_line_item")
        with runtime.connect() as conn:
            splits = [dict(r._mapping) for r in conn.execute(text("SELECT * FROM silver.company_split"))]
            rows = {(r.company_key, r.fiscal_year, r.line_item): dict(r._mapping)
                    for r in conn.execute(text("SELECT * FROM silver.company_line_item"))}
        yield splits, rows


def test_a_split_is_a_filing_that_restates_share_counts_by_a_whole_ratio(built):
    splits, _ = built
    found = sorted((s["company_key"], s["accession_number"], s["filed"].isoformat(), s["new_shares"], s["old_shares"],
                    s["restated_facts"], s["tagged"]) for s in splits)
    assert found == [
        (TWICE, "0000000011-21-000001", "2021-02-01", 4, 1, 4, False),
        (TWICE, "0000000011-23-000001", "2023-02-01", 2, 1, 4, False),
        (REVERSE, "0000000012-21-000001", "2021-02-01", 1, 10, 2, True),
        (THIRDS, "0000000014-21-000001", "2021-02-01", 3, 1, 2 * 2, False)]


@pytest.mark.parametrize("fiscal_year, shares, eps, copy", [
    (2017, Decimal(800), Decimal("0.25"), "0000000011-20-000001"),  # filed before both splits: times 8
    (2018, Decimal(800), Decimal("0.375"), "0000000011-21-000001"),  # restated once, before the second: times 2
    (2019, Decimal(800), Decimal("0.5"), "0000000011-22-000001"),
    (2020, Decimal(800), Decimal("0.625"), "0000000011-23-000001"),  # already on today's basis
    (2022, Decimal(800), Decimal("1"), "0000000011-23-000001")])
def test_each_year_is_put_on_today_s_share_basis_from_the_copy_it_reads(built, fiscal_year, shares, eps, copy):
    _, rows = built
    diluted, per_share = rows[(TWICE, fiscal_year, "diluted_shares")], rows[(TWICE, fiscal_year, "eps_diluted")]
    assert (diluted["value"], diluted["accession_number"]) == (shares, copy)  # the filed figure is company_fact's
    assert per_share["value"] == eps
    assert rows[(TWICE, fiscal_year, "net_income")]["value"] == Decimal(1000)  # a currency total is never adjusted


def test_a_reverse_split_divides_share_counts_and_multiplies_per_share_figures(built):
    _, rows = built
    assert (rows[(REVERSE, 2018, "diluted_shares")]["value"], rows[(REVERSE, 2018, "eps_diluted")]["value"]) == (
        Decimal(100), Decimal("0.5"))
    assert rows[(REVERSE, 2019, "diluted_shares")]["value"] == Decimal(100)  # restated: not divided again


def test_a_filed_ratio_with_no_restated_share_count_changes_nothing(built):
    _, rows = built
    assert (rows[(TAG_ONLY, 2018, "diluted_shares")]["value"], rows[(TAG_ONLY, 2018, "eps_diluted")]["value"]) == (
        Decimal(300), Decimal(1))


def test_a_ratio_that_does_not_divide_evenly_is_rounded_to_the_column_s_ten_places(built):
    _, rows = built
    eps = rows[(THIRDS, 2017, "eps_diluted")]
    assert eps["value"] == Decimal("0.4166666667")
