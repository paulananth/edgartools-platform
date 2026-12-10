"""A silver table built from other silver tables is declared in its spec (`build`), as data that names no database:
the spec checker refuses a build that reads anything it does not declare, the declaration compiles for every store
silver runs on, and a spec file's values are read from the rules file it names. Every name and number is invented."""

from __future__ import annotations

import copy
from datetime import date, datetime, timezone
from decimal import Decimal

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


def changed(**build) -> dict:
    spec = copy.deepcopy(SPEC)
    spec["build"].update(copy.deepcopy(build))
    return spec


def select(**query) -> dict:
    return changed(select={**copy.deepcopy(SPEC["build"]["select"]), **query})


def test_a_spec_with_a_build_is_a_spec():
    assert specs.check(copy.deepcopy(SPEC))["build"]["reads"] == ["pair_part"]


@pytest.mark.parametrize("spec, refusal", [
    (select(**{"from": {"source": "elsewhere", "as": "s"}}), "'elsewhere', which is none"),
    (changed(steps=[{"name": "summed", "query": {"from": {"source": "later", "as": "l"}, "columns": [{"x": 1}]}},
                    {"name": "later", "query": SPEC["build"]["steps"][0]["query"]}]), "'later', which is none"),
    (select(where={"exists": {"from": {"source": "nowhere", "as": "n"}, "columns": [{"x": 1}]}}), "'nowhere', which is none"),
    (select(columns=[{"pair_key": "s.pair_key"}, {"total": "x.amount"}]), "alias 'x'"),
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
    (changed(partition="Pair Key"), "partition is the lower-case name"),
    (changed(values={**SPEC["build"]["values"], "scale": {"type": "NOT A TYPE", "value": "1"}}), "No silver type"),
    (changed(values={**SPEC["build"]["values"], "scale": {"type": "DECIMAL(10,4)", "value": 1.5}}), "exact decimal"),
    (changed(values={**SPEC["build"]["values"], "kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}],
                                                          "rows": [["a", "extra"]]}}), "one cell a column"),
    (changed(values={**SPEC["build"]["values"], "kept": {"from": {"file": "kept.yaml", "at": "kept"}, "columns": []}}),
     "read from its file"),
])
def test_a_build_that_reads_beyond_its_declaration_or_its_grammar_is_refused(spec, refusal):
    with pytest.raises(Blocked, match=refusal):
        specs.check(spec)


def test_a_recursive_step_reads_itself_and_gives_the_columns_its_start_gives():
    step = {"name": "counted", "recursive": {
        "start": {"from": {"source": "summed", "as": "s"}, "columns": [{"pair_key": "s.pair_key"}, {"n": 1}]},
        "then": {"from": {"source": "counted", "as": "c"}, "where": {"lt": ["c.n", 3]},
                 "columns": [{"pair_key": "c.pair_key"}, {"n": {"add": ["c.n", 1]}}]}}}
    spec = changed(steps=[*SPEC["build"]["steps"], step])
    specs.check(spec)
    spec["build"]["steps"][1]["recursive"]["then"]["columns"] = [{"pair_key": "c.pair_key"}]
    with pytest.raises(Blocked, match="then gives the columns start gives"):
        specs.check(spec)


def test_a_lookup_takes_its_keys_from_a_table_the_build_reads():
    spec = changed(lookups={"owner": {"source_code": "invented.v1", "fields": ["region"],
                                      "keys": {"table": "elsewhere", "column": "pair_key"}}})
    with pytest.raises(Blocked, match="keys from a table the build reads"):
        specs.check(spec)


@pytest.mark.parametrize("dialect", ["postgresql", "mysql"])
def test_the_declaration_compiles_for_every_store_silver_runs_on(dialect):
    from sqlalchemy.dialects import mysql, postgresql

    built = derived.statement(copy.deepcopy(SPEC), {"pair_part": PART}, dialect)
    text = str(built.compile(dialect={"postgresql": postgresql, "mysql": mysql}[dialect].dialect()))
    assert [c.key for c in built.selected_columns] == ["pair_key", "total"]
    assert ("silver.pair_part" in text) == (dialect == "postgresql")  # MySQL's silver is its own database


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
    specs.check(spec_file(path, None))


def test_a_read_column_the_read_s_spec_does_not_hold_is_refused_when_the_build_compiles():
    spec = select(columns=[{"pair_key": "s.pair_key"}, {"total": "s.amount"}])
    del spec["build"]["values"]["scale"]  # no longer read
    spec["build"]["steps"][0]["query"]["columns"][1] = {"amount": {"sum": "p.amonut"}}
    specs.check(spec)  # a read's columns are in its own spec, which the checker does not hold
    with pytest.raises(Blocked, match="'p.amonut': p holds"):
        derived.statement(spec, {"pair_part": PART}, "postgresql")


# One minimal expression for each operation the grammar names: the checker accepts it and the compiler builds it for
# every store, so neither side can learn or forget an operation alone.
OPERATIONS = {
    **{op: {op: ["s.amount", 2]} for op in derived.ARITHMETIC},
    **{op: {"case": {"when": [[{op: ["s.amount", 2]}, 1]], "else": 0}} for op in derived.COMPARE},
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
    **{f"window {fn}": {"window": {"function": fn, "args": [] if fn in ("row_number", "rank") else ["s.amount"],
                                   "partition_by": ["s.pair_key"], "order_by": [{"desc": "s.amount"}]}}
       for fn in derived.WINDOWS},
}


@pytest.mark.parametrize("dialect", ["postgresql", "mysql"])
@pytest.mark.parametrize("name", sorted(OPERATIONS))
def test_every_operation_is_both_checked_and_compiled(name, dialect):
    from sqlalchemy.dialects import mysql, postgresql

    spec = select(columns=[{"pair_key": "s.pair_key"}, {"total": OPERATIONS[name]}])
    del spec["build"]["values"]["scale"]  # no longer read
    specs.check(spec)
    built = derived.statement(spec, {"pair_part": PART}, dialect)
    built.compile(dialect={"postgresql": postgresql, "mysql": mysql}[dialect].dialect())


@pytest.mark.parametrize("dialect", ["postgresql", "mysql"])
@pytest.mark.parametrize("aggregate", derived.AGGREGATES)
def test_every_aggregate_is_both_checked_and_compiled(aggregate, dialect):
    from sqlalchemy.dialects import mysql, postgresql

    spec = changed()
    spec["build"]["steps"][0]["query"]["columns"][1] = {"amount": {aggregate: "p.amount"}}
    specs.check(spec)
    derived.statement(spec, {"pair_part": PART}, dialect).compile(
        dialect={"postgresql": postgresql, "mysql": mysql}[dialect].dialect())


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
