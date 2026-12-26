"""Silver's `company_line_item`, built from the facts in `company_fact` by line-items.yaml's lists, one row per company,
line item and fiscal year. Every name and number here is invented."""

from __future__ import annotations

import copy
import shutil
from decimal import Decimal

import pytest
from sqlalchemy import text

from bezalel.control_contract import Blocked
from bezalel.rules import files
from bezalel.silver_writer import database as silver
from bezalel.silver_writer import derived
from bezalel.silver_writer.cli import spec_file
from bezalel.silver_writer.sink import PostgresSink
from bezalel.silver_writer.writer import land
from tests.integration.test_silver_writer_postgres import RUNTIME, silver_database

FOLDER = files.sources_root() / "sec.company-facts"
US, EU, MARCH, NEXT = "0000000001", "0000000003", "0000000002", "0000000004"
SMALL, GOODS = "0000000005", "0000000006"
INSURER, SERVICES, NEGATIVE, OTHER_FILING = "0000000007", "0000000008", "0000000009", "0000000010"
PARTS, WIDE_PARTS, BELOW_ZERO = "0000000011", "0000000012", "0000000013"


def fact(company, concept, value, end, start=None, *, taxonomy="us-gaap", unit="USD", accession_number="0000000001-26-000001",
         filed="2026-02-01", form="10-K"):
    return {"company_key": company, "taxonomy": taxonomy, "concept": concept, "unit": unit,
            "currency": unit.split("/")[0] if unit[:3].isupper() and unit[:3] != "pur" else None,
            "period": f"{start}/{end}" if start else end, "period_start": start, "period_end": end,
            "reported_amount": str(value), "accession_number": accession_number, "filed": filed, "form": form,
            "fiscal_year_filed": None, "fiscal_period_filed": None, "frame": None}


def year_2025(company, concept, value, **kw):
    return fact(company, concept, value, "2025-12-31", "2025-01-01", **kw)


def balance_2025(company, concept, value, **kw):
    return fact(company, concept, value, "2025-12-31", **kw)


