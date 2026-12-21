"""A load's check counts reach the catalog, and a registered rule with no count is named; invented data only."""
from pathlib import Path

from bezalel.bookkeeping.clean import quality
from bezalel.rules import files, quality_publish
from tests.contracts.test_catalog_publication import CatalogServer
from tests.support.silver_spec import a_spec

RUN = "00000000-0000-4000-8000-000000000001"


class Server(CatalogServer):
    """The catalog server of the publication test, which also keeps the test results posted to a case."""

    RESULTS = "/dataQuality/testCases/testCaseResults/"

    def __init__(self):
        super().__init__()
        self.posted = {}

    def __call__(self, method, path, body=None, params=None):
        if path.startswith(self.RESULTS):
            held = self.posted.setdefault(path.split("/")[4], [])
            if method == "POST":
                held.append(body)
                return body
            return {"data": [row for row in held if params["startTs"] <= row["timestamp"] <= params["endTs"]]}
        return super().__call__(method, path, body, params)


def rules_with_two_checks(tmp_path):
    rules = tmp_path / "rules"
    (rules / "merge").mkdir(parents=True)
    (rules / "merge" / "policy.yaml").write_text("version: invented\n")
    folder = tmp_path / "sources" / "units"
    folder.mkdir(parents=True)
    (folder / "source.yaml").write_text(files.dumps({"source": "units"}))
    (folder / "profile.yaml").write_text(files.dumps({"source": "units"}))
    columns = [{"name": "unit_id", "type": "BIGINT", "nullable": False, "definition": "The unit.", "source": "u.id",
                "sensitivity": "none"},
               {"name": "share", "type": "DECIMAL(9,4)", "nullable": True, "definition": "A share.", "source": "u.share",
                "sensitivity": "none"}]
    spec = a_spec(table="unit_share", definition="One share of a unit.", columns=columns, key=["unit_id"], links=[],
                  holds_no_master=True, partition=["unit_id"],
                  time={"as_of": None, "as_at": "loaded_at", "event_time": None},
                  dq_checks=[{"id": "share_not_negative", "check": "at_least", "column": "share", "minimum": 0,
                              "why": "A share is never below nothing.", "on_fail": "flag"},
                             {"id": "share_at_most_100", "check": "at_least", "column": "share", "minimum": -100,
                              "why": "A second invented rule.", "on_fail": "flag"}])
    (folder / "silver-unit.yaml").write_text(files.dumps(spec))
    return rules


def receipt(checks):
    return {"version": 2, "quality": {
        "run_id": RUN, "step": "land_unit_share", "work_unit_ref": quality.work_unit_reference(RUN, "land_unit_share", "u1"),
        "table": "unit_share",
        "observed_at": "2026-12-14T12:00:00+00:00", "rows_checked": 10, "rows_flagged": 0, "rows_refused": 0,
        "checks": {name: {"kind": "at_least", "failure_action": "flag", "rows_checked": 10, "rows_failed": failed}
                   for name, failed in checks.items()}}}


def test_receipts_become_catalog_results_by_case_name():
    summary = quality.of_receipts(RUN, {"state": "complete"}, [("land_unit_share", "u1", receipt({"share_not_negative": 3}))], [])
    assert summary["status"] == "failed"
    entry, = quality.catalog_results(summary)["unit_share.share_not_negative"]
    assert (entry["rows_checked"], entry["rows_failed"], entry["on_fail"]) == (10, 3, "flag")


def test_a_rule_with_no_result_is_named_and_the_results_that_exist_are_sent(tmp_path):
    rules = rules_with_two_checks(tmp_path)
    server = Server()
    summary = quality.of_receipts(RUN, {"state": "complete"}, [("land_unit_share", "u1", receipt({"share_not_negative": 3}))], [])

    answer = quality_publish.publish(rules, summary, {"unit_share"}, {"OPENMETADATA_URL": "http://x", "OPENMETADATA_TOKEN": "t"},
                                     connect=lambda url, token: server)

    assert answer["sent"] == 1
    assert answer["missing"] == ["unit_share.share_at_most_100"]


def test_a_load_with_no_catalog_configured_still_names_the_missing_rule(tmp_path):
    rules = rules_with_two_checks(tmp_path)
    summary = quality.of_receipts(RUN, {"state": "complete"}, [("land_unit_share", "u1", receipt({"share_not_negative": 0, "share_at_most_100": 0}))], [])

    answer = quality_publish.publish(rules, summary, {"unit_share"}, {})

    assert answer == {"sent": 0, "missing": [], "certified_failing": [], "certified_missing": [],
                      "note": "not published: no catalog address and token configured"}


