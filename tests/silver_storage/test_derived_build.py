"""A silver table built from other silver tables by the query its spec declares, run on each store silver supports:
the same declaration lands the same rows, reads its declared values and master lookups, and the `silver.derive`
worker runs it from the unit's table name. Every name and number here is invented."""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from bezalel.control_contract import Blocked
from bezalel.rules import files
from bezalel.silver_writer import derived
from bezalel.silver_writer.cli import spec_file
from bezalel.silver_writer.database import init, register
from bezalel.silver_writer.relational import DatabaseSink
from bezalel.silver_writer.tables import data_table
from bezalel.silver_writer.writer import land
from bezalel.workers import silver_derive
from tests.integration.test_silver_land_worker_postgres import Artifacts
from tests.support.silver_derived import OPERATIONS, PART, SPEC, aggregate, operation

ROWS = [{"pair_key": "a", "line": 1, "amount": Decimal("2")}, {"pair_key": "a", "line": 2, "amount": Decimal("4")},
        {"pair_key": "b", "line": 1, "amount": Decimal("10")}, {"pair_key": "c", "line": 1, "amount": Decimal("7")}]
LOOKUP = {"owner": {"source_code": "invented.v1", "fields": ["region"], "keys": {"table": "pair_part", "column": "pair_key"}}}


class Master:
    def dispose(self):
        pass


@pytest.fixture
def silver(database_factory):
    with database_factory(store="silver") as (owner, runtime, role):
        init(owner, runtime_role=role)
        yield owner, runtime, role


def registered(silver, spec):
    owner, runtime, role = silver
    register(owner, copy.deepcopy(PART), runtime_role=role)
    register(owner, spec, runtime_role=role)
    land(DatabaseSink(runtime), "pair_part", copy.deepcopy(ROWS))
    return runtime


def held(runtime):
    table = data_table(copy.deepcopy(SPEC), runtime.dialect.name)
    with runtime.connect() as conn:
        return dict(conn.execute(select(table.c.pair_key, table.c.total).order_by(table.c.pair_key)).all())


def test_a_declared_build_lands_the_rows_its_steps_values_and_select_give(silver):
    runtime = registered(silver, copy.deepcopy(SPEC))
    derived.run(runtime, None, DatabaseSink(runtime), "pair_total")
    assert held(runtime) == {"a": Decimal("9"), "b": Decimal("15")}  # (2 + 4) * 1.5 and 10 * 1.5; c is not kept


def test_a_changed_value_changes_the_rows(silver):
    spec = copy.deepcopy(SPEC)
    spec["build"]["values"]["scale"]["value"] = "2"
    spec["build"]["values"]["kept"]["rows"] = [["c"]]
    runtime = registered(silver, spec)
    derived.run(runtime, None, DatabaseSink(runtime), "pair_total")
    assert held(runtime) == {"c": Decimal("14")}


def test_a_window_a_case_and_a_recursive_step_land_their_rows(silver):
    spec = copy.deepcopy(SPEC)
    spec["build"]["steps"] += [
        {"name": "ranked", "query": {
            "from": {"source": "pair_part", "as": "p"},
            "columns": [{"pair_key": "p.pair_key"}, {"amount": "p.amount"}, {"n": {"window": {"function": "row_number", "partition_by": ["p.pair_key"],
                                         "order_by": [{"desc": "p.amount"}]}}}]}},
        {"name": "doubled", "recursive": {
            "start": {"from": {"source": "ranked", "as": "r"}, "where": {"eq": ["r.n", 1]},
                      "columns": [{"pair_key": "r.pair_key"}, {"amount": {"cast": ["r.amount", "DECIMAL(20,4)"]}},
                                  {"times": {"cast": [0, "BIGINT"]}}]},
            "then": {"from": {"source": "doubled", "as": "d"}, "where": {"lt": ["d.times", 2]},
                     "columns": [{"pair_key": "d.pair_key"},  # both parts give the same types: a store requires it
                                 {"amount": {"cast": [{"mul": ["d.amount", 2]}, "DECIMAL(20,4)"]}},
                                 {"times": {"cast": [{"add": ["d.times", 1]}, "BIGINT"]}}]}}}]
    spec["build"]["select"] = {
        "from": {"source": "doubled", "as": "d"},
        "join": [{"source": "kept", "as": "k", "on": {"eq": ["d.pair_key", "k.pair_key"]}}],
        "where": {"eq": ["d.times", 2]},
        "columns": [{"pair_key": "d.pair_key"}, {"total": {"case": {"when": [[{"gt": ["d.amount", 20]}, {"mul": ["d.amount", "scale"]}]],
                                       "else": "d.amount"}}}]}
    spec["build"]["steps"] = spec["build"]["steps"][1:]  # `summed` is no longer read
    runtime = registered(silver, spec)
    derived.run(runtime, None, DatabaseSink(runtime), "pair_total")
    # each pair's largest line, doubled twice: a 4 * 4 = 16 (not over 20); b 10 * 4 = 40, over 20, so times 1.5
    assert held(runtime) == {"a": Decimal("16"), "b": Decimal("60")}


