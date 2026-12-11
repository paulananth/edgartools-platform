"""A silver table built from other silver tables is declared in its spec (`build`), as data that names no database:
the engine's check, given the specs of the tables the build reads, refuses a build that reads anything it does not
declare or that is not the grammar, and a spec file's values are read from the rules file it names. Every name and
number is invented."""

from __future__ import annotations

import copy
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.silver_writer import derived
from edgar_warehouse.silver_writer import spec as specs
from edgar_warehouse.silver_writer.cli import spec_file

PART = {
    "table": "pair_part",
    "grain": "one row per pair and line",
    "why": "The invented rows a derived table reads.",
    "columns": [{"name": "pair_key", "type": "VARCHAR", "nullable": False},
                {"name": "line", "type": "BIGINT", "nullable": False},
                {"name": "amount", "type": "DECIMAL(20,4)", "nullable": False}],
    "key": ["pair_key", "line"],
    "links": [],
    "holds_no_master": True,
    "time": {"as_of": None, "as_at": "loaded_at", "event_time": None},
    "partition": [],
    "load_mode": "append",
}

SPEC = {
    "table": "pair_total",
    "definition": "Each kept pair's total, scaled.",
    "grain": "one row per pair",
    "why": "An invented derived table.",
    "columns": [{"name": "pair_key", "type": "VARCHAR", "nullable": False},
                {"name": "total", "type": "DECIMAL(20,4)", "nullable": False}],
    "key": ["pair_key"],
    "links": [],
    "holds_no_master": True,
    "time": {"as_of": None, "as_at": "loaded_at", "event_time": None},
    "partition": [],
    "load_mode": "snapshot",
    "build": {
        "reads": ["pair_part"],
        "partition": "pair_key",
        "values": {
            "scale": {"type": "DECIMAL(10,4)", "value": "1.5"},
            "kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}], "rows": [["a"], ["b"]]},
        },
        "steps": [{"name": "summed", "query": {
            "from": {"source": "pair_part", "as": "p"},
            "group_by": ["p.pair_key"],
            "columns": [{"pair_key": "p.pair_key"}, {"amount": {"sum": "p.amount"}}]}}],
        "select": {
            "from": {"source": "summed", "as": "s"},
            "join": [{"source": "kept", "as": "k", "on": {"eq": ["s.pair_key", "k.pair_key"]}}],
            "columns": [{"pair_key": "s.pair_key"}, {"total": {"mul": ["s.amount", "scale"]}}]},
    },
}

ARITHMETIC = ("add", "sub", "mul", "div")
COMPARE = ("eq", "ne", "lt", "le", "gt", "ge")
AGGREGATES = ("sum", "min", "max", "count", "count_distinct")
WINDOWS = ("row_number", "rank", "lag", "lead", "sum", "min", "max", "count")

UNUSED = {**PART, "table": "unused"}
READS = {"pair_part": PART, "unused": UNUSED}


def checked(spec: dict) -> str:
    """The build checked by the engine against the specs of the tables it reads; returns the partition."""
    return derived.check(spec, READS.get)


def changed(**build) -> dict:
    spec = copy.deepcopy(SPEC)
    spec["build"].update(copy.deepcopy(build))
    return spec


def select(**query) -> dict:
    return changed(select={**copy.deepcopy(SPEC["build"]["select"]), **query})


def test_a_spec_with_a_build_is_a_spec_and_its_build_checks():
    assert specs.check(copy.deepcopy(SPEC))["build"]["reads"] == ["pair_part"]
    assert checked(copy.deepcopy(SPEC)) == "pair_key"