def test_a_rule_that_fails_on_planted_rows_is_a_failed_result_with_its_row_count():
    from bezalel.silver_writer import checks
    from bezalel.workers.silver_land import _quality_identity, _quality_observation

    spec = a_spec(table="unit_share", columns=[
        {"name": "unit_id", "type": "BIGINT", "nullable": False, "definition": None, "source": "u.id", "sensitivity": "none"},
        {"name": "share", "type": "DECIMAL(9,4)", "nullable": True, "definition": None, "source": "u.share",
         "sensitivity": "none"}], key=["unit_id"], load_mode="append",
        dq_checks=[{"id": "share_not_negative", "check": "at_least", "column": "share", "minimum": 0,
                    "why": "A share is never below nothing.", "on_fail": "flag"}])
    planted = [{"unit_id": 1, "share": "5"}, {"unit_id": 2, "share": "-1"}, {"unit_id": 3, "share": "-7"},
               {"unit_id": 4, "share": None}]
    _, report = checks.run(spec, planted)
    claim = {"run_id": RUN, "step": "land_unit_share", "key": "unit-1", "attempt": 1}
    observation = _quality_observation(_quality_identity({"claim": claim}, "unit_share", spec), [report],
                                       "2026-12-14T12:00:00+00:00")

    summary = quality.of_receipts(RUN, {"state": "complete"}, [("land_unit_share", "unit-1", {"version": 2, "quality": observation})], [])

    result, = summary["results"]
    assert (summary["status"], result["status"], result["rows_checked"], result["rows_failed"]) == ("failed", "failed", 4, 2)


def test_a_receipt_of_another_unit_is_refused():
    import pytest

    from bezalel.control_contract import Blocked

    with pytest.raises(Blocked, match="another run, step or unit"):
        quality.of_receipts(RUN, {"state": "complete"}, [("land_unit_share", "other-unit", receipt({"share_not_negative": 0}))], [])


def test_a_run_keeps_its_check_counts_beside_its_input_manifest_for_a_catalog_that_was_down(tmp_path, monkeypatch):
    """Once the units' receipts are cleaned away, the catalog step after the load still reads the run's counts."""
    from types import SimpleNamespace

    from bezalel.bookkeeping.clean import cli as bookkeeping
    from bezalel.bookkeeping.clean.artifacts import Artifacts
    from bezalel.rules import cli, local

    kept = Artifacts()
    unit = kept.put(tmp_path.as_uri(), receipt({"share_not_negative": 3}))
    inputs = {"uri": (tmp_path / "bundle-001-a" / "manifest" / "inputs.json").as_uri(), "sha256": "1" * 64}
    book = SimpleNamespace(artifacts=kept, close=lambda: None,
                           status=lambda run_id, limit: {"run": {"state": "complete", "submission": {"inputs": inputs}}})
    config = {"steps": [{"name": "land_unit_share", "operation": "silver.land", "checks": [quality.QUALITY_CHECK]}]}
    items = [{"step": "land_unit_share", "key": "u1", "unit": {"keys": {"silver": "unit_share"}}}]
    monkeypatch.setattr(bookkeeping, "configured_bookkeeping", lambda: book)

    local._tell_catalog(book, RUN, config, items, {("land_unit_share", "u1"): unit}, tmp_path / "no rules here")
    Path(unit["uri"].removeprefix("file://")).unlink()

    result, = cli._bookkeeping_quality(RUN)["results"]
    assert (result["check"], result["rows_checked"], result["rows_failed"]) == ("share_not_negative", 10, 3)


def test_two_runs_whose_input_manifests_share_a_folder_each_keep_their_own_counts(tmp_path):
    from types import SimpleNamespace

    from bezalel.bookkeeping.clean.artifacts import Artifacts

    def inputs(run_id, limit):
        return {"run": {"submission": {"inputs": {"uri": (tmp_path / f"{run_id}.json").as_uri(), "sha256": "1" * 64}}}}
    book = SimpleNamespace(artifacts=Artifacts(), status=inputs)
    for run_id in ("run-a", "run-b"):
        quality.keep(book, run_id, {"run_id": run_id, "results": []})

    assert [quality.kept(book, run_id)["run_id"] for run_id in ("run-a", "run-b")] == ["run-a", "run-b"]


def test_kept_counts_that_cannot_be_read_are_an_error_and_only_missing_ones_are_none(tmp_path):
    from types import SimpleNamespace

    import pytest

    from bezalel.bookkeeping.clean.artifacts import Artifacts
    from bezalel.control_contract import Blocked

    inputs = {"uri": (tmp_path / "inputs.json").as_uri(), "sha256": "1" * 64}
    book = SimpleNamespace(artifacts=Artifacts(), status=lambda run_id, limit: {"run": {"submission": {"inputs": inputs}}})
    assert quality.kept(book, RUN) is None
    (tmp_path / f"quality-{RUN}.json").mkdir()  # there, and unreadable
    with pytest.raises(Blocked, match="unreadable"):
        quality.kept(book, RUN)