def test_a_lookup_joins_each_key_to_its_master_s_fields(silver, monkeypatch):
    spec = copy.deepcopy(SPEC)
    spec["build"]["lookups"] = copy.deepcopy(LOOKUP)
    spec["build"]["select"] = {
        "from": {"source": "summed", "as": "s"},
        "join": [{"source": "owner", "as": "o", "on": {"eq": ["o.key", "s.pair_key"]}, "left": True}],
        "columns": [{"pair_key": "s.pair_key"}, {"total": {"case": {"when": [[{"eq": ["o.region", {"text": "north"}]}, {"mul": ["s.amount", "scale"]}]],
                                       "else": "s.amount"}}}]}
    del spec["build"]["values"]["kept"]
    asked = []

    def masters(mdm, source_code, keys, fields):
        asked.append((source_code, sorted(keys), fields))
        return {"a": {"region": "north"}, "b": {"region": "south"}}  # c has no master

    monkeypatch.setattr(derived, "masters", masters)
    runtime = registered(silver, spec)
    derived.run(runtime, Master(), DatabaseSink(runtime), "pair_total")
    assert asked == [("invented.v1", ["a", "b", "c"], ["region"])]
    assert held(runtime) == {"a": Decimal("9"), "b": Decimal("10"), "c": Decimal("7")}


def test_a_build_with_a_lookup_and_no_master_store_is_refused(silver):
    spec = copy.deepcopy(SPEC)
    spec["build"]["lookups"] = copy.deepcopy(LOOKUP)
    spec["build"]["select"]["join"].append(
        {"source": "owner", "as": "o", "on": {"eq": ["o.key", "s.pair_key"]}, "left": True})
    runtime = registered(silver, spec)
    with pytest.raises(Blocked, match="master"):
        derived.run(runtime, None, DatabaseSink(runtime), "pair_total")


def unit(**keys):
    return {"checks": ["silver.derived"], "output": "memory://pair_total.json",
            "keys": {"unit": "pair_total", "silver": "pair_total", "reads": "pair_part", **keys},
            "input": {"uri": "memory://in.json", "sha256": "invented"}}


def worker(silver, monkeypatch):
    runtime = registered(silver, copy.deepcopy(SPEC))
    monkeypatch.setattr(silver_derive, "engines", lambda: (runtime, None))
    monkeypatch.setattr(runtime, "dispose", lambda: None)
    return runtime


def test_the_worker_runs_a_declared_build_from_the_unit_s_table_and_the_verifier_reads_it_back(silver, monkeypatch):
    worker(silver, monkeypatch)
    store = Artifacts()
    out = silver_derive.execute(unit(), store)
    receipt = json.loads(store.written[out["uri"]])
    assert (receipt["table"], receipt["rows"]) == ("pair_total", 2)
    assert silver_derive.check({**unit(), "candidate": {"uri": out["uri"], "sha256": "x"}}, store) == (
        {"silver.derived": True}, [])


def test_the_worker_refuses_a_unit_that_reads_a_table_the_build_does_not(silver, monkeypatch):
    worker(silver, monkeypatch)
    with pytest.raises(ValueError, match="reads"):
        silver_derive.execute(unit(reads="company_fact"), Artifacts())


