"""AutoOntology reads only tables that have a DQ Check; invented data only."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "skills/data-platform/scripts/exposure"))

import autoontology  # noqa: E402
import exposure_manifest  # noqa: E402

from tests.support.exposure import invented_manifest  # noqa: E402

CONNECTION = "snowflake://reader:secret@invented-account?warehouse=W&database=INVENTED_MIRROR&role=INVENTED_READER"


def table(name, tests):
    return {"layer": "silver", "table": name, "description": "Invented.", "columns": [("id", "BIGINT", "The id.")], "tests": tests}


def test_a_table_with_a_dq_check_is_in_the_connection():
    manifest = invented_manifest(table("tested_visit", 2))

    connection = autoontology.build_snowflake_connection(manifest, CONNECTION)

    assert "TESTED_VISIT" in connection["table_allow_regex"]


def test_a_table_with_no_dq_check_is_left_out_and_listed():
    manifest = invented_manifest(table("tested_visit", 1), table("bare_visit", 0))

    connection = autoontology.build_snowflake_connection(manifest, CONNECTION)

    assert "TESTED_VISIT" in connection["table_allow_regex"] and "BARE_VISIT" not in connection["table_allow_regex"]
    assert autoontology.untested_tables(manifest) == ["bare_visit"]
    assert autoontology.approved_identities(manifest) == {("SILVER", "TESTED_VISIT")}


def test_a_manifest_with_no_tested_table_is_refused_and_names_every_table():
    manifest = invented_manifest(table("bare_visit", 0), table("bare_lab", 0))

    with pytest.raises(ValueError, match="bare_lab, bare_visit"):
        autoontology.build_snowflake_connection(manifest, CONNECTION)


def test_the_manifest_counts_the_dq_checks_of_each_requirement_spec(tmp_path):
    (tmp_path / "checked.yaml").write_text(
        "table: checked\ndq_checks:\n- {id: a}\n- {id: b}\n")
    (tmp_path / "bare.yaml").write_text("table: bare\n")
    (tmp_path / "folder").mkdir()
    config = {"tables": [{"layer": "silver", "table": "checked", "requirement": "checked.yaml"},
                         {"layer": "silver", "table": "bare", "requirement": "bare.yaml"},
                         {"layer": "mdm", "table": "folded", "requirement": "folder"}]}

    assert exposure_manifest.requirement_tests(config, tmp_path) == {"checked.yaml": 2, "bare.yaml": 0, "folder": 0}


def test_configuring_reports_the_tables_it_left_out(monkeypatch):
    manifest = invented_manifest(table("tested_visit", 1), table("bare_visit", 0))
    monkeypatch.setattr(autoontology, "read_back_identities", lambda *a, **k: {("SILVER", "TESTED_VISIT")})
    monkeypatch.setattr(autoontology, "compilation_outcome", lambda status: None)

    def request(method, url, **keys):
        return {"success": True, "schemas": ["SILVER"]} if url.endswith("/test") else {}

    answer = autoontology.configure_connection("http://invented", "key", manifest, CONNECTION, request=request)

    assert answer["left_out"] == ["bare_visit"]


def test_a_requirement_spec_with_a_review_of_its_profile_counts_as_tested(tmp_path):
    (tmp_path / "reviewed.yaml").write_text("table: reviewed\ndq_review: {profiled: '2026-12-16', rows: 5, findings: 0, words: [ok]}\n")

    assert exposure_manifest.requirement_tests({"tables": [{"requirement": "reviewed.yaml"}]}, tmp_path) == {"reviewed.yaml": 1}