@pytest.mark.parametrize("spec, refusal", [
    (select(**{"from": {"source": "elsewhere", "as": "s"}}), "elsewhere\", which is none"),
    (changed(steps=[{"name": "summed", "query": {"from": {"source": "later", "as": "l"}, "columns": [{"x": 1}]}},
                    {"name": "later", "query": SPEC["build"]["steps"][0]["query"]}]), "later\", which is none"),
    (select(where={"exists": {"from": {"source": "nowhere", "as": "n"}, "columns": [{"x": 1}]}}), "nowhere\", which is none"),
    (select(columns=[{"pair_key": "s.pair_key"}, {"total": "x.amount"}]), "names alias \"x\""),
    (select(columns=[{"pair_key": "s.pair_key"}, {"total": "s.missing"}]), "s holds"),
    (select(columns=[{"pair_key": "s.pair_key"}, {"total": {"sql": "1"}}]), "no operation"),
    (select(columns=[{"pair_key": "s.pair_key"}, {"total": 1.5}]), "a column, a value, or one operation"),
    (select(columns=[{"pair_key": "s.pair_key"}]), "the table's columns are"),
    (select(columns=[{"pair_key": "s.pair_key"}, {"total": {"decimal": "NaN"}}]), "finite number"),
    (select(columns=[{"pair_key": "s.pair_key"}, {"total": {"decimal": "two"}}]), "finite number"),
    (select(join=[{"source": "kept", "as": "k", "on": {"eq": ["s.pair_key", "k.pair_key"]}, "left": "yes"}]),
     "left: true"),
    (select(columns=[{"pair_key": "s.pair_key"}, {"total": {"add_days": ["s.amount"]}}]), "add_days takes"),
    (select(columns=[{"pair_key": "s.pair_key"}, {"total": {"between": ["s.amount", 1]}}]), "between takes"),
    (changed(steps=[SPEC["build"]["steps"][0], SPEC["build"]["steps"][0]]), "once"),
    (changed(reads=["pair_part", "unused"]), "never reads"),
    (changed(reads=[]), "reads one or more"),
    (changed(partition="Pair Key"), "names its partition"),
    (changed(values={**SPEC["build"]["values"], "scale": {"type": "NOT A TYPE", "value": "1"}}), "No derived type"),
    (changed(values={**SPEC["build"]["values"], "scale": {"type": "DECIMAL(10,4)", "value": 1.5}}), "a binary float is refused"),
    (changed(values={**SPEC["build"]["values"], "kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}],
                                                          "rows": [["a", "extra"]]}}), "one cell a column"),
    (changed(values={**SPEC["build"]["values"], "kept": {"from": {"file": "kept.yaml", "at": "kept"}, "columns": []}}),
     "read from its file"),
])
def test_a_build_that_reads_beyond_its_declaration_or_its_grammar_is_refused(spec, refusal):
    with pytest.raises(Blocked, match=refusal):
        checked(spec)


def test_a_recursive_step_reads_itself_and_gives_the_columns_its_start_gives():
    step = {"name": "counted", "recursive": {
        "start": {"from": {"source": "summed", "as": "s"}, "columns": [{"pair_key": "s.pair_key"}, {"n": 1}]},
        "then": {"from": {"source": "counted", "as": "c"}, "where": {"lt": ["c.n", 3]},
                 "columns": [{"pair_key": "c.pair_key"}, {"n": {"add": ["c.n", 1]}}]}}}
    spec = changed(steps=[*SPEC["build"]["steps"], step])
    checked(spec)
    spec["build"]["steps"][1]["recursive"]["then"]["columns"] = [{"pair_key": "c.pair_key"}]
    with pytest.raises(Blocked, match="then gives the columns start gives"):
        checked(spec)


def test_a_lookup_takes_its_keys_from_a_table_the_build_reads():
    spec = changed(lookups={"owner": {"source_code": "invented.v1", "fields": ["region"],
                                      "keys": {"table": "elsewhere", "column": "pair_key"}}})
    with pytest.raises(Blocked, match="keys a table the build reads"):
        checked(spec)


