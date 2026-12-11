"""RDM's financial-line-items, as company_line_item's spec pins it, against line-items.yaml: every concept the map tries
as a line item is in the code set's crosswalk with its match type, and nothing else; and the map reads none of research
01's concept hazards."""
from __future__ import annotations

from edgar_warehouse.rules import files

FOLDER = files.sources_root() / "sec.company-facts"
MAP = files.load(FOLDER / "line-items.yaml")
PIN = files.load(FOLDER / "silver-company-line-item.yaml")["build"]["values"]["code_period"]["from"]
PUBLISHED = files.published_reference(PIN)


def test_every_concept_the_map_tries_as_a_line_item_is_in_the_crosswalk_and_nothing_else():
    match = {row["flag"]: row["match"] for row in MAP["flags"]}  # an entry with no flag, or a kind, is the line item
    tried = {(e["line_item"], e.get("concept_taxonomy") or e["taxonomy"], e["concept"]): match.get(e.get("flag"), "close")
             for e in MAP["entries"]}
    published = {(row["code"], to_set, concept): found for row in PUBLISHED
                 for to_set, version, concept, found in row["crosswalk"] if version == "outside"}
    assert published == tried


def test_the_crosswalk_states_how_each_kind_of_entry_relates():
    rows = {(row["code"], to_set, concept): found for row in PUBLISHED for to_set, _, concept, found in row["crosswalk"]}
    assert rows[("revenue", "us-gaap", "Revenues")] == "close"
    assert rows[("revenue", "us-gaap", "PremiumsEarnedNet")] == "close"  # an industry kind is the line item
    assert rows[("net_income", "us-gaap", "ProfitLoss")] == "broad"  # includes NCI
    assert rows[("cash", "ifrs-full", "Cash")] == "narrow"  # cash only
    assert rows[("shares_outstanding", "dei", "EntityCommonStockSharesOutstanding")] == "close"
    assert ("book_value", "us-gaap", "MinorityInterest") not in rows  # a computed value's term
    assert not any(code == "total_debt" for code, _, _ in rows)  # every form is computed


def test_none_of_research_01_s_concept_hazards_is_in_the_map():
    """Research 01 section 5, hazards 1 to 6: concepts the old code and edgartools read as a line item they are not."""
    entry = {(e["line_item"], e["concept"]) for e in MAP["entries"]}
    term = {(t["line_item"], t["concept"]) for t in MAP["terms"] if t.get("concept")}
    concepts = {concept for _, concept in entry | term}
    assert "LineOfCreditFacilityRemainingBorrowingCapacity" not in concepts  # 1: undrawn capacity
    assert ("liabilities", "LiabilitiesAndStockholdersEquity") in term - entry  # 2: only as a term less equity
    assert ("assets", "AssetsCurrent") not in entry | term  # 3
    assert not {"CommonStockSharesIssued", "WeightedAverageNumberOfSharesOutstandingBasic"} & {
        c for code, c in entry | term if code == "shares_outstanding"}  # 4
    assert not {"IncomeTaxesPaidNet", "InterestIncomeExpenseNet", "AmortizationOfIntangibleAssets"} & concepts  # 5
    assert "CurrentPortionOfLongTermDebt" not in concepts  # 6
    debt = {(t["position"], t["term"]): t["concept"] for t in MAP["terms"]
            if t["line_item"] == "total_debt" and t["taxonomy"] == "us-gaap" and t.get("concept")}
    for position in {p for p, _ in debt}:  # 6: never long-term debt beside its own current part
        held = {c for (p, _), c in debt.items() if p == position}
        assert not {"LongTermDebt", "LongTermDebtCurrent"} <= held