def test_the_worker_refuses_a_table_whose_spec_declares_no_build(silver, monkeypatch):
    worker(silver, monkeypatch)
    with pytest.raises(ValueError, match="declares no build"):
        silver_derive.execute(unit(silver="pair_part", unit="pair_part"), Artifacts())


def test_one_rebuild_builds_a_declared_table_after_the_tables_it_reads(silver):
    runtime = registered(silver, copy.deepcopy(SPEC))
    assert silver_derive.rebuild(runtime, None) == {"pair_total": 2}
    assert held(runtime) == {"a": Decimal("9"), "b": Decimal("15")}


def test_an_empty_master_field_is_no_value(monkeypatch):
    class Store:
        def master_bodies(self, entities):
            return {"m1": {"fields": {"region": {"value": ""}}}, "m2": {"fields": {"region": {"value": "north"}}}}

        def rollback(self):
            pass

        def close(self):
            pass

    from bezalel.mastering import reads, store

    monkeypatch.setattr(store, "open_store", lambda mdm: Store())
    monkeypatch.setattr(reads, "master_ids", lambda s, code, keys: {"a": "m1", "b": "m2"})
    assert derived.masters(None, "invented.v1", {"a", "b"}, ["region"]) == {"a": {"region": None}, "b": {"region": "north"}}


# Each operation's answer over the kept pairs' summed amounts (a: 2 + 4 = 6, b: 10), written by hand and landed at the
# column's four places; a truth is 1 or 0 by the case it sits in.
OPERATION_ANSWERS = {
    "add": ("8", "12"), "sub": ("4", "8"), "mul": ("12", "20"), "div": ("3", "5"),
    "eq": ("0", "0"), "ne": ("1", "1"), "lt": ("0", "0"), "le": ("0", "0"), "gt": ("1", "1"), "ge": ("1", "1"),
    "and": ("1", "1"), "or": ("1", "1"), "not": ("1", "1"), "decimal": ("0.25", "0.25"), "text": ("7", "7"),
    "abs": ("6", "10"), "round": ("6", "10"), "coalesce": ("6", "10"),
    "ln": ("1.7918", "2.3026"),  # ln 6 = 1.79176, ln 10 = 2.30259
    "exp": ("403.4288", "22026.4658"),  # e^6 = 403.42879, e^10 = 22026.46579
    "exists": ("1", "1"), "in": ("1", "1"),
    "add_days and between": ("1", "1"),  # 2020-01-01 plus 400 days is 2021-02-04, inside 2020 to 2022
    "like": ("1", "0"),  # 6.0000 begins with 6; 10.0000 does not
    "matches": ("1", "0"),  # 6.0000 is a 6, a point and zeros, the whole text; 10.0000 is not
    "concat": ("16", "110"),  # "1" joined to the whole amount
    "days_between": ("60", "60"), "month": ("3", "3"), "year": ("2020", "2020"),  # to 2020-03-01: 31 + 29 days
    # one summed row a pair: it is first, ranks first and has no row before or after it
    "window row_number": ("1", "1"), "window rank": ("1", "1"), "window lag": (None, None), "window lead": (None, None),
    "window sum": ("6", "10"), "window min": ("6", "10"), "window max": ("6", "10"), "window count": ("1", "1"),
}
# Each aggregate over a pair's lines (a: 2 and 4, b: 10), scaled by 1.5.
AGGREGATE_ANSWERS = {"sum": ("9", "15"), "min": ("3", "15"), "max": ("6", "15"), "count": ("3", "1.5"),
                     "count_distinct": ("3", "1.5")}


@pytest.fixture
def pairs(silver):
    """The store with the invented pair lines landed."""
    owner, runtime, role = silver
    register(owner, copy.deepcopy(PART), runtime_role=role)
    land(DatabaseSink(runtime), "pair_part", copy.deepcopy(ROWS))
    return silver


def built_totals(silver, spec) -> dict:
    """The totals the build lands; its total may be empty, as lag and lead give no value."""
    owner, runtime, role = silver
    spec["columns"][1]["nullable"] = True
    register(owner, spec, runtime_role=role)
    derived.run(runtime, None, DatabaseSink(runtime), "pair_total")
    return held(runtime)


