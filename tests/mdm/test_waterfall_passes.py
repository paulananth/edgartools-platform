"""The waterfall: name-matching passes between two sources, strict to loose (ticket 21)."""

from __future__ import annotations

from collections import Counter

from edgar_warehouse.mdm.catalog import CATALOG
from edgar_warehouse.mdm.waterfall_passes import Left, Right, assign, fit_place, left_of, normalizer, place, right_of

PASSES = [
    {"pass": "name and full address", "compare": ["street", "city", "postcode"]},
    {"pass": "name, street and postcode", "compare": ["street", "postcode"]},
    {"pass": "name and postcode", "compare": ["postcode"]},
    {"pass": "name and country", "compare": []},
    {"pass": "name alone", "compare": None},
]
HQ = {"street": "1 MAIN ST", "city": "AUSTIN", "postcode": "78701", "country": "US"}


def _place(**changes):
    return place({**HQ, **changes})


def _filer(cik, key="ACME INC", where=None, incorporated="US-DE"):
    return Left(id=cik, key=key, place=where or _place(), jurisdiction=incorporated, country="US")


def _entity(lei, keys=("ACME INC",), where=None, eligible=True, jurisdiction="US-DE"):
    return Right(id=lei, keys=frozenset(keys), place=where or _place(), jurisdiction=jurisdiction,
                  eligible=eligible, last_update="2026-09-01", legal=keys[0])


def _run(filers, entities, counts=None):
    return assign(filers, entities, PASSES, address_counts=counts or Counter(), over_shared=25, answer="lei")


def test_the_strictest_agreeing_pass_binds_and_records_itself():
    found = _run([_filer("1")], [_entity("L1")])
    assert found == {"1": {"lei": "L1", "last_update": "2026-09-01", "pass": "name and full address", "flags": [],
                           "key": "ACME INC", "via": "legal name"}}


def test_a_later_pass_takes_what_an_earlier_one_left():
    far = _place(street="9 ELM ST", city="DALLAS")  # only the postcode agrees
    found = _run([_filer("1"), _filer("2", key="BETA LLC")],
                 [_entity("L1"), _entity("L2", keys=("BETA LLC",), where=far)])
    assert found["1"]["pass"] == "name and full address" and found["2"]["pass"] == "name and postcode"


def test_two_filers_agreeing_with_one_entity_bind_nothing():
    found = _run([_filer("1"), _filer("2")], [_entity("L1")])
    assert found == {}


def test_an_earlier_bind_leaves_the_rest_to_a_later_pass_one_to_one():
    # Two ACME entities: one at the filer's street, one only in its country.
    elsewhere = _place(street="5 OAK AVE", city="RENO", postcode="89501")
    found = _run([_filer("1"), _filer("2", where=elsewhere)], [_entity("L1"), _entity("L2", where=elsewhere)])
    assert found["1"]["lei"] == "L1" and found["2"]["lei"] == "L2"
    assert "name held by another candidate" in found["1"]["flags"]


def test_an_over_shared_address_is_compared_only_by_country():
    counts = Counter({_place().key: 26})
    found = _run([_filer("1")], [_entity("L1")], counts)
    assert found["1"]["pass"] == "name and country"


def test_a_withheld_address_is_compared_only_by_country():
    record = {"provenance": {"quality": {"withheld": ["matching.address"]}}}
    agent = fit_place(record, {"address": {**HQ, "street": "1209 ORANGE ST"}}, ["headquarters_address", "address"])
    assert agent.street == frozenset() and agent.country == "US"
    found = _run([_filer("1", where=agent)], [_entity("L1")])
    assert found["1"]["pass"] == "name and country"


def test_the_headquarters_address_comes_before_the_legal_address():
    record = {"provenance": {"quality": {}}}
    chosen = fit_place(record, {"headquarters_address": HQ, "address": {**HQ, "street": "2 OTHER RD"}},
                       ["headquarters_address", "address"])
    assert chosen.street == frozenset({"1 MAIN ST"})