def test_a_spec_file_reads_its_values_from_the_rules_file_it_names(tmp_path):
    from edgar_warehouse.rules import files

    (tmp_path / "kept.yaml").write_text("kept:\n- [a]\n- [c]\nscale: '2.5'\n")
    spec = changed(values={"scale": {"type": "DECIMAL(10,4)", "from": {"file": "kept.yaml", "at": "scale"}},
                           "kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}],
                                    "from": {"file": "kept.yaml", "at": "kept"}}})
    path = tmp_path / "silver-pair-total.yaml"
    path.write_text(files.dumps(spec))
    values = spec_file(path, None)["build"]["values"]
    assert values == {"scale": {"type": "DECIMAL(10,4)", "value": "2.5"},
                      "kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}], "rows": [["a"], ["c"]]}}
    checked(spec_file(path, None))


def test_a_list_of_plain_values_is_a_one_column_table(tmp_path):
    from edgar_warehouse.rules import files

    (tmp_path / "kept.yaml").write_text("kept: [a, c]\n")
    spec = changed(values={"kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}],
                                    "from": {"file": "kept.yaml", "at": "kept"}}})
    path = tmp_path / "silver-pair-total.yaml"
    path.write_text(files.dumps(spec))
    assert spec_file(path, None)["build"]["values"]["kept"]["rows"] == [["a"], ["c"]]
    spec["build"]["values"]["kept"]["columns"].append({"name": "other", "type": "VARCHAR"})
    path.write_text(files.dumps(spec))
    with pytest.raises(Blocked, match="Value kept: a row of kept.yaml's kept is a mapping of pair_key, other: 'a'"):
        spec_file(path, None)


def test_a_file_row_naming_a_column_the_value_does_not_declare_is_refused(tmp_path):
    from edgar_warehouse.rules import files

    # A misspelled key would reach the build as an empty value: the row names only the value's columns, any of them.
    (tmp_path / "kept.yaml").write_text("kept:\n- {pair_key: a}\n- {}\n- {pair_kye: c}\n")
    spec = changed(values={"kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}],
                                    "from": {"file": "kept.yaml", "at": "kept"}}})
    path = tmp_path / "silver-pair-total.yaml"
    path.write_text(files.dumps(spec))
    with pytest.raises(Blocked, match=r"Value kept: a row of kept.yaml's kept names only pair_key: it names pair_kye"):
        spec_file(path, None)
    (tmp_path / "kept.yaml").write_text("kept:\n- {pair_key: a}\n- {}\n")
    assert spec_file(path, None)["build"]["values"]["kept"]["rows"] == [["a"], [None]]


CODES = [  # an invented code set version, as RDM publishes it
    {"code": "n1", "label": "North one", "level": "region", "crosswalk": [["sides", "1", "N", "exact"],
                                                                         ["sides", "1", "NE", "broad"],
                                                                         ["other", "1", "Q", "exact"]],
     "properties": {"band": "high"}},
    {"code": "s1", "label": "South one", "level": "region", "crosswalk": [], "properties": {"band": "low"}},
    {"code": "x", "label": "Without a band", "level": "group", "crosswalk": []},
]


@pytest.fixture
def _code_set_spec(tmp_path, monkeypatch):
    """A spec file reading the invented code set, which the rules folder publishes."""
    from edgar_warehouse.rules import files

    monkeypatch.setattr(files, "ROOT", tmp_path / "rules")
    return lambda columns, sha=None: _code_set_spec_file(tmp_path, columns, sha)


def _code_set_spec_file(tmp_path, columns: list[dict], sha: str | None) -> Path:
    import hashlib
    import json

    from edgar_warehouse.rules import files

    published = tmp_path / "rules" / "reference" / "published" / "invented-places" / "1"
    published.mkdir(parents=True)
    data = "".join(json.dumps(code, sort_keys=True) + "\n" for code in CODES).encode()
    (published / "canonical.jsonl").write_bytes(data)
    folder = tmp_path / "sources" / "invented.source"
    folder.mkdir(parents=True)
    pin = {"code_set": "invented-places", "version": "1", "sha256": sha or hashlib.sha256(data).hexdigest()}
    spec = changed(values={**SPEC["build"]["values"], "place": {"columns": columns, "from": pin}})
    path = folder / "silver-pair-total.yaml"
    path.write_text(files.dumps(spec))
    return path