FACTS = [
    # Goods and services together are one total: neither part alone takes its place.
    year_2025(PARTS, "SalesRevenueGoodsNet", 700),
    year_2025(PARTS, "SalesRevenueServicesNet", 300),
    year_2025(PARTS, "InterestAndDividendIncomeOperating", 3),
    year_2025(WIDE_PARTS, "SalesRevenueGoodsNet", 700),
    year_2025(WIDE_PARTS, "SalesRevenueServicesNet", 1500),
    year_2025(BELOW_ZERO, "Revenues", -100),
    year_2025(BELOW_ZERO, "RevenueFromContractWithCustomerExcludingAssessedTax", 3),
    # An insurer's premiums stay its revenue beside a small sale of goods.
    year_2025(INSURER, "PremiumsEarnedNet", 1000),
    year_2025(INSURER, "SalesRevenueGoodsNet", 5),
    # Services sales alone are revenue too.
    year_2025(SERVICES, "SalesRevenueServicesNet", 700),
    year_2025(SERVICES, "InterestAndDividendIncomeOperating", 3),
    # A negative figure is over twice no figure.
    year_2025(NEGATIVE, "Revenues", -100),
    year_2025(NEGATIVE, "RevenueFromContractWithCustomerExcludingAssessedTax", -90),
    # Only a total of the same filing takes the figure's place.
    year_2025(OTHER_FILING, "Revenues", 400, accession_number="0000000001-27-000009", filed="2027-02-01"),
    year_2025(OTHER_FILING, "RevenueFromContractWithCustomerExcludingAssessedTax", 1000),
    # A total filed for the year more than twice the list's first is the year's revenue, and gross profit reads it.
    year_2025(SMALL, "Revenues", 100),
    year_2025(SMALL, "RevenueFromContractWithCustomerExcludingAssessedTax", 1000),
    year_2025(SMALL, "CostOfGoodsAndServicesSold", 400),
    # Goods sales alone are the revenue, ahead of a bank's concept.
    year_2025(GOODS, "SalesRevenueGoodsNet", 700),
    year_2025(GOODS, "InterestAndDividendIncomeOperating", 3),
    # Revenue: the first concept present in the list, flagged when a later one is larger.
    year_2025(US, "RevenueFromContractWithCustomerExcludingAssessedTax", 500),
    year_2025(US, "SalesRevenueNet", 520),
    fact(US, "Revenues", 130, "2025-12-31", "2025-10-01"),  # a quarter is never the year's
    # Net income: the latest-filed copy wins.
    year_2025(US, "NetIncomeLoss", 10),
    year_2025(US, "NetIncomeLoss", 12, accession_number="0000000001-27-000001", filed="2027-02-01"),
    # A proxy statement's pay table, filed later, tags net income in millions and unscaled: never the year's figure.
    year_2025(US, "NetIncomeLoss", "0.000012", accession_number="0000000001-27-000002", filed="2027-04-01", form="DEF 14A"),
    # A figure only a proxy or information statement files is no figure of the statements.
    year_2025(US, "IncomeTaxExpenseBenefit", 3, accession_number="0000000001-27-000003", filed="2027-04-02", form="PRE 14C"),
    # Book value: computed, equity including NCI less NCI.
    balance_2025(US, "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", 100),
    balance_2025(US, "MinorityInterest", 10),
    # Gross profit: revenue's value less the first cost concept present.
    year_2025(US, "CostOfGoodsAndServicesSold", 300),
    # Total debt: a required leg plus an optional one, its first present concept.
    balance_2025(US, "LongTermDebt", "50.5"),
    balance_2025(US, "CommercialPaper", 5),
    # Liabilities: the computed terms are in two units, so nothing.
    balance_2025(US, "LiabilitiesAndStockholdersEquity", 1000, unit="EUR", accession_number="0000000001-26-000009",
                 filed="2026-01-01"),
    # A period that ends after its filing (an amount for a year still to come) opens no fiscal year.
    fact(US, "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearThree", 9, "2028-12-31", "2028-01-01"),
    # Cash: one copy filed in two units keeps the unit its filing uses most.
    balance_2025(US, "CashAndCashEquivalentsAtCarryingValue", 70),
    balance_2025(US, "CashAndCashEquivalentsAtCarryingValue", 65, unit="EUR"),
    # Shares outstanding: the cover-page count of the year's own annual report, at its own date, flagged;
    # never one filed in another form.
    fact(US, "EntityCommonStockSharesOutstanding", 7, "2026-01-20", taxonomy="dei", unit="shares"),
    fact(US, "EntityCommonStockSharesOutstanding", 8, "2026-04-20", taxonomy="dei", unit="shares",
         accession_number="0000000001-26-000005", filed="2026-04-30", form="10-Q"),
    # A year ending in March is the previous year's (Compustat FYEAR); the annual
    # report's own year wins over a later period seen only in another form.
    fact(MARCH, "Revenues", 40, "2025-03-31", "2024-04-01", accession_number="0000000002-25-000001", filed="2025-05-01"),
    fact(MARCH, "Assets", 90, "2025-03-31", accession_number="0000000002-25-000001", filed="2025-05-01"),
    fact(MARCH, "Revenues", 41, "2025-05-31", "2024-06-01", accession_number="0000000002-25-000002", filed="2025-07-01",
         form="8-K"),
    # An IFRS filer, with a stray us-gaap fact in the same filing.
    year_2025(EU, "Revenue", 200, taxonomy="ifrs-full", unit="EUR", accession_number="0000000003-26-000001"),
    year_2025(EU, "ProfitLoss", 20, taxonomy="ifrs-full", unit="EUR", accession_number="0000000003-26-000001"),
    year_2025(EU, "Revenues", 999, unit="EUR", accession_number="0000000003-26-000001"),
    # Cover-page counts: the amendment of a year's annual report wins (filed later); a count filed in the
    # next year's report, even dated on this year's end, is never this year's; of two in one report, the later.
    year_2025(NEXT, "Revenues", 100, accession_number="0000000004-26-000001"),
    year_2025(NEXT, "CostOfRevenue", 60, accession_number="0000000004-26-000001"),
    fact(NEXT, "EntityCommonStockSharesOutstanding", 7, "2026-01-20", taxonomy="dei", unit="shares",
         accession_number="0000000004-26-000001"),
    year_2025(NEXT, "Revenues", 100, accession_number="0000000004-26-000002", filed="2026-03-01", form="10-K/A"),
    fact(NEXT, "EntityCommonStockSharesOutstanding", 9, "2026-02-20", taxonomy="dei", unit="shares",
         accession_number="0000000004-26-000002", filed="2026-03-01", form="10-K/A"),
    fact(NEXT, "Revenues", 120, "2026-12-31", "2026-01-01", accession_number="0000000004-27-000001", filed="2027-02-01"),
    fact(NEXT, "CostOfRevenue", 70, "2026-12-31", "2026-01-01", accession_number="0000000004-27-000001", filed="2027-02-01"),
    year_2025(NEXT, "Revenues", 100, accession_number="0000000004-27-000001", filed="2027-02-01"),
    balance_2025(NEXT, "EntityCommonStockSharesOutstanding", 99, taxonomy="dei", unit="shares",
                 accession_number="0000000004-27-000001", filed="2027-02-01"),
    fact(NEXT, "EntityCommonStockSharesOutstanding", 50, "2027-01-10", taxonomy="dei", unit="shares",
         accession_number="0000000004-27-000001", filed="2027-02-01"),
    fact(NEXT, "EntityCommonStockSharesOutstanding", 51, "2027-01-15", taxonomy="dei", unit="shares",
         accession_number="0000000004-27-000001", filed="2027-02-01"),
]


