"""A load's quality results read by data quality dimension. Invented."""
from bezalel import quality_audit
from bezalel.mdm import quality
from bezalel.silver_writer import checks


def result(table, kind, check, checked, failed, status="passed"):
    return {"table": table, "kind": kind, "check": check, "rows_checked": checked, "rows_failed": failed, "status": status}


def test_every_check_type_measures_one_of_the_six_dimensions():
    named = {found.dimension for found in checks.TEST_TYPES.values()} | set(quality.DIMENSIONS.values())
    assert named <= set(quality_audit.DIMENSIONS)
    assert set(quality.DIMENSIONS) == set(quality.CHECKS)


def test_results_are_summed_by_table_and_dimension_and_a_dimension_with_no_check_is_not_a_pass():
    audit = quality_audit.by_dimension([
        {"results": [result("filing", "not_null", "a_is_filled", 10, 1), result("filing", "stand_in", "a_is_no_na", 10, 0)]},
        {"results": [result("filing", "not_null", "a_is_filled", 5, 2), result("filing", "pattern@1", "b_shape", 4, 0, "unknown")]},
    ])
    assert audit["filing"]["completeness"] == {"checks": 2, "checked": 25, "failed": 3, "unknown": 0}
    assert audit["filing"]["validity"] == {"checks": 1, "checked": 4, "failed": 0, "unknown": 4}
    assert audit["filing"]["accuracy"] is None
    said = quality_audit.lines(audit, {"filing": (4, {"a": 4, "b": 1})})
    assert "filing\ttimeliness\tnot measured" in said
    assert ("filing\tcompleteness\t3 of 25 failed, 2 checks; 1 of 2 columns full in 4 rows, least filled b 25.0%") in said
