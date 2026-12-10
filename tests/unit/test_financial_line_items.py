"""Ticket 46: the line-item map names RDM's `financial-line-items` codes, and
every concept it reads is in that code set's crosswalk, and nothing else."""

from __future__ import annotations


import pytest
import yaml

from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.financials import line_items
from edgar_warehouse.financials.line_items import TAXONOMIES, crosswalk_of

MAP = line_items.MAP


def _published(code_set: str, version: str) -> list[dict]:
    return line_items.published(code_set, version)


def test_the_map_names_the_code_set_s_codes_in_both_taxonomies():
    items = line_items.load(MAP)
    assert items.lists and all(set(lists) == set(TAXONOMIES) for lists in items.lists.values())
    # gross profit reads revenue, so revenue is built in an earlier stage
    stage = {code: n for n, codes in enumerate(items.stages()) for code in codes}
    assert (stage["revenue"], stage["gross_profit"]) == (0, 1)
    assert items.larger_total_check == {"revenue": "revenue quality check"}


def _with(code: str, entries: list, terms: list = ()) -> dict:
    """The map with `code`'s us-gaap list replaced: each entry in turn (position 1, 2, ...) and each computed entry's
    terms (`position`, `term` and `choice` given)."""
    body = yaml.safe_load(MAP.read_text())
    place = {"line_item": code, "taxonomy": "us-gaap"}

    def mine(row: dict) -> bool:
        return (row["line_item"], row["taxonomy"]) == (code, "us-gaap")

    rows = [{**place, "position": n, **e} for n, e in enumerate(entries, 1)]
    body["entries"] = [r for r in body["entries"] if not mine(r)] + [r for r in rows if "computed" not in r]
    body["computed_entries"] = [r for r in body["computed_entries"] if not mine(r)] + [r for r in rows if "computed" in r]
    body["terms"] = [r for r in body["terms"] if not mine(r)] + [{**place, **x} for x in terms]
    return body


def _term(position: int, term: int, choice: int = 1, **row) -> dict:
    return {"position": position, "term": term, "choice": choice, **row}


@pytest.mark.parametrize("code, entries, terms, refused", [
    ("total_debt", [{"computed": "sum"}],
     [_term(1, 1, concept="Debt", optional=True), _term(1, 2, concept="LongTermDebt")], "first term"),
    ("gross_profit", [{"computed": "sum"}], [_term(1, 1, line_item_ref="revenue")], "reads at least one fact"),
    ("revenue", [{"computed": "sum"}],
     [_term(1, 1, concept="Revenues"), _term(1, 2, line_item_ref="gross_profit")], "cycle"),
    ("net_income", [{"computed": "sum"}],
     [_term(1, 1, concept="ProfitLoss"), _term(1, 2, line_item_ref="gross_profit")], "names only a line item that names none"),
    ("revenue", [{"computed": "sum"}],
     [_term(1, 1, concept="Revenues"), _term(1, 2, line_item_ref="turnover")], "unknown line item"),
    ("revenue", [{"concept": "Revenues", "flag": "a new flag"}], [], "no match type"),
    ("revenue", [{"concept": "Revenues'; DROP TABLE x"}], [], "not a concept name"),
    ("revenue", [{"computed": "product"}], [_term(1, 1, concept="Revenues")], "sum or a difference"),
    ("revenue", [{"concept": "Revenues", "flag": "cover-page date", "as_of": "filing"}], [], "period or report"),
    ("revenue", [{"concept": "Revenues", "kind": "bank", "as_of": "report"}], [], "only an instant line item"),
    ("revenue", [{"concept": "Revenues", "flag": "includes NCI", "kind": "bank"}], [], "a flag or a kind, not both"),
    ("revenue", [{"computed": "sum"}], [_term(1, 2, concept="Revenues")], "numbers its terms 1, 2"),
    ("revenue", [{"concept": "Revenues"}], [_term(1, 1, concept="Revenues")], "belongs to a computed entry"),
    ("revenue", [{"concept": "Revenues", "unit": "USD"}], [], "names only"),
    ("revenue", [{"computed": "sum", "concept": "Revenues"}], [_term(1, 1, concept="Revenues")], "names only"),
    ("revenue", [{"computed": "sum"}], [_term(1, 1, 2, concept="Revenues")], "numbers its choices 1, 2"),
    ("revenue", [{"computed": "sum"}], [_term(1, 1, concept="Revenues"), _term(1, 2, 1, concept="Costs", optional=True),
                                        _term(1, 2, 2, concept="Expenses")], "optional on every choice or none"),
    ("revenue", [{"computed": "sum"}], [_term(1, 1, concept="Revenues"),
                                        _term(1, 2, line_item_ref="assets", concept="Assets")], "one line item, or concepts"),
    ("revenue", [{"computed": "sum"}], [_term(1, 1, concept="Revenues", optional="false")], "optional is true or false"),
    ("revenue", [{"concept": "Revenue", "concept_taxonomy": "ifrs-full"}], [], "the list's own taxonomy's, or dei's"),
])
def test_the_map_is_refused_whole_when_an_entry_breaks_its_grammar(code, entries, terms, refused):
    with pytest.raises(Blocked, match=refused):
        line_items.parse(_with(code, entries, terms))


def test_positions_count_from_one_in_order():
    body = _with("revenue", [{"concept": "Revenues"}])
    next(r for r in body["entries"] if r["line_item"] == "revenue" and r["taxonomy"] == "us-gaap")["position"] = 2
    with pytest.raises(Blocked, match="positions are 1, 2"):
        line_items.parse(body)


