"""The CSV table drafter writes a reader and a spec from a header row and its values."""
import importlib.util
import zipfile
from pathlib import Path

import yaml

SPEC = importlib.util.spec_from_file_location(
    "draft_csv_tables", Path(__file__).parents[2] / "skills/data-onboarding/scripts/draft_csv_tables.py")
draft_csv_tables = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(draft_csv_tables)


def plan(tmp_path, body):
    archive = tmp_path / "month.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("IA_Widget_20260101.csv", body)
        z.writestr("ERA_Widget_20260101.csv", body)
    return {"zip": str(archive), "parent": {"name": "filing_id", "header": "FilingID", "definition": "The parent record."}, "tables": [{
        "name": "widget", "definition": "One widget.", "grain": "one row per widget",
        "members": {"ia": "IA_Widget_*.csv", "era": "ERA_Widget_*.csv"},
        "parent_kinds": ["thing"], "parent_source_code": "x.v1", "parent_part": "adviser", "why": "A widget is a fact.",
        "names": {"3(c)(1) Exclusion": "relies_on_3c1"}}]}


def test_each_member_gets_a_reader_and_the_table_one_spec_with_measured_types(tmp_path):
    body = "FilingID,%Owned Funds,Gross Value,3(c)(1) Exclusion,Name\n1,5,10.25,Y,Alpha\n2,7,3.5,N,\n"
    written = draft_csv_tables.draft(plan(tmp_path, body), tmp_path / "out")
    assert sorted(written) == ["silver-widget.yaml", "widget-era-csv.yaml", "widget-ia-csv.yaml"]
    spec = yaml.safe_load((tmp_path / "out/silver-widget.yaml").read_text())
    types = {c["name"]: (c["type"], c["nullable"]) for c in spec["columns"]}
    assert types["percent_owned_funds"] == ("BIGINT", False)
    assert types["gross_value"] == ("DECIMAL(8,2)", False)
    assert types["relies_on_3c1"] == ("VARCHAR", False)
    assert types["name"] == ("VARCHAR", True)
    assert spec["load_mode"] == "upsert" and spec["key"] == ["filing_id", "row"]
    reader = yaml.safe_load((tmp_path / "out/widget-era-csv.yaml").read_text())
    assert reader["read"]["member"] == "ERA_Widget_*.csv"
    assert reader["read"]["tables"]["widget"]["columns"]["percent_owned_funds"]["text"]["path"] == "%Owned Funds"


def test_a_header_starting_with_a_digit_gets_a_letter_prefix():
    assert draft_csv_tables.column_name("3(c)(7) Exclusion") == "item_3_c_7_exclusion"


def test_a_tab_separated_delivery_is_read_by_tabs_and_drafts_a_tsv_reader(tmp_path):
    archive = tmp_path / "quarter.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("WIDGET.tsv", "FilingID\tGross Value\tName, Long\n1\t10.25\tAlpha, Inc\n2\t3.5\t\n")
    given = {"zip": str(archive), "delimiter": "tab", "parent": {"name": "filing_id", "header": "FilingID", "definition": "The parent record."},
             "tables": [{"name": "widget", "definition": "One widget.", "grain": "one row per widget", "member": "WIDGET.tsv",
                         "parent_kinds": ["thing"], "parent_source_code": "x.v1", "parent_part": "adviser", "why": "A widget is a fact."}]}
    draft_csv_tables.draft(given, tmp_path / "out")
    spec = yaml.safe_load((tmp_path / "out/silver-widget.yaml").read_text())
    assert {c["name"]: c["type"] for c in spec["columns"]}["gross_value"] == "DECIMAL(8,2)"
    assert "name_long" in {c["name"] for c in spec["columns"]}  # a comma inside a tab-separated header is part of its name
    reader = yaml.safe_load((tmp_path / "out/widget-csv.yaml").read_text())
    assert reader["read"]["format"] == "tsv" and reader["read"]["tables"]["widget"]["columns"]["name_long"]["text"]["path"] == "Name, Long"