def as_held(pair: tuple) -> dict:
    return {key: None if value is None else Decimal(value) for key, value in zip("ab", pair)}


@pytest.mark.parametrize("name", sorted(OPERATION_ANSWERS))
def test_every_operation_lands_its_answer(pairs, name):
    assert built_totals(pairs, operation(name)) == as_held(OPERATION_ANSWERS[name])


@pytest.mark.parametrize("name", sorted(AGGREGATE_ANSWERS))
def test_every_aggregate_lands_its_answer(pairs, name):
    assert built_totals(pairs, aggregate(name)) == as_held(AGGREGATE_ANSWERS[name])


def test_every_operation_has_an_answer():
    assert set(OPERATION_ANSWERS) == set(OPERATIONS)


CHANGES = files.ROOT / "silver" / "silver-pending-recalculation.yaml"


def changes(runtime) -> list[tuple]:
    """Each recorded change as (build, partition, read table), and how many deliveries recorded them."""
    table = data_table(spec_file(CHANGES, None), runtime.dialect.name)
    with runtime.connect() as conn:
        rows = conn.execute(select(table.c.build, table.c.partition_value, table.c.read_table, table.c.change_id)).all()
    return sorted((r.build, r.partition_value, r.read_table) for r in rows), len({r.change_id for r in rows})


def test_a_delivery_records_the_partitions_it_delivers_for_each_build_that_reads_its_table(silver):
    owner, runtime, role = silver
    register(owner, spec_file(CHANGES, None), runtime_role=role)
    runtime = registered(silver, copy.deepcopy(SPEC))  # lands pairs a, b and c
    assert changes(runtime) == ([("pair_total", key, "pair_part") for key in "abc"], 1)
    # Each delivery is a change of its own, never merged into one a build may be reading.
    land(DatabaseSink(runtime), "pair_part", copy.deepcopy(ROWS[2:3]))
    assert changes(runtime) == ([("pair_total", key, "pair_part") for key in "abbc"], 2)
    # The derived table itself is read by no build: landing it records nothing, and its build consumes what it read.
    derived.run(runtime, None, DatabaseSink(runtime), "pair_total")
    assert changes(runtime) == ([], 0)


def test_a_snapshot_records_the_partitions_it_removes(silver):
    owner, runtime, role = silver
    part = {**copy.deepcopy(PART), "load_mode": "snapshot"}
    for spec in (spec_file(CHANGES, None), part, copy.deepcopy(SPEC)):
        register(owner, spec, runtime_role=role)
    sink = DatabaseSink(runtime)
    land(sink, "pair_part", copy.deepcopy(ROWS))
    table = data_table(spec_file(CHANGES, None), runtime.dialect.name)
    with runtime.begin() as conn:
        conn.execute(table.delete())
    land(sink, "pair_part", [], within={"pair_key": ["c"]})  # c's row removed
    assert changes(runtime) == ([("pair_total", "c", "pair_part")], 1)
    land(sink, "pair_part", copy.deepcopy(ROWS[:2]))  # a delivered; b's row removed
    assert changes(runtime) == ([("pair_total", key, "pair_part") for key in "abc"], 2)



def test_a_build_rebuilds_only_the_partitions_its_change_rows_name_and_consumes_them(silver):
    owner, runtime, role = silver
    register(owner, spec_file(CHANGES, None), runtime_role=role)
    runtime = registered(silver, copy.deepcopy(SPEC))  # pairs a, b and c land, and are named for pair_total
    sink = DatabaseSink(runtime)
    first = derived.run(runtime, None, sink, "pair_total")["pair_total"]
    assert (first["inserted"], held(runtime)) == (2, {"a": Decimal("9"), "b": Decimal("15")})
    assert changes(runtime) == ([], 0)  # each change row read is removed once the rows have landed
    land(sink, "pair_part", [{"pair_key": "b", "line": 2, "amount": Decimal("2")}])
    again = derived.run(runtime, None, sink, "pair_total")["pair_total"]
    # Only b is rebuilt: (10 + 2) * 1.5; a's row is neither read nor written.
    assert (again["rows"], again["inserted"], again["changed"], again["deleted"]) == (1, 0, 1, 0)
    assert held(runtime) == {"a": Decimal("9"), "b": Decimal("18")}
    assert changes(runtime) == ([], 0)
    assert derived.run(runtime, None, sink, "pair_total")["pair_total"]["partitions"] == 0  # nothing changed