@pytest.mark.parametrize("change, refused", [
    (lambda b: b["flags"].append({"flag": "a new flag", "match": "middling"}), "broad, narrow or close"),
    (lambda b: b["flags"].append(dict(b["flags"][0])), "flags names"),
    (lambda b: b["periods"].append(dict(b["periods"][0])), "periods names"),
    (lambda b: b["larger_total_check"].append({"line_item": "turnover", "flag": "x"}), "names line items"),
    (lambda b: b["larger_total_check"].append(dict(b["larger_total_check"][0])), "larger_total_check names"),
    (lambda b: b["entries"].append({"line_item": "turnover", "taxonomy": "us-gaap", "position": 1, "concept": "X"}),
     "a line item of the code set"),
    (lambda b: b["entries"].append({"line_item": "revenue", "taxonomy": "dei", "position": 9, "concept": "X"}),
     "a line item of the code set"),
])
def test_the_map_s_other_tables_are_refused_when_they_break_theirs(change, refused):
    body = yaml.safe_load(MAP.read_text())
    change(body)
    with pytest.raises(Blocked, match=refused):
        line_items.parse(body)


def test_the_periods_are_the_code_set_s():
    body = yaml.safe_load(MAP.read_text())
    body["periods"][0]["period"] = "instant" if body["periods"][0]["period"] == "duration" else "duration"
    with pytest.raises(Blocked, match="each with its period"):
        line_items.parse(body)


def test_a_balance_may_be_read_from_the_year_s_own_report():
    entries = line_items.parse(_with("assets", [{"concept": "Assets"},
                                                {"concept": "Liabilities", "kind": "bank", "as_of": "report"}]))
    assert [e.as_of for e in entries.lists["assets"]["us-gaap"]] == ["period", "report"]


def test_a_term_is_the_first_present_of_its_choices():
    items = line_items.parse(_with("revenue", [{"computed": "difference"}], [
        _term(1, 1, concept="Revenues"),
        _term(1, 2, 1, concept="CostOfRevenue", optional=True), _term(1, 2, 2, concept="CostOfServices", optional=True)]))
    entry = items.lists["revenue"]["us-gaap"][0]
    assert entry.flags == ("computed",)
    assert [(t.concepts, t.optional) for t in entry.terms] == [
        ((("us-gaap", "Revenues"),), False),
        ((("us-gaap", "CostOfRevenue"), ("us-gaap", "CostOfServices")), True)]


def test_none_of_research_01_s_concept_hazards_is_in_the_map():
    """Research 01 section 5, hazards 1 to 6: concepts the old code and edgartools
    read as a line item they are not."""
    items = line_items.load(MAP)
    read = {(code, concept) for code, lists in items.lists.items() for t in TAXONOMIES for e in lists[t]
            for _, concept in ([e.concept] if e.concept else [c for term in e.terms for c in term.concepts])}
    concepts = {concept for _, concept in read}
    assert "LineOfCreditFacilityRemainingBorrowingCapacity" not in concepts  # 1: undrawn capacity
    assert ("liabilities", "LiabilitiesAndStockholdersEquity") in read  # 2: only as a term less equity
    assert all(e.concept is None for e in items.lists["liabilities"]["us-gaap"]
               if any(("us-gaap", "LiabilitiesAndStockholdersEquity") in t.concepts for t in e.terms))
    assert ("assets", "AssetsCurrent") not in read  # 3
    assert not {"CommonStockSharesIssued", "WeightedAverageNumberOfSharesOutstandingBasic"} & {
        c for code, c in read if code == "shares_outstanding"}  # 4
    assert not {"IncomeTaxesPaidNet", "InterestIncomeExpenseNet", "AmortizationOfIntangibleAssets"} & concepts  # 5
    assert "CurrentPortionOfLongTermDebt" not in concepts  # 6
    assert not any(("us-gaap", "LongTermDebt") in t.concepts and ("us-gaap", "LongTermDebtCurrent") in u.concepts
                   for e in items.lists["total_debt"]["us-gaap"] for t in e.terms for u in e.terms)  # 6


def test_every_concept_the_map_reads_is_in_the_crosswalk_and_nothing_else():
    body = yaml.safe_load(MAP.read_text())
    pin = body["code_set"]
    published = {(row["code"], to_set, concept): match
                 for row in _published(pin["code_set"], pin["version"])
                 for to_set, version, concept, match in row["crosswalk"] if version == "outside"}
    assert published == crosswalk_of(line_items.parse(body))


def test_the_crosswalk_states_how_each_kind_of_entry_relates():
    pin = yaml.safe_load(MAP.read_text())["code_set"]
    rows = {(row["code"], to_set, concept): match
            for row in _published(pin["code_set"], pin["version"])
            for to_set, _, concept, match in row["crosswalk"]}
    assert rows[("revenue", "us-gaap", "Revenues")] == "close"
    assert rows[("revenue", "us-gaap", "PremiumsEarnedNet")] == "close"  # an industry kind is the line item
    assert rows[("net_income", "us-gaap", "ProfitLoss")] == "broad"  # includes NCI
    assert rows[("cash", "ifrs-full", "Cash")] == "narrow"  # cash only
    assert rows[("shares_outstanding", "dei", "EntityCommonStockSharesOutstanding")] == "close"
    assert ("book_value", "us-gaap", "MinorityInterest") not in rows  # a computed value's term
    assert not any(code == "total_debt" for code, _, _ in rows)  # every form is computed


@pytest.mark.parametrize("places", [None, -1, "10", True])
def test_split_places_is_a_whole_number_of_places(places):
    body = yaml.safe_load(MAP.read_text())
    body["split_places"] = places
    with pytest.raises(Blocked, match="split_places"):
        line_items.parse(body)
