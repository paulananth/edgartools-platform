"""A date in a delivery is profiled and drafted as a date, never as text."""
import io
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

SKILLS = Path(__file__).resolve().parents[2] / "skills"
sys.path += [str(SKILLS / "data-onboarding" / "scripts"), str(SKILLS / "data-profiling" / "scripts")]
import draft_csv_tables  # noqa: E402


def draft(tmp_path, values: dict[str, list[str]], **plan) -> tuple[dict, dict]:
    header = ["ID", *values]
    lines = ["\t".join(header)] + ["\t".join([str(i), *row]) for i, row in enumerate(zip(*values.values()))]
    delivery = tmp_path / "delivery.zip"
    with zipfile.ZipFile(delivery, "w") as archive:
        archive.writestr("T.tsv", "\n".join(lines) + "\n")
    draft_csv_tables.draft({
        "source": "invented", "zip": str(delivery), "delimiter": "tab",
        "parent": {"name": "id", "header": "ID", "definition": "The record."},
        "tables": [{"name": "t", "definition": "d", "grain": "g", "why": "w", "member": "T.tsv",
                    "parent_kinds": [], "parent_source_code": "invented.v1", "parent_part": "p"}], **plan}, tmp_path / "out")
    spec = yaml.safe_load((tmp_path / "out" / "silver-t.yaml").read_text())
    reader = yaml.safe_load((tmp_path / "out" / "t-csv.yaml").read_text())
    return {c["name"]: c["type"] for c in spec["columns"]}, reader["read"]["tables"]["t"]["columns"]


def test_a_date_written_with_a_month_name_is_drafted_as_a_date(tmp_path):
    types, read = draft(tmp_path, {"FILING_DATE": ["28-FEB-2026", ""]})
    assert types["filing_date"] == "DATE"
    assert read["filing_date"]["date"]["format"] == "%d-%b-%Y"


@pytest.mark.parametrize("values", [["01/02/2026"], [""], ["31-MAR-2026", "not yet"]])
def test_a_date_column_the_values_do_not_settle_stops_the_draft(tmp_path, values):
    with pytest.raises(SystemExit, match="filing_date"):
        draft(tmp_path, {"FILING_DATE": values})


def test_the_plan_states_a_format_the_values_cannot(tmp_path):
    types, read = draft(tmp_path, {"FILING_DATE": ["01/02/2026"]}, dates={"filing_date": "%m/%d/%Y"})
    assert (types["filing_date"], read["filing_date"]["date"]["format"]) == ("DATE", "%m/%d/%Y")


def test_the_publication_instant_is_a_timestamp(tmp_path):
    types, _ = draft(tmp_path, {"NAME": ["a"]})
    assert types["published"] == "TIMESTAMP WITH TIME ZONE"


@pytest.mark.parametrize("values, kind", [
    (["28-FEB-2026", "31-MAR-2026"], "DATE"),
    (["12/31/2025", "01/02/2026"], "DATE"),
    (["2026-01-01 10:00:00", "2026-01-01 10:00:00.250"], "TIMESTAMP"),
    (["31-MAR-2026", "not yet"], "VARCHAR"),
])
def test_the_profile_types_date_text_as_a_date(values, kind):
    duckdb = pytest.importorskip("duckdb")
    from profiling import profile

    con = duckdb.connect()
    con.execute("CREATE TABLE p (filed VARCHAR)")
    con.executemany("INSERT INTO p VALUES (?)", [[v] for v in values])
    assert profile.logical_type(profile.columns(con, "p")[0]) == kind


