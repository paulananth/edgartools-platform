"""DQ checks are listed under one key, `dq_checks`, in a silver spec and in a quality block; invented data only."""
import pytest

from bezalel.control_contract import Blocked
from bezalel.mdm.quality import QualityError, check_quality
from bezalel.silver_writer import checks
from bezalel.silver_writer import spec as silver_spec
from tests.support.silver_spec import a_spec

SILVER_CHECK = {"id": "allowed", "check": "in_set", "column": "member_id", "values": ["invented-a"], "on_fail": "flag",
                "why": "Invented quality policy"}
MDM_CHECK = {"id": "name_present", "test": "present@1", "value": "fields.name", "on_fail": "flag"}


def test_a_silver_spec_lists_its_dq_checks_under_dq_checks_only():
    silver_spec.check(a_spec(table="invented_visit", dq_checks=[SILVER_CHECK]))
    with pytest.raises(Blocked, match="A silver table spec holds"):
        silver_spec.check(a_spec(table="invented_visit", checks=[SILVER_CHECK]))


def test_a_quality_block_lists_its_dq_checks_under_dq_checks_only():
    check_quality({"version": "invented-quality-v1", "dq_checks": [MDM_CHECK]})
    with pytest.raises(QualityError, match="dq_checks"):
        check_quality({"version": "invented-quality-v1", "checks": [MDM_CHECK]})


def test_a_combination_lists_its_dq_checks_under_dq_checks_only():
    from bezalel.control_contract import canonical
    from bezalel.rules import source_engine
    rows = [{"id": "k", "value": 1, "fence": "ok"}]
    inputs = {"raw": {"artifacts": [{"tables": {"rows": rows}}]}}

    def combined(key, expected):
        table = {"source": "raw", "table": "rows", key: {"fence": expected}, "where": {}, "joins": {}}
        return source_engine.combine_tables({"max_rows": 10, "groups": {}, "tables": {"out": table}}, inputs, canonical)

    assert combined("dq_checks", "ok") == {"out": rows}
    with pytest.raises(Exception, match="Combination row check failed: fence"):
        combined("dq_checks", "wrong")
    with pytest.raises(Exception, match="dq_checks"):
        combined("checks", "ok")


REVIEW = {"profiled": "2026-12-16", "rows": 10, "findings": 0}


def test_a_silver_spec_may_state_a_review_of_its_profile_and_a_review_that_is_not_whole_is_refused():
    silver_spec.check(a_spec(table="invented_visit", dq_review=REVIEW))
    for broken in ({**REVIEW, "findings": 2}, {**REVIEW, "words": ["a person"]}, {"profiled": "2026-12-16"}):
        with pytest.raises(Blocked, match="dq_review"):
            silver_spec.check(a_spec(table="invented_visit", dq_review=broken))


def test_a_list_check_reads_a_true_or_false_column_and_counts_the_rows_outside_it():
    paid = {"name": "paid", "type": "BOOLEAN", "nullable": True, "definition": None, "source": "visit.paid",
            "sensitivity": "none"}
    spec = a_spec()
    spec["columns"] = [*spec["columns"], paid]
    check = {"id": "visit_was_not_left_unpaid", "check": "in_set", "column": "paid", "values": [True], "on_fail": "flag",
             "why": "Invented quality policy"}
    spec["dq_checks"] = [check]
    silver_spec.check(spec)
    _, report = checks.run(spec, [{"paid": True}, {"paid": False}, {"paid": None}])
    assert report["checks"]["visit_was_not_left_unpaid"]["rows_failed"] == 1
    with pytest.raises(Blocked, match="values"):
        silver_spec.check(spec | {"dq_checks": [check | {"values": ["yes"]}]})