def test_a_gleif_other_name_matches():
    found = _run([_filer("1", key="CANON INC")], [_entity("L1", keys=("CANON KABUSHIKI KAISHA", "CANON INC"))])
    assert found["1"]["lei"] == "L1" and found["1"]["via"] == "other name"


def test_an_ineligible_entity_never_binds():
    assert _run([_filer("1")], [_entity("L1", eligible=False)]) == {}


def test_a_conflict_in_place_of_incorporation_binds_and_is_flagged():
    found = _run([_filer("1", incorporated="US-IL")], [_entity("L1", jurisdiction="US-DE")])
    assert found["1"]["flags"] == ["incorporation conflicts"]


def test_name_alone_binds_only_one_to_one():
    abroad = place({"country": "GB"})
    found = _run([_filer("1", where=abroad)], [_entity("L1")])
    assert found["1"]["pass"] == "name alone"


def _record(fields, matching, withheld=(), **extra):
    return {"fields": {k: {"op": "value", "value": v} for k, v in fields.items()},
            "provenance": {"matching": matching, "quality": {"withheld": list(withheld)}}, **extra}


COMPARISON = CATALOG["pair_comparisons"][CATALOG["default_pair_comparison"]]


def test_a_left_record_is_read_from_the_record_the_stage_holds():
    sec = _record({"name": "Acme Inc /DE/", "state_of_incorporation": "DE"},
                  {"address": HQ, "business_country": "US"}, record_key="0000000001")
    f = left_of(sec, COMPARISON, normalizer("normalize_text@sec-legal-form-kept-v1"))
    assert (f.id, f.key, f.jurisdiction, f.country) == ("0000000001", "ACME INC", "US-DE", "US")
    assert f.place == _place()


def test_a_right_record_is_read_from_the_record_the_stage_holds_headquarters_first():
    gleif = _record({"name": "ACME INC", "jurisdiction": "US-DE", "gleif_last_update": "2026-09-01"},
                    {"headquarters_address": HQ, "address": {**HQ, "street": "1209 ORANGE ST"}},
                    withheld=["matching.address"], identifiers={"lei": "L1"})
    e = right_of(gleif, frozenset({"ACME INC"}), COMPARISON, normalizer("normalize_text@legal-form-kept-v1"), eligible=True)
    assert (e.id, e.jurisdiction, e.last_update, e.eligible, e.legal) == ("L1", "US-DE", "2026-09-01", True, "ACME INC")
    assert e.place == _place()


def test_the_passes_come_from_the_company_rules_in_order():
    from edgar_warehouse.mdm.waterfall_passes import spec

    def rule(n, compare):
        return {"rule_id": f"pass-{n}", "when": [
            {"primitive": "waterfall_pass@1", "args": {"pass": ["name and full address", "name, street and postcode"][n - 1], "compare": compare, "over_shared": 25,
                                                   "left_normalizer": "normalize_text@sec-legal-form-kept-v1",
                                                   "right_normalizer": "normalize_text@legal-form-kept-v1"}},
            {"primitive": "gleif_entity_eligible@1", "args": {"entity_statuses": ["ACTIVE"],
                                                              "refused_registration_statuses": ["ANNULLED"]}}]}

    policy = {"kinds": {"company": {"rules": [rule(1, ["street"]), {"rule_id": "other", "when": []}, rule(2, None)]}}}
    found = spec(policy)
    assert [p["pass"] for p in found["passes"]] == ["name and full address", "name, street and postcode"] and found["over_shared"] == 25
    assert found["entity_statuses"] == ["ACTIVE"]
    assert found["comparison"] == COMPARISON and found["version"] == COMPARISON["waterfall_version"]


EITHER = [{"pass": "name and city or postcode", "compare": [["city", "postcode"]]}]  # operator, 2026-10-30


def _either(where):
    return assign([_filer("1")], [_entity("L1", where=where)], EITHER, address_counts=Counter(), over_shared=25,
                  answer="lei")


def test_a_part_listed_as_alternatives_agrees_on_the_city_alone():
    assert _either(_place(street="9 ELM ST", postcode="10001"))["1"]["pass"] == "name and city or postcode"


