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


def read_back(columns, name, value):
    import source_contract as engine
    (kind, args), = columns[name].items()
    contract = yaml.safe_dump({"read": {"format": "tsv", "tables": {
        "t": {"each": "record", "columns": {"read": {kind: {**args, "path": "V"}}}}}}})
    return engine.Engine(contract, {}).read(f"V\n{value}\n".encode(), {})["tables"]["t"][0]["read"]


@pytest.mark.parametrize("values, other, expected", [
    (["01/02/2026"], ["12/31/2025"], "2026-01-02"),          # another date is month first
    (["01/02/2026"], ["31/12/2025"], "2026-02-01"),          # another date is day first
    (["01/02/26"], ["12/31/2025"], "2026-01-02"),            # and the century
    (["01-JAN-26"], ["2026-03-31"], "2026-01-01"),
    (["2026-01-02", "31/03/2026"], ["12/31/2025"], "2026-01-02"),  # two spellings in one column
])
def test_a_doubt_is_settled_by_the_other_dates(tmp_path, values, other, expected):
    other = other * len(values)
    types, columns = draft(tmp_path, {"FILING_DATE": values, "PERIOD_END_DATE": other})
    assert types["filing_date"] == "DATE"
    assert read_back(columns, "filing_date", values[0]) == expected


@pytest.mark.parametrize("values, other", [
    (["01/02/2026"], ["12/31/2025", "31/12/2025"]),  # the other dates disagree with themselves
    (["01-JAN-26"], ["apple", "pear"]),              # no other date
    (["31/03/2026", "03/31/2026"], ["12/31/2025"]),  # one column, both orders
])
def test_a_doubt_no_other_date_settles_stops_the_draft(tmp_path, values, other):
    width = max(len(values), len(other))
    with pytest.raises(SystemExit, match="filing_date"):
        draft(tmp_path, {"FILING_DATE": (values * width)[:width],
                         "OTHER_DATE" if other[0][0].isdigit() else "NAME": (other * width)[:width]})


@pytest.mark.parametrize("name, values", [
    ("NAME", ["2026"]), ("NAME", ["Q1 2026"]), ("NAME", ["1.5", "2.25"]), ("NAME", ["Apple"]),
    ("CODE", ["10-12-20"]), ("VERSION", ["1.2.10"]), ("RANGE_ID", ["20260331"]),
])
def test_a_value_that_is_no_date_is_left_as_it_is(tmp_path, name, values):
    types, _ = draft(tmp_path, {name: values})
    assert types[name.lower()] not in ("DATE", "TIMESTAMP")


def test_the_plan_says_a_column_named_a_date_holds_none(tmp_path):
    types, _ = draft(tmp_path, {"DATE_TYPE": ["A"]}, not_dates=["date_type"])
    assert types["date_type"] == "VARCHAR"


def test_a_filers_word_for_no_date_and_padding_are_read_as_no_date_and_a_date(tmp_path):
    types, columns = draft(tmp_path, {"FILING_DATE": ["31-MAR-2026", "N/A"]})
    assert types["filing_date"] == "DATE"
    assert read_back(columns, "filing_date", "N/A") is None
    assert read_back(columns, "filing_date", "  31-MAR-2026 ") == "2026-03-31"


def test_a_date_in_a_second_member_types_the_column(tmp_path):
    delivery = tmp_path / "delivery.zip"
    with zipfile.ZipFile(delivery, "w") as archive:
        archive.writestr("A.csv", "ID,FILED_ON\n1,\n")
        archive.writestr("B.csv", "ID,FILED_ON\n2,31-MAR-2026\n")
    draft_csv_tables.draft({
        "source": "invented", "zip": str(delivery),
        "parent": {"name": "id", "header": "ID", "definition": "The record."},
        "tables": [{"name": "t", "definition": "d", "grain": "g", "why": "w", "members": {"a": "A.csv", "b": "B.csv"},
                    "parent_kinds": [], "parent_source_code": "invented.v1", "parent_part": "p"}]}, tmp_path / "out")
    spec = yaml.safe_load((tmp_path / "out" / "silver-t.yaml").read_text())
    assert {c["name"]: c["type"] for c in spec["columns"]}["filed_on"] == "DATE"


@pytest.mark.parametrize("values, kind, _", [w for w in WRITTEN if w[0][0] != "20260331"],
                         ids=[w[0][0] for w in WRITTEN if w[0][0] != "20260331"])
