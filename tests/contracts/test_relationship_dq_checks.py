"""The silver relationship tables state quality checks; each flags the rows that break it. Invented rows only."""
import pytest
import yaml

from bezalel.rules import files
from bezalel.silver_writer import checks

LINK = {"relationship_id": "r1", "relationship_type": "INVENTED_TYPE", "scope": "all", "valid_from_basis": "stated",
        "valid_to_basis": None}


def failed(report):
    return {name: found["rows_failed"] for name, found in report["checks"].items()}


def spec(name):
    return yaml.safe_load((files.INSTALL / "rules" / "silver" / f"silver-{name}.yaml").read_text())


@pytest.mark.parametrize("name", ["relationship", "relationship-evidence", "relationship-path"])
def test_each_spec_states_checks_the_writer_accepts(name):
    held = spec(name)

    assert held["dq_checks"]
    checks.check(held, [c["name"] for c in held["columns"]])


def test_a_link_with_a_basis_other_than_stated_or_observed_is_flagged():
    rows = [LINK, {**LINK, "relationship_id": "r2", "valid_from_basis": "guessed"},
            {**LINK, "relationship_id": "r3", "valid_to_basis": "observed"}]

    kept, report = checks.run(spec("relationship"), rows)
    counts = failed(report)

    assert len(kept) == 3
    assert counts["basis_of_start_is_stated_or_observed"] == 1 and counts["basis_of_end_is_stated_or_observed"] == 0


def test_an_id_that_carries_two_types_or_two_scopes_is_flagged():
    rows = [LINK, {**LINK, "relationship_type": "OTHER_TYPE"}, {**LINK, "relationship_id": "r2"}]

    _, report = checks.run(spec("relationship"), rows)
    counts = failed(report)

    assert counts["one_type_per_relationship"] == 2 and counts["one_scope_per_relationship"] == 0


def test_a_chain_step_numbered_below_one_is_flagged():
    rows = [{"relationship_id": "r1", "relationship_type": "T", "position": 1},
            {"relationship_id": "r1", "relationship_type": "T", "position": 0}]

    _, report = checks.run(spec("relationship-path"), rows)
    counts = failed(report)

    assert counts["step_position_from_one"] == 1 and counts["one_type_per_relationship"] == 0
