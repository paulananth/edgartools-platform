"""A load's quality results read by data quality dimension, from the summaries Bookkeeping makes. Invented."""
from bezalel import quality_audit
from bezalel.bookkeeping.clean import quality as evidence
from bezalel.mdm import quality
from bezalel.rules import files
from bezalel.silver_writer import checks

RUN = {"state": "complete", "created_at": "2026-12-26T00:00:00+00:00"}


def silver(run, key, table, outcomes):
    reference = evidence.work_unit_reference(run, "land", key)
    return ("land", key, {"version": 2, "quality": {
        "run_id": run, "step": "land", "work_unit_ref": reference, "table": table,
        "observed_at": "2026-12-26T00:00:00+00:00",
        "checks": {check: {"kind": kind, "failure_action": "flag", "rows_checked": checked, "rows_failed": failed}
                   for check, kind, checked, failed in outcomes}}})


def master(run, key, source, checked, failed, unknown):
    reference = evidence.work_unit_reference(run, "merge", key)
    return ("merge", key, {"quality": {
        "version": 1, "run_id": run, "step": "merge", "work_unit_ref": reference,
        "observed_at": "2026-12-26T00:00:00+00:00",
        "sources": [{"table": source, "rule_version": "invented", "checks": {"name_is_filled": {
            "kind": "present@1", "failure_action": "flag", "rows_checked": checked, "rows_failed": failed,
            "rows_expected": checked + unknown, "rows_unknown": unknown}}}]}})


def test_every_check_type_measures_one_of_the_six_dimensions():
    named = {found.dimension for found in checks.TEST_TYPES.values()} | set(quality.DIMENSIONS.values())
    assert named <= set(quality_audit.DIMENSIONS)
    assert set(quality.DIMENSIONS) == set(quality.CHECKS)


def test_results_are_summed_by_table_and_dimension_and_a_dimension_with_no_check_is_not_a_pass():
    first = evidence.of_receipts("r1", RUN, [silver("r1", "a", "filing", [("a_is_filled", "not_null", 10, 1),
                                                                         ("a_is_no_na", "stand_in", 10, 0)])], [])
    second = evidence.of_receipts("r2", RUN, [silver("r2", "b", "filing", [("a_is_filled", "not_null", 5, 2)])], [])
    audit = quality_audit.by_dimension([first, second], ["filing", "unchecked"])
    assert audit["filing"]["completeness"] == {"checks": 2, "checked": 25, "failed": 3, "unknown": 0}
    assert audit["filing"]["accuracy"] is None
    assert set(audit["unchecked"].values()) == {None}
    said = quality_audit.lines(audit, {"built"})
    assert "filing\tcompleteness\t3 of 25 row checks failed, 2 checks" in said
    assert "unchecked\tvalidity\tnot measured" in said


def test_a_master_check_counts_the_rows_it_could_not_decide_and_no_other():
    summary = evidence.of_receipts("r3", RUN, [], [master("r3", "a", "invented.source.v1", 8, 1, 2)])
    assert quality_audit.by_dimension([summary])["invented.source.v1"]["completeness"] == {
        "checks": 1, "checked": 8, "failed": 1, "unknown": 2}


def test_a_built_table_says_its_results_are_not_kept():
    said = quality_audit.lines(quality_audit.by_dimension([], ["built"]), {"built"})
    assert "built\tvalidity\tresults not kept" in said


def test_column_fill_and_a_table_that_was_not_counted_are_said():
    assert quality_audit.filled_line("filing", (4, {"a": 4, "b": 1})) == (
        "filing\tcolumns\t1 of 2 columns full in 4 rows, least filled b 1 of 4")
    assert quality_audit.filled_line("filing", (0, {"a": 0})) == "filing\tcolumns\tnot measured: no rows"
    assert quality_audit.filled_line("filing", "QueryCanceled") == "filing\tcolumns\tnot counted: QueryCanceled"


def test_a_check_that_tested_no_row_is_not_a_pass():
    summary = evidence.of_receipts("r4", RUN, [silver("r4", "a", "filing", [("a_is_filled", "not_null", 0, 0)])], [])
    assert "filing\tcompleteness\tnot measured" in quality_audit.lines(quality_audit.by_dimension([summary]))


def test_a_declared_target_names_the_tables_its_steps_write():
    """A validated configuration drops a step's input, so the table is read from the rules document itself."""
    assert quality_audit.silver_tables(files.source("gleif"), "parent-exceptions") == {
        "gleif_parent_exception": "silver.land", "gleif_parent_exception_reference": "silver.land"}
