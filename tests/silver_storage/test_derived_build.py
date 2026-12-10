"""A silver table built from other silver tables by the query its spec declares, run on each store silver supports:
the same declaration lands the same rows, reads its declared values and master lookups, and the `silver.derive`
worker runs it from the unit's table name. Every name and number here is invented."""

from __future__ import annotations

import copy
import json
from decimal import Decimal

import pytest
from sqlalchemy import select

from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.silver_writer import derived
from edgar_warehouse.silver_writer.database import init, register
from edgar_warehouse.silver_writer.relational import DatabaseSink
from edgar_warehouse.silver_writer.tables import data_table
from edgar_warehouse.silver_writer.writer import land
from edgar_warehouse.workers import silver_derive
from tests.integration.test_silver_land_worker_postgres import Artifacts
from tests.unit.test_silver_derived_build import PART, SPEC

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


def test_a_window_a_case_and_a_recursive_step_compile_and_run(silver):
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

    from edgar_warehouse.mastering import reads, store

    monkeypatch.setattr(store, "open_store", lambda mdm: Store())
    monkeypatch.setattr(reads, "master_ids", lambda s, code, keys: {"a": "m1", "b": "m2"})
    assert derived.masters(None, "invented.v1", {"a", "b"}, ["region"]) == {"a": {"region": None}, "b": {"region": "north"}}


def test_rows_with_no_partition_value_are_one_partition_and_land(silver):
    owner, runtime, role = silver
    loose = copy.deepcopy(PART)
    loose.update(table="loose_part", key=["line"])
    loose["columns"][0]["nullable"] = True
    copied = copy.deepcopy(SPEC)
    copied.update(table="loose_copy", key=["line"],
                  columns=[{"name": "pair_key", "type": "VARCHAR", "nullable": True},
                           {"name": "line", "type": "BIGINT", "nullable": False}])
    copied["build"] = {"reads": ["loose_part"], "partition": "pair_key", "steps": [], "select": {
        "from": {"source": "loose_part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}]}}
    register(owner, loose, runtime_role=role)
    register(owner, copied, runtime_role=role)
    land(DatabaseSink(runtime), "loose_part", [{"pair_key": "a", "line": 1, "amount": Decimal("2")},
                                               {"pair_key": None, "line": 2, "amount": Decimal("4")},
                                               {"pair_key": None, "line": 3, "amount": Decimal("6")}])
    derived.run(runtime, None, DatabaseSink(runtime), "loose_copy")
    table = data_table(copy.deepcopy(copied), runtime.dialect.name)
    with runtime.connect() as conn:
        assert conn.execute(select(table.c.line, table.c.pair_key).order_by(table.c.line)).all() == [(1, "a"), (2, None), (3, None)]
