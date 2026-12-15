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


def test_a_table_with_no_dq_check_is_refused_and_named():
    manifest = invented_manifest(table("tested_visit", 1), table("bare_visit", 0))

    with pytest.raises(ValueError, match="bare_visit") as refused:
        autoontology.build_snowflake_connection(manifest, CONNECTION)

    assert "tested_visit" not in str(refused.value)


def test_the_manifest_counts_the_dq_checks_of_each_requirement_spec(tmp_path):
    (tmp_path / "checked.yaml").write_text(
        "table: checked\ndq_checks:\n- {id: a}\n- {id: b}\n")
    (tmp_path / "bare.yaml").write_text("table: bare\n")
    (tmp_path / "folder").mkdir()
    config = {"tables": [{"layer": "silver", "table": "checked", "requirement": "checked.yaml"},
                         {"layer": "silver", "table": "bare", "requirement": "bare.yaml"},
                         {"layer": "mdm", "table": "folded", "requirement": "folder"}]}

    assert exposure_manifest.requirement_tests(config, tmp_path) == {"checked.yaml": 2, "bare.yaml": 0, "folder": 0}