# How each value is written, the type it must get and what the reader must make of it.
WRITTEN = [
    (["2026-03-31", "2025-12-01"], "DATE", "2026-03-31"),
    (["2026/03/31"], "DATE", "2026-03-31"),
    (["2026.03.31"], "DATE", "2026-03-31"),
    (["20260331"], "DATE", "2026-03-31"),
    (["31-MAR-2026"], "DATE", "2026-03-31"),
    (["31-mar-2026"], "DATE", "2026-03-31"),
    (["31 Mar 2026"], "DATE", "2026-03-31"),
    (["31 March 2026"], "DATE", "2026-03-31"),
    (["31-March-2026"], "DATE", "2026-03-31"),
    (["Mar 31, 2026"], "DATE", "2026-03-31"),
    (["March 31, 2026"], "DATE", "2026-03-31"),
    (["March 31 2026"], "DATE", "2026-03-31"),
    (["2026-Mar-31"], "DATE", "2026-03-31"),
    (["03/31/2026", "1/2/2026"], "DATE", "2026-03-31"),
    (["31/03/2026"], "DATE", "2026-03-31"),
    (["03-31-2026"], "DATE", "2026-03-31"),
    (["31-03-2026"], "DATE", "2026-03-31"),
    (["31.03.2026"], "DATE", "2026-03-31"),
    (["03/31/2026 14:05:09"], "TIMESTAMP", "2026-03-31T14:05:09"),
    (["31-MAR-2026 14:05"], "TIMESTAMP", "2026-03-31T14:05:00"),
    (["3/31/2026 2:05:09 PM"], "TIMESTAMP", "2026-03-31T14:05:09"),
    (["2026-03-31 14:05:09"], "TIMESTAMP", "2026-03-31 14:05:09"),
    (["2026-03-31T14:05:09.000Z"], "TIMESTAMP WITH TIME ZONE", "2026-03-31T14:05:09.000Z"),
]


@pytest.mark.parametrize("values, kind, read_as", WRITTEN, ids=[w[0][0] for w in WRITTEN])
def test_a_date_written_any_way_is_drafted_and_read_as_a_date(tmp_path, values, kind, read_as):
    import source_contract as engine
    types, columns = draft(tmp_path, {"FILING_DATE": values})
    assert types["filing_date"] == kind
    contract = yaml.safe_dump({"read": {"format": "tsv", "tables": {
        "t": {"each": "record", "columns": {"filed": {"date" if "date" in columns["filing_date"] else "text": {
            **next(iter(columns["filing_date"].values())), "path": "FILING_DATE"}}}}}}})
    delivery = ("FILING_DATE\n" + values[0] + "\n").encode()
    rows = engine.Engine(contract, {}).read(delivery, {})["tables"]["t"]
    assert rows[0]["filed"] == read_as


@pytest.mark.parametrize("values", [["01-JAN-26"], ["1/2/26"], ["2026-03-31", "31/03/2026"]])
def test_a_two_digit_year_or_two_formats_stop_the_draft(tmp_path, values):
    with pytest.raises(SystemExit, match="filing_date"):
        draft(tmp_path, {"FILING_DATE": values})


@pytest.mark.parametrize("values", [["2026"], ["Q1 2026"], ["1.5", "2.25"], ["Apple"]])
def test_a_value_that_is_no_date_is_left_as_it_is(tmp_path, values):
    types, _ = draft(tmp_path, {"NAME": values})
    assert types["name"] not in ("DATE", "TIMESTAMP")


@pytest.mark.parametrize("values, kind, _", [w for w in WRITTEN if w[0][0] != "20260331"],
                         ids=[w[0][0] for w in WRITTEN if w[0][0] != "20260331"])
def test_the_profile_types_a_date_written_any_way(values, kind, _):
    duckdb = pytest.importorskip("duckdb")
    from profiling import profile

    con = duckdb.connect()
    con.execute("CREATE TABLE p (filed VARCHAR)")
    con.executemany("INSERT INTO p VALUES (?)", [[v] for v in values])
    assert profile.logical_type(profile.columns(con, "p")[0]) == kind.removesuffix(" WITH TIME ZONE")


@pytest.mark.parametrize("values, doubt", [
    (["01/02/2026", "03/04/2026"], "day or month first"),
    (["01-JAN-26"], "two digits"),
    (["2026-03-31", "31/03/2026"], "more than one format"),
    (["01/02/2026", "31/03/2026"], None),
    (["31-MAR-2026"], None),
])
def test_the_profile_asks_about_a_date_the_values_do_not_settle(values, doubt):
    duckdb = pytest.importorskip("duckdb")
    from profiling import profile, run

    con = duckdb.connect()
    con.execute("CREATE TABLE p (filed VARCHAR)")
    con.executemany("INSERT INTO p VALUES (?)", [[v] for v in values])
    part = {"part": "p", "proposed_kind": None, "parent_part": None, "record_key": {"found": True},
            "columns": profile.columns(con, "p")}
    asked = [q["question"] for q in run._questions([part])]
    assert [doubt in q for q in asked] == ([True] if doubt else [])