def test_a_value_reads_a_pinned_code_set_s_fields_properties_and_crosswalks(_code_set_spec):
    path = _code_set_spec([
        {"name": "code", "type": "VARCHAR"},
        {"name": "level", "type": "VARCHAR"},
        {"name": "band", "type": "VARCHAR", "field": "properties.band"},
        {"name": "side", "type": "VARCHAR", "field": "crosswalk.sides"},
        {"name": "side_match", "type": "VARCHAR", "field": "crosswalk.sides.match"}])
    place = spec_file(path, None)["build"]["values"]["place"]
    # One row for each crosswalk into the named set, a code with none once; the column's field is not the engine's.
    assert place == {"columns": [{"name": n, "type": "VARCHAR"} for n in ("code", "level", "band", "side", "side_match")],
                     "rows": [["n1", "region", "high", "N", "exact"], ["n1", "region", "high", "NE", "broad"],
                              ["s1", "region", "low", None, None], ["x", "group", None, None, None]]}


def test_a_code_set_whose_bytes_are_not_its_pin_is_refused(_code_set_spec):
    path = _code_set_spec([{"name": "code", "type": "VARCHAR"}], sha="0" * 64)
    with pytest.raises(Blocked, match="invented-places 1 differs from its pinned sha256"):
        spec_file(path, None)


@pytest.mark.parametrize("field, refusal", [
    ("lable", "no code of invented-places 1 holds lable"),
    ("properties.bnd", "no code of invented-places 1 holds properties.bnd"),
    ("crosswalk.sidez", "no code of invented-places 1 holds crosswalk.sidez"),
    ("crosswalk.sides.code", "a field is a code's own, properties.<name>, crosswalk.<set> or crosswalk.<set>.match"),
    ("crosswalk", "a field is a code's own, properties.<name>, crosswalk.<set> or crosswalk.<set>.match"),
    ("properties", "a field is a code's own, properties.<name>, crosswalk.<set> or crosswalk.<set>.match"),
])
def test_a_column_no_code_of_the_version_holds_is_refused(_code_set_spec, field, refusal):
    # A misspelled field would reach the build as an empty column.
    path = _code_set_spec([{"name": "code", "type": "VARCHAR"}, {"name": "f", "type": "VARCHAR", "field": field}])
    with pytest.raises(Blocked, match=refusal):
        spec_file(path, None)


@pytest.mark.parametrize("columns", [["code"], [{"type": "VARCHAR", "field": "code"}]])
def test_a_code_set_s_columns_are_each_named(_code_set_spec, columns):
    with pytest.raises(Blocked, match="a code set is read as a table, each column named"):
        spec_file(_code_set_spec(columns), None)


def test_a_value_reads_crosswalks_into_one_set_only(_code_set_spec):
    path = _code_set_spec([{"name": "code", "type": "VARCHAR"},
                                     {"name": "side", "type": "VARCHAR", "field": "crosswalk.sides"},
                                     {"name": "q", "type": "VARCHAR", "field": "crosswalk.other"}])
    with pytest.raises(Blocked, match="reads crosswalks into one code set"):
        spec_file(path, None)


def test_a_column_the_read_s_spec_does_not_hold_is_refused():
    spec = select(columns=[{"pair_key": "s.pair_key"}, {"total": "s.amount"}])
    del spec["build"]["values"]["scale"]  # no longer read
    spec["build"]["steps"][0]["query"]["columns"][1] = {"amount": {"sum": "p.amonut"}}
    with pytest.raises(Blocked, match="p.amonut\": p holds"):
        checked(spec)