def test_a_part_listed_as_alternatives_agrees_on_the_postcode_alone():
    assert _either(_place(street="9 ELM ST", city="DALLAS"))["1"]["pass"] == "name and city or postcode"


def test_a_part_listed_as_alternatives_needs_one_of_them():
    assert _either(_place(city="DALLAS", postcode="75201")) == {}


def test_a_part_listed_as_alternatives_still_needs_the_country():
    assert _either(_place(country="CA")) == {}


JURISDICTION = [{"pass": "name and jurisdiction", "compare": ["jurisdiction"]}]


def test_a_pass_that_compares_the_jurisdiction_pairs_places_that_differ_but_the_state():
    """Ticket 250 (operator, 2026-11-16: "engine change for jurisdiction", "Option 1"): the filer's state of
    incorporation (any country's, by the crosswalk) against GLEIF's jurisdiction, as the Merge Stage's re-check reads them."""
    far = _place(street="9 ELM ST", city="DALLAS", postcode="75001")
    run = lambda incorporated="US-DE", jurisdiction="US-DE": assign(
        [_filer("1", incorporated=incorporated)], [_entity("L1", where=far, jurisdiction=jurisdiction)], JURISDICTION,
        address_counts=Counter(), over_shared=25, answer="lei")
    assert run()["1"]["pass"] == "name and jurisdiction"
    assert run(jurisdiction="US-CA") == {}   # another state
    assert run(jurisdiction=None) == {}      # none stated
    assert run(incorporated="CA-BC", jurisdiction="CA-BC")["1"]["pass"] == "name and jurisdiction"  # a province too
    assert run(incorporated="CA-BC", jurisdiction="CA-AB") == {}


# A pair comparison of two invented sources, naming none of the fields the default comparison reads.
INVENTED = {
    "name_field": "title", "identifier_namespace": "reg_no", "waterfall_identifier_field": "reg_no",
    "left_address_fields": ["site"], "right_address_fields": ["office", "seat"],
    "left_jurisdiction_field": "home_state", "right_jurisdiction_field": "seat_state",
    "left_country_field": "matching.trade_country", "right_last_update_field": "changed_on",
}


def test_a_pair_comparison_naming_other_fields_pairs_records_by_them():
    office = {"street": "4 QUAY RD", "city": "OSLO", "postcode": "0150", "country": "NO"}
    left = _record({"title": "Fjord Works AS", "home_state": "NO-03"}, {"site": office, "trade_country": "NO"},
                   record_key="A-1")
    right = _record({"title": "FJORD WORKS AS", "seat_state": "NO-03", "changed_on": "2026-08-01"},
                    {"office": office}, identifiers={"reg_no": "R-9"})
    upper = str.upper
    lefts = [left_of(left, INVENTED, upper)]
    rights = [right_of(right, frozenset(), INVENTED, upper, eligible=True)]
    assert (lefts[0].key, lefts[0].jurisdiction, lefts[0].country) == ("FJORD WORKS AS", "NO-03", "NO")
    assert (rights[0].id, rights[0].last_update) == ("R-9", "2026-08-01")
    found = assign(lefts, rights, PASSES, address_counts=Counter(), over_shared=25, answer="reg_no")
    assert found == {"A-1": {"reg_no": "R-9", "last_update": "2026-08-01", "pass": "name and full address",
                             "flags": [], "key": "FJORD WORKS AS", "via": "legal name"}}


def test_a_pair_comparison_missing_a_field_is_refused():
    import pytest

    from edgar_warehouse.mdm.catalog import _validate_pair_comparison

    whole = dict(COMPARISON)
    _validate_pair_comparison(whole, CATALOG["kinds"], CATALOG["reference_tables"])
    for field in ("right_last_update_field", "left_country_field", "name_count_reading", "waterfall_version",
                  "eligibility_test"):
        with pytest.raises(ValueError, match="pair comparison"):
            _validate_pair_comparison({k: v for k, v in whole.items() if k != field}, CATALOG["kinds"],
                                      CATALOG["reference_tables"])
