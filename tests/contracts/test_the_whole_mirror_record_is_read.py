"""Readiness and a reset read the mirror record with each ark's part, so a mirror that holds only the platform's tables is never right."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "skills/data-operations/scripts"), str(ROOT / "skills/data-platform/scripts/exposure")]
import mirror_run  # noqa: E402
import mirror_sql  # noqa: E402
import readiness  # noqa: E402

PLATFORM, WHOLE = ["mdm.person"], ["mdm.person", "silver.visit"]


@pytest.fixture(autouse=True)
def record(tmp_path, monkeypatch):
    """An invented record: the platform lists a person, an ark's part a visit."""
    files = {"MANAGED": ("mirror.yaml", "mirror: m\npostgres_database: data\ntables:\n- {layer: mdm, table: person}\n",
                         "tables:\n- {layer: silver, table: visit}\n"),
             "EXPOSURE": ("sharing.yaml", "layers:\n  mdm: {source_schema: mdm}\n  silver: {source_schema: silver}\ntables:\n- {layer: mdm, table: person}\n",
                          "tables:\n- {layer: silver, table: visit}\n"),
             "NAMES": ("snowflake.yaml", "mirror: {database: TARGET}\n", None)}
    for name, (file, platform, ark) in files.items():
        (tmp_path / file).write_text(platform)
        if ark:
            (tmp_path / file.replace(".yaml", ".clinic.yaml")).write_text(ark)
        monkeypatch.setattr(mirror_sql, name, tmp_path / file)


def listing(tables):
    return [dict(zip(("SOURCE_SCHEMA_NAME", "SOURCE_TABLE_NAME"), name.split("."), strict=True)) | {"STATE": "REPLICATING"} for name in tables]


def test_readiness_names_an_arks_table_the_mirror_lacks():
    assert readiness.mirror_fact(lambda statement: listing(WHOLE)) == "exact"
    assert "silver.visit" in readiness.mirror_fact(lambda statement: listing(PLATFORM))


def test_a_reset_rebinds_an_arks_table_too(monkeypatch):
    suspended = {"MIRROR_NAME": "m", "STATUS": "SUSPENDED", "POSTGRES_DATABASE": "data", "TARGET_DATABASE": "TARGET"}
    monkeypatch.setattr(mirror_run, "run_mirror_statement", lambda sql: [suspended])
    monkeypatch.setattr(mirror_run, "publication_tables", lambda stores, managed: PLATFORM)
    [checklist] = mirror_run.reconcile_publication(Path("unused"), approved_digest=None)
    assert checklist["add"] == ["silver.visit"]


def test_a_resets_readback_refuses_a_mirror_without_an_arks_table():
    rows = [{key.lower(): value for key, value in row.items()} for row in listing(WHOLE)]
    mirror_run.verify_progress_unit("readback", rows)
    with pytest.raises(SystemExit, match="silver.visit"):
        mirror_run.verify_progress_unit("readback", rows[:1])