def test_a_read_with_no_registered_spec_is_refused():
    with pytest.raises(Blocked, match="reads pair_part, which is not registered"):
        derived.check(copy.deepcopy(SPEC), lambda name: None)


@pytest.mark.parametrize("change", [
    lambda part: part.update(key=["line"]),  # a row could move between partitions without leaving one
    lambda part: part["columns"][0].update(nullable=True),  # a row with no partition is in no partition's changes
])
def test_a_read_whose_partition_is_not_a_never_empty_key_column_is_refused(change):
    part = copy.deepcopy(PART)
    change(part)
    with pytest.raises(Blocked, match="part of its key, never empty"):
        derived.check(copy.deepcopy(SPEC), lambda name: part if name == "pair_part" else None)


# One minimal expression for each operation the grammar names; the storage tests land each one's written answer.
OPERATIONS = {
    **{op: {op: ["s.amount", 2]} for op in ARITHMETIC},
    **{op: {"case": {"when": [[{op: ["s.amount", 2]}, 1]], "else": 0}} for op in COMPARE},
    "and": {"case": {"when": [[{"and": [True, {"gt": ["s.amount", 0]}]}, 1]], "else": 0}},
    "or": {"case": {"when": [[{"or": [False, {"gt": ["s.amount", 0]}]}, 1]], "else": 0}},
    "not": {"case": {"when": [[{"not": {"is_null": "s.amount"}}, 1]], "else": 0}},
    "decimal": {"decimal": "0.25"},
    "text": {"cast": [{"text": "7"}, "DECIMAL(20,4)"]},
    "abs": {"abs": "s.amount"},
    "ln": {"ln": "s.amount"},
    "exp": {"exp": "s.amount"},
    "round": {"round": ["s.amount", 2]},
    "coalesce": {"coalesce": ["s.amount", 0]},
    "exists": {"case": {"when": [[{"exists": {"from": {"source": "kept", "as": "e"},
                                             "where": {"eq": ["e.pair_key", "s.pair_key"]}, "columns": [{"x": 1}]}}, 1]],
                        "else": 0}},
    "in": {"case": {"when": [[{"in": ["s.pair_key", {"from": {"source": "kept", "as": "e"},
                                                       "columns": [{"pair_key": "e.pair_key"}]}]}, 1]], "else": 0}},
    "add_days and between": {"case": {"when": [[{"between": [
        {"add_days": [{"cast": [{"text": "2020-01-01"}, "DATE"]}, 400]},
        {"cast": [{"text": "2020-01-01"}, "DATE"]}, {"cast": [{"text": "2022-01-01"}, "DATE"]}]}, 1]], "else": 0}},
    "like": {"case": {"when": [[{"like": [{"cast": ["s.amount", "VARCHAR"]}, {"text": "6%"}]}, 1]], "else": 0}},
    "matches": {"case": {"when": [[{"matches": [{"cast": ["s.amount", "VARCHAR"]}, {"text": "6[.]0+"}]}, 1]], "else": 0}},
    "concat": {"cast": [{"concat": [{"text": "1"}, {"cast": [{"cast": ["s.amount", "BIGINT"]}, "VARCHAR"]}]}, "DECIMAL(20,4)"]},
    "days_between": {"days_between": [{"cast": [{"text": "2020-01-01"}, "DATE"]}, {"cast": [{"text": "2020-03-01"}, "DATE"]}]},
    "month": {"month": {"cast": [{"text": "2020-03-01"}, "DATE"]}},
    "year": {"year": {"cast": [{"text": "2020-03-01"}, "DATE"]}},
    **{f"window {fn}": {"window": {"function": fn, "args": [] if fn in ("row_number", "rank") else ["s.amount"],
                                   "partition_by": ["s.pair_key"], "order_by": [{"desc": "s.amount"}]}}
       for fn in WINDOWS},
}