def test_the_run_ends_with_a_note_when_the_catalog_plan_cannot_be_made(tmp_path):
    from types import SimpleNamespace

    from bezalel.rules import local

    config = {"steps": [{"name": "land_unit_share", "operation": "silver.land", "checks": [quality.QUALITY_CHECK]}]}
    items = [{"step": "land_unit_share", "key": "u1", "unit": {"keys": {"silver": "unit_share"}}}]
    book = SimpleNamespace(artifacts=SimpleNamespace(json=lambda ref: receipt({"share_not_negative": 3})))

    answer = local._tell_catalog(book, RUN, config, items, {("land_unit_share", "u1"): {}}, tmp_path / "no rules here")

    assert answer["sent"] == 0 and answer["note"].startswith("not published")


def test_a_merge_receipt_gives_one_result_for_each_mastered_record_rule_with_its_row_count():
    reference = quality.work_unit_reference(RUN, "merge_units", "u1")
    merged = {"quality": {"version": 1, "run_id": RUN, "step": "merge_units", "work_unit_ref": reference,
                          "observed_at": "2026-12-14T12:00:00+00:00",
                          "sources": [{"table": "units.v1", "rule_version": "units-v1", "checks": {
                              "name_present": {"kind": "present@1", "failure_action": "flag", "rows_checked": 10,
                                               "rows_failed": 2, "rows_expected": 10, "rows_unknown": 0}}}]}}

    summary = quality.of_receipts(RUN, {"state": "complete", "created_at": "2026-12-14T11:00:00+00:00"}, [], [("merge_units", "u1", merged)])

    result, = quality.catalog_results(summary)["units.v1.name_present"]
    assert (summary["status"], result["rows_checked"], result["rows_failed"], result["on_fail"]) == ("failed", 10, 2, "flag")


def test_a_delivery_with_no_rows_or_no_bad_rows_still_gives_each_rule_a_passed_result(tmp_path):
    from bezalel.silver_writer import checks
    from bezalel.workers.silver_land import _quality_identity, _quality_observation

    spec = a_spec(table="unit_share", columns=[
        {"name": "unit_id", "type": "BIGINT", "nullable": False, "definition": None, "source": "u.id", "sensitivity": "none"},
        {"name": "share", "type": "DECIMAL(9,4)", "nullable": True, "definition": None, "source": "u.share",
         "sensitivity": "none"}], key=["unit_id"], load_mode="append",
        dq_checks=[{"id": "share_not_negative", "check": "at_least", "column": "share", "minimum": 0,
                    "why": "A share is never below nothing.", "on_fail": "flag"}])
    claim = {"run_id": RUN, "step": "land_unit_share", "key": "unit-1", "attempt": 1}
    for delivered, checked in (([], 0), ([{"unit_id": 1, "share": "5"}], 1)):
        reports = [checks.run(spec, delivered)[1]] if delivered else []
        observation = _quality_observation(_quality_identity({"claim": claim}, "unit_share", spec), reports,
                                           "2026-12-14T12:00:00+00:00")
        summary = quality.of_receipts(RUN, {"state": "complete"}, [("land_unit_share", "unit-1",
                                                                       {"version": 2, "quality": observation})], [])
        result, = summary["results"]
        assert (result["status"], result["rows_checked"], result["rows_failed"]) == ("passed", checked, 0)


def test_the_report_names_a_certified_dataset_rule_that_fails_with_its_action_and_row_count(tmp_path):
    rules = rules_with_two_checks(tmp_path)
    source = tmp_path / "sources" / "units" / "source.yaml"
    source.write_text(files.dumps({"source": "units", "owner": "data-engineering-team", "certified": {
        "date": "2026-12-14",
        "tables": ["unit_share"]}}))
    summary = quality.of_receipts(RUN, {"state": "complete"}, [("land_unit_share", "u1", receipt(
        {"share_not_negative": 3, "share_at_most_100": 0}))], [])

    answer = quality_publish.publish(rules, summary, {"unit_share"}, {})

    assert answer["certified_failing"] == [
        {"rule": "unit_share.share_not_negative", "failure_action": "flag", "rows_failed": 3}]


def test_a_dataset_that_is_not_certified_is_not_in_the_report(tmp_path):
    rules = rules_with_two_checks(tmp_path)
    summary = quality.of_receipts(RUN, {"state": "complete"}, [("land_unit_share", "u1", receipt(
        {"share_not_negative": 3, "share_at_most_100": 0}))], [])

    assert quality_publish.publish(rules, summary, {"unit_share"}, {})["certified_failing"] == []


def test_the_report_names_a_certified_dataset_rule_that_has_no_result(tmp_path):
    rules = rules_with_two_checks(tmp_path)
    (tmp_path / "sources" / "units" / "source.yaml").write_text(files.dumps({
        "source": "units", "owner": "data-engineering-team", "certified": {
            "date": "2026-12-14",
            "tables": ["unit_share"]}}))
    summary = quality.of_receipts(RUN, {"state": "complete"}, [("land_unit_share", "u1", receipt({"share_not_negative": 0}))], [])

    answer = quality_publish.publish(rules, summary, {"unit_share"}, {})

    assert answer["certified_missing"] == ["unit_share.share_at_most_100"]
