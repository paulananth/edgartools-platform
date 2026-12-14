"""One dataset's table as an Open Data Contract Standard contract: a view of the inventory, checked against the
official schema (ODCS 3.2.0, Apache 2.0, kept in tests/fixtures/odcs; from
https://github.com/bitol-io/open-data-contract-standard, schema/odcs-json-schema-v3.2.0.json)."""
import json
from copy import deepcopy
from pathlib import Path

import pytest
from jsonschema import Draft201909Validator

from bezalel.rules import inventory, odcs

SCHEMA = json.loads((Path(__file__).parent.parent / "fixtures" / "odcs" / "odcs-json-schema-v3.2.0.json").read_text())


def problems(contract: dict) -> list[str]:
    return [error.message for error in Draft201909Validator(SCHEMA).iter_errors(contract)]


def an_inventory_table():
    dataset = {"key": "visits", "owner": "data-engineering-team", "certified": None,
               "exposure": {"layer": "silver", "within_ceiling": True}, "feeds": [], "mastered_quality_rules": {}}
    table = {"name": "visit_row", "description": "One visit.", "grain": "one row per visit", "key": ["visit_id"],
             "load_mode": "append", "landed_by": ["silver"], "columns": [
                 {"name": "visit_id", "type": "BIGINT", "nullable": False, "definition": "The visit.", "sensitivity": "none"},
                 {"name": "share", "type": "DECIMAL(9,4)", "nullable": True, "definition": "A share.", "sensitivity": "personal"},
                 {"name": "visited_on", "type": "DATE", "nullable": True, "definition": "The day.", "sensitivity": "none"}],
             "quality_rules": [{"id": "share_not_negative", "kind": "at_least", "failure_action": "flag",
                                "why": "A share is never below nothing.", "case": "visit_row.share_not_negative",
                                "column": "share"}]}
    return {"version": "a" * 64, "datasets": [{**dataset, "tables": [table]}]}


def test_a_table_of_the_inventory_is_a_contract_the_official_schema_accepts():
    contract = odcs.export(an_inventory_table(), "visits", "visit_row")

    assert problems(contract) == []
    assert contract["version"] == "a" * 64 and contract["id"] == "visits.visit_row"
    visit_id, share, visited_on = contract["schema"][0]["properties"]
    assert (visit_id["logicalType"], visit_id["required"]) == ("integer", True)
    assert (share["logicalType"], share["classification"]) == ("number", "personal")
    assert visited_on["logicalType"] == "date"
    check, = contract["schema"][0]["quality"]
    assert (check["type"], check["severity"], check["description"]) == ("text", "warning", "A share is never below nothing.")
    assert {"property": "owner", "value": "data-engineering-team"} in contract["customProperties"]


@pytest.mark.parametrize("break_it", [
    lambda c: c.pop("apiVersion"),
    lambda c: c["schema"][0]["properties"][0].update(logicalType="integers"),
    lambda c: c.update(kind="Contract"),
])
def test_a_broken_copy_fails_the_schema_so_the_check_is_not_a_rubber_stamp(break_it):
    contract = deepcopy(odcs.export(an_inventory_table(), "visits", "visit_row"))
    break_it(contract)
    assert problems(contract)


def test_a_real_dataset_table_exports_to_a_valid_contract():
    held = inventory.build()
    dataset = next(d for d in held["datasets"] if d["key"] == "sec.ipo")
    table = dataset["tables"][0]["name"]

    contract = odcs.export(held, "sec.ipo", table)

    assert problems(contract) == []
    assert len(contract["schema"][0]["properties"]) == len(dataset["tables"][0]["columns"])


def test_an_unknown_table_is_refused():
    with pytest.raises(KeyError):
        odcs.export(an_inventory_table(), "visits", "no_such_table")