def operation(name: str) -> dict:
    """SPEC with the table's total given by one operation over each kept pair's summed amount."""
    spec = select(columns=[{"pair_key": "s.pair_key"}, {"total": OPERATIONS[name]}])
    del spec["build"]["values"]["scale"]  # no longer read
    return spec


def aggregate(name: str) -> dict:
    """SPEC with each pair's amount summed by one aggregate."""
    spec = changed()
    spec["build"]["steps"][0]["query"]["columns"][1] = {"amount": {name: "p.amount"}}
    return spec


@pytest.mark.parametrize("name", sorted(OPERATIONS))
def test_every_operation_is_checked(name):
    assert checked(operation(name)) == "pair_key"


@pytest.mark.parametrize("name", AGGREGATES)
def test_every_aggregate_is_checked(name):
    assert checked(aggregate(name)) == "pair_key"


@pytest.mark.parametrize(("logical", "cell", "sent"), [
    ("DECIMAL(20,4)", Decimal("1E+2"), "100"),
    ("DECIMAL(20, 4)", Decimal("-0.0500"), "-0.0500"),
    ("HUGEINT", Decimal("123456789012345678901234567890"), "123456789012345678901234567890"),
    ("DATE", date(2021, 2, 4), "2021-02-04"),
    ("TIMESTAMP WITH TIME ZONE",
     datetime(2021, 2, 4, 5, 6, 7, tzinfo=timezone.utc),
     "2021-02-04T05:06:07+00:00"),
    ("BLOB", b"\x00\xff", "00ff"),
    ("DECIMAL(20,4)", None, None),
    ("DATE", None, None),
])
def test_a_cell_crosses_to_the_engine_as_exact_text(logical, cell, sent):
    assert derived._sending(logical)(cell) == sent


@pytest.mark.parametrize("logical", ["VARCHAR", "BIGINT", "BOOLEAN"])
def test_text_whole_numbers_and_truth_values_cross_as_read(logical):
    assert derived._sending(logical) is None


def test_rules_check_checks_each_build_against_the_spec_files_it_reads(tmp_path):
    from edgar_warehouse.rules import files

    folder = tmp_path / "sources" / "invented.source"  # beside the rules folder
    folder.mkdir(parents=True)
    rules = tmp_path / "rules"
    (folder / "silver-pair-part.yaml").write_text(files.dumps(PART))
    (folder / "silver-pair-total.yaml").write_text(files.dumps(SPEC))
    assert files.check_builds(None, rules) == {"silver:pair_total": "ok"}
    wrong = select(columns=[{"pair_key": "s.pair_key"}, {"total": "s.amonut"}])
    (folder / "silver-pair-total.yaml").write_text(files.dumps(wrong))
    assert "s.amonut" in files.check_builds(None, rules)["silver:pair_total"]
    assert files.check_builds(["another.source"], rules) == {}
    (folder / "silver-broken.yaml").write_text("table: [unclosed\n")
    assert files.check_builds(None, rules)["silver:silver-broken.yaml"].startswith("refused")


def _steps_of_folder(tmp_path, select_query: dict, **build) -> tuple:
    """A folder with the pair part, the pair total and a pair count that takes the total's steps."""
    from edgar_warehouse.rules import files

    folder = tmp_path / "sources" / "invented.source"
    folder.mkdir(parents=True)
    (folder / "silver-pair-part.yaml").write_text(files.dumps(PART))
    (folder / "silver-pair-total.yaml").write_text(files.dumps(SPEC))
    count = {**copy.deepcopy(SPEC), "table": "pair_count", "definition": "Each kept pair's lines.",
             "columns": [{"name": "pair_key", "type": "VARCHAR", "nullable": False},
                         {"name": "lines", "type": "BIGINT", "nullable": False}],
             "build": {"steps_of": "pair_total", "select": select_query, **build}}
    (folder / "silver-pair-count.yaml").write_text(files.dumps(count))
    return folder, tmp_path / "rules"


