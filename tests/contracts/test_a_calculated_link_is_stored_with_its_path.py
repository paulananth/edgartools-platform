"""A calculated link is stored beside the stated ones: no record states it, and its path names the links it walked. Invented links only."""
from bezalel.mastering.links import rows_of

DATES = {"valid_from": "2020-01-01T00:00:00+00:00", "valid_to": "2024-01-01T00:00:00+00:00"}


def test_a_calculated_link_is_stored_with_its_path_and_no_evidence():
    stated = {"relationship_id": "direct", "type": "PARENT", "scope": "accounting", "source_id": "child", "target_id": "holding",
              "derived": False, "last_seen": None, "evidence": [{"assertion_id": "a1"}],
              "periods": [{**DATES, "valid_from_basis": "stated", "valid_to_basis": "stated"}]}
    calculated = {"relationship_id": "ultimate", "type": "ULTIMATE", "scope": "accounting", "source_id": "child", "target_id": "holding",
                  "derived": True, "algorithm": "chain", "periods": [{**DATES, "path": ["direct"]}]}

    rows = rows_of([stated, calculated])

    assert [(row["relationship_id"], row["derived"], row["valid_from_basis"], row["valid_to_basis"]) for row in rows["relationship"]] == [
        ("direct", False, "stated", "stated"), ("ultimate", True, "observed", "observed")]
    assert [row["relationship_id"] for row in rows["relationship_evidence"]] == ["direct"]
    assert [(row["relationship_id"], row["position"], row["step_relationship_id"]) for row in rows["relationship_path"]] == [("ultimate", 1, "direct")]