# Filed in June for a year that ended in December: what the company expected, never that year's figure.
FACTS.append(year_2025(US, "PaymentsForRepurchaseOfCommonStock", 9, accession_number="0000000001-25-000007", filed="2025-06-01"))


# A depreciation figure that leaves amortisation out, filed under the international standard.
FACTS.append(year_2025(EU, "DepreciationExpense", 4, taxonomy="ifrs-full", unit="EUR", accession_number="0000000003-26-000001"))


@pytest.fixture(params=["each", "together"])
def built(postgres, request):
    """Both tables built by the builds their specs declare (`derived.run`), each alone or from one evaluation of the
    steps they share (`together`)."""
    admin, _ = postgres
    with silver_database(admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        sink = PostgresSink(runtime)
        for name in ("silver-company-fact.yaml", "silver-stock-split.yaml", "silver-company-line-item.yaml",
                     "silver-company-line-item-input.yaml"):
            silver.register(owner, spec_file(FOLDER / name, None), runtime_role=RUNTIME)
        land(sink, "company_fact", copy.deepcopy(FACTS))
        if request.param == "each":
            result = derived.run(runtime, None, sink, "company_line_item")["company_line_item"]
            derived.run(runtime, None, sink, "company_line_item_input")
        else:
            landed = derived.run(runtime, None, sink, "company_line_item", together=True)
            assert set(landed) == {"company_line_item", "company_line_item_input"}
            result = landed["company_line_item"]
        with runtime.connect() as conn:
            rows = [dict(r._mapping) for r in conn.execute(text("SELECT * FROM silver.company_line_item"))]
            inputs = [dict(r._mapping) for r in conn.execute(text("SELECT * FROM silver.company_line_item_input"))]
        by_figure = {}
        for r in inputs:
            by_figure.setdefault((r["company_key"], r["fiscal_year"], r["line_item"]), []).append(r)
        for key, figure in by_figure.items():
            figure.sort(key=lambda r: r["position"])
        yield result, {(r["company_key"], r["fiscal_year"], r["line_item"]): r | {"input_rows": by_figure.get(
            (r["company_key"], r["fiscal_year"], r["line_item"]), [])} for r in rows}


def test_one_row_per_company_line_item_and_fiscal_year(built):
    result, rows = built
    assert result["inserted"] == len(rows) == 14 * 23
    assert {(c, y) for c, y, _ in rows} == {(US, 2025), (MARCH, 2024), (EU, 2025), (NEXT, 2025), (NEXT, 2026), (SMALL, 2025), (GOODS, 2025),
                                           (INSURER, 2025), (SERVICES, 2025), (NEGATIVE, 2025), (OTHER_FILING, 2025),
                                           (PARTS, 2025), (WIDE_PARTS, 2025), (BELOW_ZERO, 2025)}
    dps = rows[(US, 2025, "dps")]
    assert (dps["line_item_amount"], dps["null_reason"], dps["period_end"].isoformat()) == (None, "no concept filed", "2025-12-31")
    assert {r["rule_version"] for r in rows.values()} == {files.load(FOLDER / "line-items.yaml")["version"]}


STATEMENT = {
    "income_statement": ["revenue", "net_income", "eps_diluted", "diluted_shares", "gross_profit", "operating_income", "pretax_income",
                         "income_tax", "interest_expense", "dps"],
    "balance_sheet": ["book_value", "assets", "shares_outstanding", "total_debt", "cash", "liabilities", "current_assets",
                      "current_liabilities"],
    "cash_flow": ["ocf", "capex", "da", "dividends_paid", "buybacks"],
}


def test_every_line_item_row_names_the_statement_its_line_item_belongs_to(built):
    _, rows = built
    expected = {item: statement for statement, items in STATEMENT.items() for item in items}
    assert len(expected) == 23
    assert {(item, row["statement"]) for (_, _, item), row in rows.items()} == set(expected.items())


def test_the_first_present_concept_s_latest_copy_wins(built):
    _, rows = built
    revenue, income = rows[(US, 2025, "revenue")], rows[(US, 2025, "net_income")]
    assert (revenue["line_item_amount"], revenue["concept"], revenue["revenue_quality_check"], revenue["computed"],
            revenue["basis"], revenue["industry_kind"]) == (
        Decimal(500), "RevenueFromContractWithCustomerExcludingAssessedTax", True, False, None, None)
    assert revenue["period_start"].isoformat() == "2025-01-01"
    assert (income["line_item_amount"], income["accession_number"], income["filed"].isoformat()) == (
        Decimal(12), "0000000001-27-000001", "2027-02-01")
    cash, shares = rows[(US, 2025, "cash")], rows[(US, 2025, "shares_outstanding")]
    assert (cash["line_item_amount"], cash["unit"], cash["currency"], cash["period_start"]) == (Decimal(70), "USD", "USD", None)
    assert (shares["line_item_amount"], shares["concept"], shares["basis"]) == (
        Decimal(7), "dei:EntityCommonStockSharesOutstanding", "cover-page date")
    assert shares["input_rows"][0]["as_of"].isoformat() == "2026-01-20"
    assert shares["period_end"].isoformat() == "2025-12-31"


def test_a_total_more_than_twice_the_first_is_taken_and_marked(built):
    _, rows = built
    revenue, gross = rows[(SMALL, 2025, "revenue")], rows[(SMALL, 2025, "gross_profit")]
    assert (revenue["line_item_amount"], revenue["concept"], revenue["basis"], revenue["revenue_quality_check"]) == (
        Decimal(1000), "RevenueFromContractWithCustomerExcludingAssessedTax", "larger total filed", False)
    assert gross["line_item_amount"] == Decimal(600)


def test_goods_sales_alone_are_revenue_ahead_of_a_banks_concept(built):
    _, rows = built
    revenue = rows[(GOODS, 2025, "revenue")]
    assert (revenue["line_item_amount"], revenue["concept"], revenue["industry_kind"]) == (Decimal(700), "SalesRevenueGoodsNet", None)


@pytest.mark.parametrize("company, amount, concept", [
    (INSURER, 1000, "PremiumsEarnedNet"),
    (SERVICES, 700, "SalesRevenueServicesNet"),
    (NEGATIVE, -100, "Revenues"),
    (OTHER_FILING, 400, "Revenues"),
    (PARTS, 1000, "computed"),
    (WIDE_PARTS, 2200, "computed"),
    (BELOW_ZERO, -100, "Revenues"),
])
def test_revenue_is_replaced_only_by_a_total_over_twice_it_in_its_filing(built, company, amount, concept):
    _, rows = built
    revenue = rows[(company, 2025, "revenue")]
    assert (revenue["line_item_amount"], revenue["concept"]) == (Decimal(amount), concept)


def test_a_proxy_statement_gives_no_figure(built):
    _, rows = built
    income, tax = rows[(US, 2025, "net_income")], rows[(US, 2025, "income_tax")]
    assert (income["line_item_amount"], income["accession_number"]) == (Decimal(12), "0000000001-27-000001")
    assert (tax["line_item_amount"], tax["null_reason"]) == (None, "no concept filed")


def test_a_figure_filed_before_its_period_ended_is_no_figure(built):
    _, rows = built
    buybacks = rows[(US, 2025, "buybacks")]
    assert (buybacks["line_item_amount"], buybacks["null_reason"], buybacks["input_rows"]) == (None, "no concept filed", [])


def test_one_note_is_spelled_one_way_in_every_taxonomy(built):
    _, rows = built
    assert rows[(EU, 2025, "da")]["basis"] == "excludes amortization"


def test_computed_values_are_exact_and_name_their_inputs(built):
    _, rows = built
    book, gross, debt = (rows[(US, 2025, n)] for n in ("book_value", "gross_profit", "total_debt"))
    assert (book["line_item_amount"], book["concept"], book["computed"]) == (Decimal(90), "computed", True)
    assert [i["concept"] for i in book["input_rows"]] == [
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "MinorityInterest"]
    first = gross["input_rows"][0]
    assert (gross["line_item_amount"], first["line_item_ref"], first["term_amount"], first["concept"], first["accession_number"],
            first["position"]) == (Decimal(200), "revenue", Decimal(500), None, None, 1)
    assert gross["accession_number"] == "0000000001-26-000001" and gross["period_start"].isoformat() == "2025-01-01"
    assert (debt["line_item_amount"], [i["concept"] for i in debt["input_rows"]]) == (Decimal("55.5"), ["LongTermDebt", "CommercialPaper"])
    liabilities = rows[(US, 2025, "liabilities")]
    assert (liabilities["line_item_amount"], liabilities["null_reason"]) == (None, "no concept filed")  # two units


def test_the_fiscal_year_and_its_taxonomy(built):
    _, rows = built
    march = rows[(MARCH, 2024, "revenue")]
    assert (march["line_item_amount"], march["period_end"].isoformat()) == (Decimal(40), "2025-03-31")
    assert rows[(MARCH, 2024, "assets")]["line_item_amount"] == Decimal(90)
    eu, profit = rows[(EU, 2025, "revenue")], rows[(EU, 2025, "net_income")]
    assert (eu["taxonomy"], eu["concept"], eu["line_item_amount"], eu["currency"]) == ("ifrs-full", "Revenue", Decimal(200), "EUR")
    assert (profit["concept"], profit["basis"], profit["computed"]) == ("ProfitLoss", "includes NCI", False)


def test_a_cover_page_count_is_its_own_annual_report_s(built):
    _, rows = built
    amended, next_year = rows[(NEXT, 2025, "shares_outstanding")], rows[(NEXT, 2026, "shares_outstanding")]
    assert (amended["line_item_amount"], amended["accession_number"], amended["input_rows"][0]["as_of"].isoformat()) == (
        Decimal(9), "0000000004-26-000002", "2026-02-20")
    (read,) = next_year["input_rows"]
    assert (next_year["line_item_amount"], read["concept"], read["accession_number"], read["term_amount"], read["as_of"].isoformat()) == (
        Decimal(51), "dei:EntityCommonStockSharesOutstanding", "0000000004-27-000001", Decimal(51), "2027-01-15")


CHANGES = files.ROOT / "silver" / "silver-pending-recalculation.yaml"
TABLES = ("silver-company-fact.yaml", "silver-stock-split.yaml", "silver-company-line-item.yaml",
          "silver-company-line-item-input.yaml")


def _store(owner, runtime, facts, *, change_list: bool) -> dict:
    """Both line-item tables built from `facts` after the stock splits; with the change list, only what changed."""
    silver.init(owner, runtime_role=RUNTIME)
    if change_list:
        silver.register(owner, spec_file(CHANGES, None), runtime_role=RUNTIME)
    for name in TABLES:
        silver.register(owner, spec_file(FOLDER / name, None), runtime_role=RUNTIME)
    return _build(runtime, facts)


def _build(runtime, facts) -> dict:
    sink = PostgresSink(runtime)
    land(sink, "company_fact", copy.deepcopy(facts))
    derived.run(runtime, None, sink, "stock_split")
    landed = derived.run(runtime, None, sink, "company_line_item", together=True)
    with runtime.connect() as conn:
        held = {name: sorted(tuple(r) for r in conn.execute(text(f"SELECT * FROM silver.{name}")))
                for name in ("stock_split", "company_line_item", "company_line_item_input")}
    return {"landed": landed, "held": held}


def test_a_rebuild_of_the_changed_companies_equals_a_rebuild_of_every_company(postgres):
    admin, _ = postgres
    later = [year_2025(US, "NetIncomeLoss", 15, accession_number="0000000001-28-000001", filed="2028-02-01")]
    with silver_database(admin) as (owner, runtime):
        _store(owner, runtime, FACTS, change_list=True)
        changed = _build(runtime, later)  # only US's facts change
        figures = changed["landed"]["company_line_item"]
        # Only US's figures are read and written: its 23 line items for its one year, one of them changed.
        assert (figures["rows"], figures["inserted"], figures["changed"], figures["deleted"]) == (23, 0, 1, 0)
        with runtime.connect() as conn:  # both tables' change rows read and removed
            assert conn.execute(text("SELECT count(*) FROM silver_change_journal.pending_recalculation")).scalar() == 0
    with silver_database(admin) as (owner, runtime):
        whole = _store(owner, runtime, FACTS + later, change_list=False)
    strip = lambda rows: [tuple(v for v in row if not hasattr(v, "tzinfo")) for row in rows]  # the landing time differs
    assert {k: strip(v) for k, v in changed["held"].items()} == {k: strip(v) for k, v in whole["held"].items()}


def test_a_changed_list_changes_the_chosen_concept(postgres, tmp_path):
    """The map is the build's configuration: put SalesRevenueNet before the contract revenue in revenue's list and the
    year's revenue is SalesRevenueNet's 520, not the contract revenue's 500, with no code changed."""
    folder = tmp_path / "sec.company-facts"
    shutil.copytree(FOLDER, folder)
    lists = folder / "line-items.yaml"
    first = "{line_item: revenue, taxonomy: us-gaap, position: 2, concept: RevenueFromContractWithCustomerExcludingAssessedTax}"
    later = "{line_item: revenue, taxonomy: us-gaap, position: 4, concept: SalesRevenueNet}"
    text_ = lists.read_text()
    assert first in text_ and later in text_
    lists.write_text(text_.replace(first, first.replace("position: 2", "position: 4"))
                     .replace(later, later.replace("position: 4", "position: 2")))
    admin, _ = postgres
    with silver_database(admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        for name in ("silver-company-fact.yaml", "silver-stock-split.yaml"):
            silver.register(owner, spec_file(FOLDER / name, None), runtime_role=RUNTIME)
        silver.register(owner, spec_file(folder / "silver-company-line-item.yaml", None), runtime_role=RUNTIME)
        sink = PostgresSink(runtime)
        land(sink, "company_fact", copy.deepcopy(FACTS))
        derived.run(runtime, None, sink, "company_line_item")
        with runtime.connect() as conn:
            chosen = conn.execute(text("SELECT concept, line_item_amount FROM silver.company_line_item WHERE company_key = :c "
                                       "AND fiscal_year = 2025 AND line_item = 'revenue'"), {"c": US}).one()
    assert (chosen.concept, chosen.line_item_amount) == ("SalesRevenueNet", Decimal("520"))


def test_dividends_filed_as_ordinary_dividends_are_the_years_dividends_when_no_other_concept_is(postgres):
    """A year filing only PaymentsOfOrdinaryDividends has it as its dividends paid; PaymentsOfDividends, the wider
    total, keeps its place where both are filed."""
    facts = [year_2025(US, "PaymentsOfOrdinaryDividends", 40),
             year_2025(SMALL, "PaymentsOfOrdinaryDividends", 40),
             year_2025(SMALL, "PaymentsOfDividends", 55)]
    admin, _ = postgres
    with silver_database(admin) as (owner, runtime):
        _store(owner, runtime, facts, change_list=False)
        with runtime.connect() as conn:
            chosen = {r.company_key: (r.concept, r.line_item_amount) for r in conn.execute(text(
                "SELECT company_key, concept, line_item_amount FROM silver.company_line_item WHERE line_item = 'dividends_paid'"))}
    assert chosen == {US: ("PaymentsOfOrdinaryDividends", Decimal("40")), SMALL: ("PaymentsOfDividends", Decimal("55"))}


@pytest.mark.parametrize("wrong", ["switch_over: 1", "switch_flag: a flag no list names"])
def test_a_switch_that_names_no_limit_or_no_flag_is_refused(tmp_path, wrong):
    folder = tmp_path / "sec.company-facts"
    shutil.copytree(FOLDER, folder)
    lists = folder / "line-items.yaml"
    right = "switch_over: 2" if wrong.startswith("switch_over") else "switch_flag: larger total filed"
    assert right in lists.read_text()
    lists.write_text(lists.read_text().replace(right, wrong, 1))

    def rules_check():
        specs = {spec["table"]: spec for spec in (spec_file(path, None) for path in folder.glob("silver-*.yaml"))}
        derived.check(specs["company_line_item"], specs.get)

    with pytest.raises(Blocked, match="larger_total_check"):
        rules_check()
