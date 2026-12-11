"""The name-binding tests read what the rule declares (ticket 08).

A rule's arguments are in its approved fingerprint, so each test must act on
them or refuse them; none may be decoration.
"""

import copy

import pytest

from edgar_warehouse.mdm import waterfall_passes
from edgar_warehouse.rules import files as _files

_POLICY = _files.policy()
from edgar_warehouse.mdm.matching import HELD_IDENTIFIER_TEST, PAIR_TESTS, _passes, _refused_by_flag
from edgar_warehouse.mdm.primitives import REGISTRY
from edgar_warehouse.mdm.store import Conflict


def value(v):
    return {"op": "value", "value": v}


def sec(state="CA", postal="95014", country="US"):
    return {
        "record_key": "0000320193",
        "fields": {"name": value("APPLE INC"), "state_of_incorporation": value(state)},
        "provenance": {
            "matching": {
                "business_postal_code": postal,
                "business_country": country,
                "name_count": {},
            }
        },
    }


def gleif(jurisdiction="US-CA", postal="95014", effective_at="2026-09-01T00:00:00+00:00"):
    # The Stage keeps GLEIF's LastUpdateDate as the record's effective time, in
    # UTC; the name count keeps GLEIF's own spelling (ticket 129, fix 2).
    return {
        "kind": "company",
        "identifiers": {"lei": "HWUPKR0MPOU8FGXBT394"},
        "effective_at": effective_at,
        "fields": {
            "name": value("Apple Inc."),
            "jurisdiction": value(jurisdiction),
            "gleif_entity_status": value("ACTIVE"),
            "gleif_registration_status": value("ISSUED"),
        },
        "provenance": {
            "matching": {
                "headquarters_postal_code": postal,
                "headquarters_country": "US",
            }
        },
    }


def with_args(rule, primitive, **changes):
    rule = copy.deepcopy(rule)
    for test in rule["when"]:
        if test["primitive"] == primitive:
            test["args"] = {**test["args"], **changes}
    return rule


def test_every_registered_name_binding_test_is_implemented():
    registered = {n for n, p in REGISTRY.items() if p.family == "name_binding"}
    assert registered == set(PAIR_TESTS) | {HELD_IDENTIFIER_TEST}








def test_a_waterfall_pass_checks_the_gleif_version_by_its_effective_time():
    for effective_at, passes in [("2026-08-31T20:00:00-04:00", True), ("2026-09-03T00:00:00+00:00", False)]:
        record, other = paired()
        other["effective_at"] = effective_at
        assert _passes(_pass(CITY_OR_POSTCODE), record, other) is passes, effective_at








# Ticket 21: a waterfall pass re-checks the name count's answer on the Stage rows.
HQ = {"street": "1 APPLE PARK WAY", "city": "CUPERTINO", "postcode": "95014", "country": "US"}


def _pass(rule_id):
    return next(r for r in _POLICY["kinds"]["company"]["rules"] if r["rule_id"] == rule_id)


CITY_OR_POSTCODE = "sec-gleif-name-city-or-postcode"


ELSEWHERE = {"street": "9 ELSEWHERE RD", "city": "SAN JOSE", "postcode": "95110"}


def paired(pass_="name and city or postcode", flags=(), via="legal name", **address):
    record = sec()
    record["provenance"]["matching"]["address"] = {**HQ, **address}
    record["provenance"]["matching"]["name_count"]["cascade"] = {
        "version": waterfall_passes.spec(_POLICY)["version"], "lei": "HWUPKR0MPOU8FGXBT394", "last_update": "2026-09-01T00:00:00Z",
        "pass": pass_, "flags": list(flags), "key": "APPLE INC", "via": via}
    other = gleif()
    other["provenance"]["matching"]["headquarters_address"] = HQ
    return record, other


def test_a_waterfall_pass_binds_the_pair_the_name_count_named_in_that_pass():
    assert _passes(_pass(CITY_OR_POSTCODE), *paired())
    assert not _passes(_pass(CITY_OR_POSTCODE), *paired(pass_="name alone"))  # the name count named another pass


def test_a_waterfall_pass_rechecks_the_address_on_the_stage_rows():
    assert not _passes(_pass(CITY_OR_POSTCODE), *paired(**ELSEWHERE))


