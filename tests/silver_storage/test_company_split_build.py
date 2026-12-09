"""`company_split` built from its spec and `splits.yaml` on each store silver supports: a filing that restates share
counts by one ratio is a split, a filed ratio counts only within its window of days, and the values file decides the
ratios. Every name and number here is invented."""

from __future__ import annotations

import copy
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from edgar_warehouse.silver_writer.cli import spec_file
from edgar_warehouse.silver_writer.database import init, register
from edgar_warehouse.silver_writer.relational import DatabaseSink
from edgar_warehouse.silver_writer.tables import data_table
from edgar_warehouse.silver_writer.writer import land
from edgar_warehouse.workers import silver_derive
from tests.integration.test_company_line_item_silver import FOLDER, fact

SPLIT_FILED = date(2021, 2, 1)
NEAR, FAR, MANY, FIVE, REVERSE, STATED, AGAIN = (f"00000000{n}" for n in range(21, 28))


def shares(company, years: dict, accession, filed):
    """A report's diluted and basic share counts for each year it shows."""
    return [fact(company, concept, value, f"{n}-12-31", f"{n}-01-01", unit="shares", accession_number=accession,
                 filed=filed)
            for n, value in years.items()
            for concept in ("WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic")]


def split(company, *, restated_years: int, new=2, old=1, before=100, stated=None, tag_after_days=None):
    """A report filed in 2020 showing `before` shares a year, then one filed on SPLIT_FILED restating `restated_years`
    of its years by new for old; with `tag_after_days`, the filer states the ratio (`stated`, new for old unless given)
    that many days after the split's filing."""
    years = range(2019 - restated_years + 1, 2020)
    rows = shares(company, {n: before for n in years}, f"{company}-20-000001", "2020-02-01")
    rows += shares(company, {n: before * new // old for n in years}, f"{company}-21-000001", SPLIT_FILED.isoformat())
    if tag_after_days is not None:
        tagged = (SPLIT_FILED + timedelta(days=tag_after_days)).isoformat()
        rows.append(fact(company, "StockholdersEquityNoteStockSplitConversionRatio1", stated or str(new // old), tagged,
                         unit="pure", accession_number=f"{company}-22-000001", filed=tagged))
    return rows


# A 2-for-1 in 2021, then a 2022 report restating two older years by the same ratio: the 2021 split seen again.
SEEN_AGAIN = [*shares(AGAIN, {n: 100 for n in range(2016, 2020)}, f"{AGAIN}-20-000001", "2020-02-01"),
              *shares(AGAIN, {2018: 200, 2019: 200}, f"{AGAIN}-21-000001", SPLIT_FILED.isoformat()),
              *shares(AGAIN, {2016: 200, 2017: 200}, f"{AGAIN}-22-000001", "2022-02-01")]

FACTS = [*split(NEAR, restated_years=1, tag_after_days=400),  # two share counts and a ratio on the window's last day
         *split(FAR, restated_years=1, tag_after_days=401),  # the ratio a day too late: two counts are no split
         *split(MANY, restated_years=2),  # four share counts restated: a split with no ratio filed
         *split(FIVE, restated_years=2, new=5),
         *split(REVERSE, restated_years=2, new=1, old=10, before=1000),  # 1-for-10: the reverse of a listed ratio
         *split(STATED, restated_years=1, stated="0.5", tag_after_days=30),  # the ratio stated old shares for new
         *SEEN_AGAIN]
FOUND = [(NEAR, SPLIT_FILED, 2, 1, 2, True), (MANY, SPLIT_FILED, 2, 1, 4, False), (FIVE, SPLIT_FILED, 5, 1, 4, False),
         (REVERSE, SPLIT_FILED, 1, 10, 4, False), (STATED, SPLIT_FILED, 2, 1, 2, True), (AGAIN, SPLIT_FILED, 2, 1, 4, False)]


@pytest.fixture
def silver(database_factory):
    with database_factory(store="silver") as (owner, runtime, role):
        init(owner, runtime_role=role)
        yield owner, runtime, role


def splits(silver, spec=None) -> list[tuple]:
    owner, runtime, role = silver
    register(owner, spec_file(FOLDER / "silver-company-fact.yaml", None), runtime_role=role)
    register(owner, spec or spec_file(FOLDER / "silver-company-split.yaml", None), runtime_role=role)
    sink = DatabaseSink(runtime)
    land(sink, "company_fact", copy.deepcopy(FACTS))
    silver_derive.rebuild(runtime, None)
    table = data_table(sink.spec("company_split"), runtime.dialect.name)
    with runtime.connect() as conn:
        return sorted(tuple(row) for row in conn.execute(select(
            table.c.company_key, table.c.filed, table.c.new_shares, table.c.old_shares, table.c.restated_facts,
            table.c.tagged)))


def changed(**values) -> dict:
    spec = spec_file(FOLDER / "silver-company-split.yaml", None)
    for name, value in values.items():
        spec["build"]["values"][name]["rows" if "rows" in spec["build"]["values"][name] else "value"] = value
    return spec


def test_a_split_is_found_from_the_spec_and_its_values_file(silver):
    assert splits(silver) == FOUND


def test_a_ratio_left_out_of_the_values_file_is_no_split_nor_is_its_reverse(silver):
    ratios = spec_file(FOLDER / "silver-company-split.yaml", None)["build"]["values"]["ratio"]["rows"]
    assert [s[0] for s in splits(silver, changed(ratio=[r for r in ratios if r not in ([5, 1], [10, 1])]))] == [
        NEAR, MANY, STATED, AGAIN]


def test_a_wider_tolerance_finds_a_ratio_the_counts_only_come_near(silver):
    # 5-for-1 is 25% over 4-for-1; 2-for-1 is half of it
    assert splits(silver, changed(ratio=[[4, 1]], tolerance="0.25")) == [(FIVE, SPLIT_FILED, 4, 1, 4, False)]


def test_fewer_least_facts_makes_two_untagged_share_counts_a_split(silver):
    assert (FAR, SPLIT_FILED, 2, 1, 2, False) in splits(silver, changed(least_facts=2))


def test_a_longer_tag_window_takes_the_ratio_filed_a_day_later(silver):
    assert (FAR, SPLIT_FILED, 2, 1, 2, True) in splits(silver, changed(tag_days=401))


def test_a_ratio_stated_in_a_concept_left_out_of_the_values_file_is_not_taken(silver):
    found = splits(silver, changed(tag=[["StockholdersEquityNoteStockSplitConversionRatio"]]))
    assert [s[0] for s in found] == [MANY, FIVE, REVERSE, AGAIN]  # NEAR's and STATED's two counts need their ratio