def test_a_new_or_changed_build_names_every_partition_it_reads(silver):
    owner, runtime, role = silver
    register(owner, spec_file(CHANGES, None), runtime_role=role)
    runtime = registered(silver, copy.deepcopy(SPEC))
    table = data_table(spec_file(CHANGES, None), runtime.dialect.name)
    with runtime.begin() as conn:
        conn.execute(table.delete())
    register(owner, copy.deepcopy(SPEC), runtime_role=role)  # the same spec: nothing to rebuild
    assert changes(runtime) == ([], 0)
    register(owner, {**copy.deepcopy(SPEC), "why": "An invented derived table, reworded."}, runtime_role=role)
    assert changes(runtime) == ([("pair_total", key, "pair_total") for key in "abc"], 1)


LINES = {**copy.deepcopy(SPEC), "table": "line_total", "definition": "Each line's summed amount.",
         "grain": "one row per line", "key": ["line"],
         "columns": [{"name": "line", "type": "BIGINT", "nullable": False},
                     {"name": "total", "type": "DECIMAL(20,4)", "nullable": False}],
         "build": {"reads": ["pair_part"], "partition": "line", "steps": [], "select": {
             "from": {"source": "pair_part", "as": "p"}, "group_by": ["p.line"],
             "columns": [{"line": "p.line"}, {"total": {"sum": "p.amount"}}]}}}


def lines(runtime) -> dict:
    table = data_table(copy.deepcopy(LINES), runtime.dialect.name)
    with runtime.connect() as conn:
        return dict(conn.execute(select(table.c.line, table.c.total).order_by(table.c.line)).all())


def test_a_whole_number_partition_is_rebuilt_alone(silver):
    owner, runtime, role = silver
    register(owner, spec_file(CHANGES, None), runtime_role=role)
    runtime = registered(silver, copy.deepcopy(LINES))
    sink = DatabaseSink(runtime)
    derived.run(runtime, None, sink, "line_total")
    assert lines(runtime) == {1: Decimal("19"), 2: Decimal("4")}  # 2 + 10 + 7, and 4
    land(sink, "pair_part", [{"pair_key": "d", "line": 2, "amount": Decimal("1")}])
    again = derived.run(runtime, None, sink, "line_total")["line_total"]
    assert (again["rows"], again["changed"], lines(runtime)) == (1, 1, {1: Decimal("19"), 2: Decimal("5")})


def test_a_change_recorded_while_a_build_runs_is_kept_for_the_next(silver, monkeypatch):
    owner, runtime, role = silver
    register(owner, spec_file(CHANGES, None), runtime_role=role)
    runtime = registered(silver, copy.deepcopy(SPEC))
    sink, read = DatabaseSink(runtime), derived._read

    def meanwhile(*args, **kwargs):
        land(sink, "pair_part", [{"pair_key": "a", "line": 3, "amount": Decimal("1")}])  # read after the change rows
        return read(*args, **kwargs)

    monkeypatch.setattr(derived, "_read", meanwhile)
    derived.run(runtime, None, sink, "pair_total")
    assert changes(runtime) == ([("pair_total", "a", "pair_part")], 1)
    monkeypatch.setattr(derived, "_read", read)
    derived.run(runtime, None, sink, "pair_total")
    assert (held(runtime), changes(runtime)) == ({"a": Decimal("10.5"), "b": Decimal("15")}, ([], 0))  # (2+4+1)*1.5