def test_the_profile_types_a_date_written_any_way(values, kind, _):
    duckdb = pytest.importorskip("duckdb")
    from profiling import profile

    con = duckdb.connect()
    con.execute("CREATE TABLE p (filed VARCHAR)")
    con.executemany("INSERT INTO p VALUES (?)", [[v] for v in values])
    assert profile.logical_type(profile.columns(con, "p")[0]) == kind


@pytest.mark.parametrize("values, other, doubt", [
    (["01/02/2026", "03/04/2026"], None, "day first and month first"),
    (["01-JAN-26"], None, "two digits"),
    (["31/03/2026", "03/31/2026"], None, "others month first"),
    (["01/02/2026"], "12/31/2025", None),
    (["01-JAN-26"], "2026-03-31", None),
    (["01/02/2026", "31/03/2026"], None, None),
    (["2026-03-31", "31/03/2026"], None, None),
    (["15-May-2026"], None, None),
])
def test_the_profile_asks_only_what_no_other_date_settles(values, other, doubt):
    duckdb = pytest.importorskip("duckdb")
    from profiling import profile, run

    con = duckdb.connect()
    con.execute("CREATE TABLE p (filed VARCHAR, other VARCHAR)")
    con.executemany("INSERT INTO p VALUES (?, ?)", [[v, other] for v in values])
    columns = profile.columns(con, "p")
    profile.settle_dates([columns])
    part = {"part": "p", "proposed_kind": None, "parent_part": None, "record_key": {"found": True}, "columns": columns}
    asked = [q["question"] for q in run._questions([part])]
    assert [doubt in q for q in asked] == ([True] if doubt else [])


def profiled(tmp_path, name, text):
    """The columns of a delivered file, read as the profiler reads it."""
    duckdb = pytest.importorskip("duckdb")
    from profiling import inputs, profile

    file = tmp_path / name
    file.write_text(text)
    con = duckdb.connect()
    (part,) = inputs.register(con, "d", str(file), tmp_path)
    columns = profile.columns(con, part.name)
    profile.settle_dates([columns])
    return {c["name"]: c for c in columns}


@pytest.mark.parametrize("written", ["01/02/2026", "01/02/26", "01-02-2026"])
def test_a_delivered_file_never_has_its_day_and_month_guessed(tmp_path, written):
    import json

    for name, text in [("a.csv", f"filed_date\n{written}\n"), ("a.json", json.dumps({"filed_date": written}) + "\n")]:
        column = profiled(tmp_path, name, text)["filed_date"]
        assert "date_question" in column, (name, column)


def test_a_date_the_file_reader_typed_settles_another(tmp_path):
    column = profiled(tmp_path, "a.csv", "period_date,filed_date\n2025-12-31,25-Mar-25\n")["filed_date"]
    assert "date_question" not in column


def test_a_time_zone_in_a_delivered_file_is_kept(tmp_path):
    from profiling import profile

    column = profiled(tmp_path, "a.json", '{"filed_date": "2026-03-31T14:05:09-04:00"}\n')["filed_date"]
    assert profile.logical_type(column) == "TIMESTAMP WITH TIME ZONE"
    assert column["top"][0]["value"] == "2026-03-31T14:05:09-04:00"


def test_eight_digits_in_a_column_named_a_date_profile_as_a_date(tmp_path):
    from profiling import profile

    assert profile.logical_type(profiled(tmp_path, "a.csv", "filing_date\n20260331\n")["filing_date"]) == "DATE"


@pytest.mark.parametrize("values, others", [
    (["25-Mar-25"], {"END_DATE": ["31-DEC-9999"], "START_DATE": ["01-JAN-1900"]}),  # words for no date
    (["01/02/2026"], {"EU_DATE": ["31.12.2025"]}),                                  # another style
])
def test_weak_evidence_settles_nothing(tmp_path, values, others):
    with pytest.raises(SystemExit, match="filing_date"):
        draft(tmp_path, {"FILING_DATE": values, **others})


@pytest.mark.parametrize("value", ["03/31/2026 14:05:09Z", " N/A "])
def test_what_drafts_also_reads(tmp_path, value):
    _, columns = draft(tmp_path, {"FILING_DATE": [value, "03/31/2026 14:05:09Z"]})
    assert read_back(columns, "filing_date", value) in (None, "2026-03-31T14:05:09+00:00")


def test_a_format_the_reader_refuses_stops_the_draft(tmp_path):
    with pytest.raises(SystemExit, match="does not take"):
        draft(tmp_path, {"FILING_DATE": ["31/03/2026 EST"]}, dates={"filing_date": "%d/%m/%Y %Z"})
