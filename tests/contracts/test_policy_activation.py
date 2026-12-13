"""A matching policy can act only on the exact version and verdict authorized."""

from copy import deepcopy

import pytest

from edgar_warehouse.mdm.activation import activated, check_policy
from edgar_warehouse.mdm.primitives import UnknownPrimitive
from edgar_warehouse.mdm.store import Conflict


RULE = {
    "rule_id": "sec-company",
    "version": "2026-09-24",
    "family": "classification",
    "emits": ["company", "deferred"],
    "steps": [
        {
            "step": "1",
            "verdict": "company",
            "when": [
                {
                    "primitive": "field_in_set@1",
                    "args": {"field": "entity_type", "values": ["operating"]},
                }
            ],
        },
        {"step": "2", "verdict": "deferred", "otherwise": True},
    ],
}

def entry(**changes):
    body = {
        "kind": "company",
        "family": "classification",
        "rule_id": "sec-company",
        "rule_version": "2026-09-24",
        "verdict": "company",
    }
    body.update(changes)
    return body


def policy(rules=None, automatic=None):
    return {
        "version": "test",
        "required_consumers": ["journal"],
        "automatic_rules": automatic if automatic is not None else [],
        "kinds": {
            "company": {
                "version": "company-test",
                "rules": rules if rules is not None else [RULE],
            }
        },
    }


def test_declaration_alone_does_not_activate_a_verdict():
    assert not activated(policy(), "company", RULE, "company")
    active = policy(automatic=[entry()])
    check_policy(active)
    assert activated(active, "company", RULE, "company")
    assert not activated(active, "company", RULE, "deferred")
    assert not activated(active, "company", {**RULE, "version": "other-version"}, "company")


def test_a_policy_refuses_a_step_the_worker_cannot_execute():
    broken = deepcopy(RULE)
    broken["steps"][0]["when"][0]["primitive"] = "invented@1"
    with pytest.raises(UnknownPrimitive, match="invented@1"):
        check_policy(policy(rules=[broken]))


def test_a_policy_refuses_activation_of_an_undeclared_verdict():
    with pytest.raises(Conflict, match="verdict person"):
        check_policy(policy(automatic=[entry(verdict="person")]))