def test_a_change_list_registered_after_its_builds_names_their_partitions_and_all_rebuilds_them(silver):
    owner, runtime, role = silver
    runtime = registered(silver, copy.deepcopy(SPEC))
    register(owner, spec_file(CHANGES, None), runtime_role=role)
    assert changes(runtime) == ([("pair_total", key, "pair_total") for key in "abc"], 1)
    derived.run(runtime, None, DatabaseSink(runtime), "pair_total")
    assert held(runtime) == {"a": Decimal("9"), "b": Decimal("15")}
    table = data_table(copy.deepcopy(SPEC), runtime.dialect.name)
    with runtime.begin() as conn:  # a damaged table: a row lost
        conn.execute(table.delete().where(table.c.pair_key == "a"))
    assert derived.run(runtime, None, DatabaseSink(runtime), "pair_total")["pair_total"]["partitions"] == 0
    derived.run(runtime, None, DatabaseSink(runtime), "pair_total", every=True)
    assert held(runtime) == {"a": Decimal("9"), "b": Decimal("15")}


def test_a_build_reads_at_most_fifty_partitions_at_once(silver):
    """A partition's rows are held in memory while it is built: a company's facts weigh about 13 MB, so fifty hold the
    worker under 1 GB and five hundred overran the loader container's 6 GB."""
    from sqlalchemy import event

    runtime = registered(silver, copy.deepcopy(SPEC))
    sink = DatabaseSink(runtime)
    land(sink, "pair_part", [{"pair_key": f"k{n:03d}", "line": line, "amount": Decimal("1")} for n in range(120) for line in (1, 2)])
    asked = []
    event.listen(runtime, "before_cursor_execute",
                 lambda conn, cursor, statement, parameters, context, many: asked.append(
                     len(parameters) if "pair_part" in statement and " IN " in statement.upper() else 0))
    derived.run(runtime, None, sink, "pair_total", every=True)
    assert held(runtime) == {"a": Decimal("9"), "b": Decimal("15")}  # the build is whole
    assert 1 < max(asked) <= 50, f"one read held {max(asked)} partitions' rows"


def test_a_build_that_stops_keeps_the_partitions_it_landed_and_the_next_build_does_the_rest(silver, monkeypatch):
    """Each batch of partitions lands in its own transaction, so a stopped build loses only the batch it was in, and no
    transaction waits for the rest of the build (the store ends a session idle in a transaction)."""
    owner, runtime, role = silver
    register(owner, spec_file(CHANGES, None), runtime_role=role)
    runtime = registered(silver, copy.deepcopy(SPEC))
    sink = DatabaseSink(runtime)
    monkeypatch.setattr(derived, "PARTITIONS", 1)
    read = derived._read

    def stops_at_b(*args, **kwargs):  # the batch's partitions are the read's last argument
        if "b" in args[-1]:
            raise RuntimeError("the build stopped")
        return read(*args, **kwargs)

    monkeypatch.setattr(derived, "_read", stops_at_b)
    with pytest.raises(RuntimeError):
        derived.run(runtime, None, sink, "pair_total")
    assert held(runtime) == {"a": Decimal("9")}  # a landed before b stopped the build
    assert [partition for _, partition, _ in changes(runtime)[0]] == ["b", "c"]  # a's change row was consumed with it
    monkeypatch.setattr(derived, "_read", read)
    derived.run(runtime, None, sink, "pair_total")
    assert held(runtime) == {"a": Decimal("9"), "b": Decimal("15")}
    assert changes(runtime) == ([], 0)


def test_a_full_rebuild_removes_a_partition_the_reads_no_longer_hold(silver):
    owner, runtime, role = silver
    for spec in ({**copy.deepcopy(PART), "load_mode": "snapshot"}, copy.deepcopy(SPEC)):
        register(owner, spec, runtime_role=role)
    sink = DatabaseSink(runtime)
    land(sink, "pair_part", copy.deepcopy(ROWS))
    derived.run(runtime, None, sink, "pair_total")
    assert held(runtime) == {"a": Decimal("9"), "b": Decimal("15")}
    land(sink, "pair_part", [row for row in ROWS if row["pair_key"] != "b"])  # b is gone from the source
    derived.run(runtime, None, sink, "pair_total", every=True)
    assert held(runtime) == {"a": Decimal("9")}


DOUBLE = {**copy.deepcopy(SPEC), "table": "pair_double", "definition": "Each pair's total, as pair_total holds it.",
          "why": "An invented derived table that reads only a derived table.",
          "build": {"reads": ["pair_total"], "partition": "pair_key", "steps": [], "select": {
              "from": {"source": "pair_total", "as": "t"}, "group_by": ["t.pair_key"],
              "columns": [{"pair_key": "t.pair_key"}, {"total": {"sum": "t.total"}}]}}}


