"""The ISO currency and country code sets: each country's currencies are codes of the currency set, and every code has its parent."""

from __future__ import annotations

import json
from pathlib import Path

PUBLISHED = Path(__file__).resolve().parents[2] / "rules" / "reference" / "published"


def rows(code_set: str) -> dict[str, dict]:
    return {row["code"]: row for row in map(json.loads, (PUBLISHED / code_set / "1" / "canonical.jsonl").read_text().splitlines())}


def test_every_currency_a_country_names_is_a_valid_code_of_the_currency_set():
    currencies, countries = rows("iso-4217-currencies"), rows("iso-3166-countries")
    named = {to for row in countries.values() for set_, version, to, kind in row["crosswalk"] if (set_, version, kind) == ("iso-4217-currencies", "1", "exact")}
    assert named <= {code for code, row in currencies.items() if row["status"] == "valid"}
    assert len(named) == 164 and len([c for c, r in countries.items() if r["crosswalk"]]) == 246


def test_a_country_reads_up_through_its_sub_region_to_its_region():
    countries = rows("iso-3166-countries")
    chain = lambda code: [countries[code]["level"]] + (chain(countries[code]["parent_code"]) if countries[code]["parent_code"] else [])
    assert chain("DE") == ["country", "sub-region", "region"]
    assert sorted(c for c, r in countries.items() if r["parent_code"] is None and not c.isdigit()) == ["AQ"]  # no region in the UN list
    assert [c for c, r in countries.items() if r["parent_code"] and r["parent_code"] not in countries] == []


def test_the_euro_is_the_currency_of_more_than_one_country_and_the_testing_codes_are_invalid():
    countries, currencies = rows("iso-3166-countries"), rows("iso-4217-currencies")
    users = [c for c, r in countries.items() if ["iso-4217-currencies", "1", "EUR", "exact"] in r["crosswalk"]]
    assert len(users) > 15 and {"DE", "FR"} <= set(users)
    assert {c for c, r in currencies.items() if r["status"] == "invalid"} == {"XTS", "XXX"}