COUNTED = {"from": {"source": "pair_part", "as": "p"}, "group_by": ["p.pair_key"],
           "columns": [{"pair_key": "p.pair_key"}, {"lines": {"count": "*"}}]}


def test_a_build_takes_another_spec_s_steps_and_keeps_its_own_select(tmp_path):
    from edgar_warehouse.rules import files

    folder, rules = _steps_of_folder(tmp_path, COUNTED)
    taken = spec_file(folder / "silver-pair-count.yaml", None)["build"]
    total = SPEC["build"]
    assert {k: taken[k] for k in ("reads", "partition", "values", "steps")} == {
        k: total[k] for k in ("reads", "partition", "values", "steps")}
    assert taken["select"] == COUNTED and taken["steps_of"] == {"table": "pair_total", "select": total["select"]}
    assert files.check_builds(None, rules) == {"silver:pair_total": "ok", "silver:pair_count": "ok"}


@pytest.mark.parametrize("named, extra, refused", [
    ("pair_sum", {}, "no spec file beside it holds pair_sum"),
    ("pair_part", {}, "pair_part has no build"),
    ("pair_total", {"reads": ["pair_part"]}, "holds only steps_of and select"),
])
def test_a_build_that_takes_steps_it_cannot_have_is_refused(tmp_path, named, extra, refused):
    folder, _ = _steps_of_folder(tmp_path, COUNTED, **extra)
    path = folder / "silver-pair-count.yaml"
    from edgar_warehouse.rules import files

    body = files.load(path)
    body["build"]["steps_of"] = named
    path.write_text(files.dumps(body))
    with pytest.raises(Blocked, match=refused):
        spec_file(path, None)


def test_two_spec_files_naming_the_table_whose_steps_are_taken_are_refused(tmp_path):
    from edgar_warehouse.rules import files

    folder, _ = _steps_of_folder(tmp_path, COUNTED)
    (folder / "silver-pair-total-copy.yaml").write_text(files.dumps(SPEC))
    with pytest.raises(Blocked, match="2 spec files beside it hold pair_total"):
        spec_file(folder / "silver-pair-count.yaml", None)


def test_a_build_takes_the_steps_of_a_build_that_writes_its_own(tmp_path):
    from edgar_warehouse.rules import files

    folder, _ = _steps_of_folder(tmp_path, COUNTED)
    again = {**files.load(folder / "silver-pair-count.yaml"), "table": "pair_again"}
    again["build"] = {"steps_of": "pair_count", "select": COUNTED}
    (folder / "silver-pair-again.yaml").write_text(files.dumps(again))
    with pytest.raises(Blocked, match="pair_count takes its steps from another"):
        spec_file(folder / "silver-pair-again.yaml", None)


def test_specs_are_registered_after_the_tables_their_builds_read():
    table = lambda name, *reads: {"table": name, **({"build": {"reads": list(reads)}} if reads else {})}
    found = derived.build_order({"a-figure": table("figure", "fact", "split"), "b-fact": table("fact"),
                                 "c-input": table("input", "fact", "split"), "d-split": table("split", "fact"),
                                 "e-other": table("other", "elsewhere")})
    assert found == ["b-fact", "d-split", "a-figure", "c-input", "e-other"]


def test_the_change_list_is_registered_before_every_build():
    table = lambda name, *reads: {"table": name, **({"build": {"reads": list(reads)}} if reads else {})}
    found = derived.build_order({"a-figure": table("figure", "fact"), "b-fact": table("fact"),
                                 "z-changes": table("changed_partition")})
    assert found == ["z-changes", "b-fact", "a-figure"]


def test_specs_whose_builds_read_each_other_are_refused():
    table = lambda name, read: {"table": name, "build": {"reads": [read]}}
    with pytest.raises(Blocked, match="read each other"):
        derived.build_order({"a": table("first", "second"), "b": table("second", "first")})