def doubles(runtime) -> dict:
    table = data_table(copy.deepcopy(DOUBLE), runtime.dialect.name)
    with runtime.connect() as conn:
        return dict(conn.execute(select(table.c.pair_key, table.c.total).order_by(table.c.pair_key)).all())


def test_a_table_read_only_from_a_table_built_in_the_same_rebuild_is_built(silver):
    owner, runtime, role = silver
    runtime = registered(silver, copy.deepcopy(SPEC))  # pair_part holds rows; pair_total is empty until it is built
    register(owner, copy.deepcopy(DOUBLE), runtime_role=role)
    assert silver_derive.rebuild(runtime, None) == {"pair_total": 2, "pair_double": 2}
    assert doubles(runtime) == {"a": Decimal("9"), "b": Decimal("15")}


def test_a_change_another_delivery_records_for_a_table_the_build_lands_is_kept(silver):
    owner, runtime, role = silver
    register(owner, spec_file(CHANGES, None), runtime_role=role)
    runtime = registered(silver, copy.deepcopy(SPEC))
    register(owner, copy.deepcopy(DOUBLE), runtime_role=role)
    sink = DatabaseSink(runtime)
    steps = derived.chain(sink, ["pair_total", "pair_double"])
    keys, pending, _ = derived.todo(runtime, sink, steps)
    table = data_table(spec_file(CHANGES, None), runtime.dialect.name)
    with runtime.begin() as conn:  # another writer's delivery to pair_total, after the build read its change rows
        conn.execute(table.insert().values(build="pair_double", partition_value="a", change_id="another-delivery",
                                           read_table="pair_total", recorded_at=datetime.now(UTC)))
    derived.build(runtime, None, sink, steps, keys, pending)
    assert changes(runtime) == ([("pair_double", "a", "pair_total")], 1)


def test_workers_build_on_the_stores_they_are_given_not_the_configured_ones(silver, monkeypatch):
    for variable in ("DATA_URL", "CONTROL_URL", "CONFIG_URL"):
        monkeypatch.delenv(variable, raising=False)  # a spawned worker sees no configured store
    runtime = registered(silver, copy.deepcopy(SPEC))  # pairs a, b and c: two workers take them
    assert silver_derive.rebuild(runtime, None, workers=2) == {"pair_total": 2}
    assert held(runtime) == {"a": Decimal("9"), "b": Decimal("15")}



@pytest.mark.parametrize("workers", [1, 2])
def test_a_table_built_in_batches_reports_its_checks_once_for_all_its_rows(silver, monkeypatch, tmp_path, workers):
    monkeypatch.setattr(derived, "PARTITIONS", 1)  # each pair is a batch; a spawned worker builds its share in one
    monkeypatch.setenv("QUALITY_RESULTS_FILE", str(tmp_path / "results.json"))
    low = {"id": "total_under_12", "check": "at_most", "column": "total", "maximum": 12, "on_fail": "flag", "why": "An invented limit."}
    runtime = registered(silver, {**copy.deepcopy(SPEC), "dq_checks": [low, {**low, "id": "total_under_5", "maximum": 5}]})
    said = []
    silver_derive.rebuild(runtime, None, workers=workers, progress=said.append if workers == 1 else silver_derive.say)
    found = json.loads((tmp_path / "results.json").read_text())["results"]
    # a is 9 and b is 15; c gives no row, and is the last batch
    assert {name: (one["rows_checked"], one["rows_failed"]) for name, one in found.items()} == {
        "pair_total.total_under_12": (2, 1), "pair_total.total_under_5": (2, 2)}
    if workers == 1:
        assert said[-1] == "checks: pair_total: 2 of 2 rows flagged, 0 refused (total_under_12 1, total_under_5 2)"


def test_an_append_table_built_by_partition_is_landed_whole(silver):
    runtime = registered(silver, {**copy.deepcopy(SPEC), "load_mode": "append"})
    derived.run(runtime, None, DatabaseSink(runtime), "pair_total")
    assert held(runtime) == {"a": Decimal("9"), "b": Decimal("15")}