def test_p5_agrees_on_the_city_or_the_postcode():
    assert _passes(_pass(CITY_OR_POSTCODE), *paired(street="9 ELSEWHERE RD", postcode="95110"))  # the city agrees
    assert _passes(_pass(CITY_OR_POSTCODE), *paired(street="9 ELSEWHERE RD", city="SAN JOSE"))  # the postcode agrees


def test_a_waterfall_pass_refuses_a_flag_its_rule_refuses():
    pair = paired(flags=["incorporation conflicts"])
    assert _passes(_pass(CITY_OR_POSTCODE), *pair)
    assert not _passes(with_args(_pass(CITY_OR_POSTCODE), "waterfall_pass@1", refused_flags=["incorporation conflicts"]), *pair)


def test_a_waterfall_pass_needs_the_gleif_legal_name_unless_the_name_census_matched_another():
    record, other = paired()
    other["fields"]["name"] = value("APPLE KABUSHIKI KAISHA")
    assert not _passes(_pass(CITY_OR_POSTCODE), record, other)
    record, other = paired(via="other name")
    other["fields"]["name"] = value("APPLE KABUSHIKI KAISHA")
    assert _passes(_pass(CITY_OR_POSTCODE), record, other)


def test_a_pair_a_refused_flag_holds_back_goes_to_a_steward():
    rule = with_args(_pass(CITY_OR_POSTCODE), "waterfall_pass@1", refused_flags=["incorporation conflicts"])
    assert _refused_by_flag(rule, *paired(flags=["incorporation conflicts"]))
    assert not _refused_by_flag(rule, *paired(flags=["incorporation conflicts"], **ELSEWHERE))
    assert not _refused_by_flag(_pass(CITY_OR_POSTCODE), *paired(**ELSEWHERE))


def jurisdictional(state="CA", gleif_jurisdiction="US-CA"):
    """A pair that agrees on the state of incorporation only: the places differ in street, city and postcode. The
    filer's state is the code EDGAR writes; GLEIF's jurisdiction is the ISO form."""
    record, other = paired(**ELSEWHERE)
    record["fields"]["state_of_incorporation"] = value(state) if state else {"op": "missing"}
    other["fields"]["jurisdiction"] = value(gleif_jurisdiction) if gleif_jurisdiction else {"op": "missing"}
    return record, other


def test_a_waterfall_pass_may_compare_the_jurisdiction_and_rechecks_it_on_the_stage_rows():
    """A pass that compares the state of incorporation (ticket 250; operator, 2026-11-16: "engine change for
    jurisdiction", "Option 1", "build option 2") agrees for one jurisdiction, and not for two, a missing one, or a
    code the crosswalk does not know."""
    rule = with_args(_pass(CITY_OR_POSTCODE), "waterfall_pass@1", compare=["jurisdiction"])
    assert _passes(rule, *jurisdictional())
    assert not _passes(rule, *jurisdictional(gleif_jurisdiction="US-NY"))
    assert not _passes(rule, *jurisdictional(state=None))
    assert not _passes(rule, *jurisdictional(gleif_jurisdiction=None))
    # Another country's code goes through the pinned crosswalk (ticket 250, option 2): A1 is British Columbia, E9
    # the Cayman Islands; a state of one country never agrees with another's.
    assert _passes(rule, *jurisdictional(state="A1", gleif_jurisdiction="CA-BC"))
    assert _passes(rule, *jurisdictional(state="E9", gleif_jurisdiction="KY"))
    assert not _passes(rule, *jurisdictional(state="A1", gleif_jurisdiction="CA-AB"))
    assert not _passes(rule, *jurisdictional(state="ZZ", gleif_jurisdiction="CA-BC"))  # no such code


def test_the_jurisdiction_pass_is_switched_on_after_the_name_pass():
    """Ticket 250 (operator, 2026-11-16: "Switch on"): the policy acts on it, and it follows the name pass so it takes
    only what that left."""
    from edgar_warehouse.mdm.activation import activated

    rule = _pass("sec-gleif-name-jurisdiction")
    assert [t["args"]["compare"] for t in rule["when"] if t["primitive"] == "waterfall_pass@1"] == [["jurisdiction"]]
    assert activated(_POLICY, "company", rule, "bind")
    spec = waterfall_passes.spec(_POLICY)
    assert [p["pass"] for p in spec["passes"]] == ["name and city or postcode", "name and jurisdiction"]
