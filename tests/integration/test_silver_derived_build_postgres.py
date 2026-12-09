"""A silver table built from other silver tables by the SQL its spec declares: the build reads only its declared tables,
values and master lookups, and the `silver.derive` worker runs it from the unit's table name. Every name and number here
is invented."""

from __future__ import annotations

import copy
import json
from decimal import Decimal

import pytest
from sqlalchemy import text

from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.silver_writer import database as silver
from edgar_warehouse.silver_writer import derived
from edgar_warehouse.silver_writer.relational import DatabaseSink
from edgar_warehouse.silver_writer.sink import PostgresSink
from edgar_warehouse.silver_writer.writer import land
from edgar_warehouse.workers import silver_derive
from tests.integration.test_silver_land_worker_postgres import Artifacts
from tests.integration.test_silver_writer_postgres import RUNTIME, silver_database
from tests.unit.test_silver_derived_build import SPEC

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
ROWS = [{"pair_key": "a", "line": 1, "amount": Decimal("2")}, {"pair_key": "a", "line": 2, "amount": Decimal("4")},
        {"pair_key": "b", "line": 1, "amount": Decimal("10")}, {"pair_key": "c", "line": 1, "amount": Decimal("7")}]


class Master:
    def dispose(self):
        pass


@pytest.fixture
def stores(postgres):
    admin, _ = postgres
    with silver_database(admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        yield owner, runtime


def registered(stores, spec):
    owner, runtime = stores
    silver.register(owner, PART, runtime_role=RUNTIME)
    silver.register(owner, spec, runtime_role=RUNTIME)
    land(PostgresSink(runtime), "pair_part", copy.deepcopy(ROWS))
    return runtime


def held(runtime, table="pair_total"):
    with runtime.connect() as conn:
        return {r[0]: r[1] for r in conn.execute(text(f'SELECT * FROM silver."{table}" ORDER BY 1')).all()}


def test_a_declared_build_lands_the_rows_its_steps_values_and_select_give(stores):
    runtime = registered(stores, copy.deepcopy(SPEC))
    derived.run(runtime, None, DatabaseSink(runtime), "pair_total")
    # a: (2 + 4) * 1.5 and b: 10 * 1.5; c is not among the kept pairs
    assert held(runtime) == {"a": Decimal("9.0000"), "b": Decimal("15.0000")}


def test_a_changed_value_changes_the_rows(stores):
    spec = copy.deepcopy(SPEC)
    spec["build"]["values"]["scale"]["value"] = "2"
    spec["build"]["values"]["kept"]["rows"] = [["c"]]
    runtime = registered(stores, spec)
    derived.run(runtime, None, DatabaseSink(runtime), "pair_total")
    assert held(runtime) == {"c": Decimal("14.0000")}


def test_a_step_reads_no_table_but_its_declared_ones(stores):
    spec = copy.deepcopy(SPEC)
    spec["build"]["steps"][0]["sql"] = ("SELECT pair_key, sum(amount) AS amount FROM {pair_part} "
                                        "WHERE pair_key IN (SELECT pair_key FROM pair_part) GROUP BY pair_key")
    runtime = registered(stores, spec)
    with pytest.raises(Exception, match="pair_part"):  # unqualified, it is found nowhere: the build sees no schema
        derived.run(runtime, None, DatabaseSink(runtime), "pair_total")


@pytest.mark.parametrize("outside", [
    "SELECT 1 FROM public.elsewhere",  # another schema, named
    "SELECT 1 FROM pg_catalog.pg_roles",  # a catalog table, named
    "SELECT 1 FROM pg_roles",  # a catalog table, bare: pg_catalog is on the path
    'SELECT 1 FROM U&"\\0070ublic".elsewhere',  # a schema spelled so no text check finds it
])
def test_a_build_that_reads_a_table_it_does_not_declare_is_refused_whatever_its_name(stores, outside):
    owner, _ = stores
    with owner.begin() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS public.elsewhere (pair_key text)"))
        conn.execute(text(f"GRANT SELECT ON public.elsewhere TO {RUNTIME}"))
    spec = copy.deepcopy(SPEC)
    spec["build"]["select"] = (f"SELECT s.pair_key, s.amount * {{scale}} AS total FROM summed s JOIN {{kept}} k "
                               f"USING (pair_key) WHERE EXISTS ({outside})")
    runtime = registered(stores, spec)
    with pytest.raises(Blocked, match="which its build does not declare"):
        derived.run(runtime, None, DatabaseSink(runtime), "pair_total")
    assert held(runtime) == {}  # nothing landed


def test_a_lookup_joins_each_key_to_its_master_s_fields(stores, monkeypatch):
    spec = copy.deepcopy(SPEC)
    spec["build"]["lookups"] = {"owner": {"source_code": "invented.v1", "fields": ["region"],
                                          "keys": {"table": "pair_part", "column": "pair_key"}}}
    spec["build"]["select"] = ("SELECT s.pair_key, s.amount * CASE o.region WHEN 'north' THEN 2 ELSE 1 END AS total "
                               "FROM summed s LEFT JOIN {owner} o ON o.key = s.pair_key")
    asked = []

    def masters(mdm, source_code, keys, fields):
        asked.append((source_code, sorted(keys), fields))
        return {"a": {"region": "north"}, "b": {"region": "south"}}  # c has no master

    monkeypatch.setattr(derived, "masters", masters)
    runtime = registered(stores, spec)
    derived.run(runtime, Master(), DatabaseSink(runtime), "pair_total")
    assert asked == [("invented.v1", ["a", "b", "c"], ["region"])]
    assert held(runtime) == {"a": Decimal("12.0000"), "b": Decimal("10.0000"), "c": Decimal("7.0000")}


def test_a_build_with_a_lookup_and_no_master_store_is_refused(stores):
    spec = copy.deepcopy(SPEC)
    spec["build"]["lookups"] = {"owner": {"source_code": "invented.v1", "fields": ["region"],
                                          "keys": {"table": "pair_part", "column": "pair_key"}}}
    runtime = registered(stores, spec)
    with pytest.raises(Blocked, match="master"):
        derived.run(runtime, None, DatabaseSink(runtime), "pair_total")


def unit(**keys):
    return {"checks": ["silver.derived"], "output": "memory://pair_total.json",
            "keys": {"unit": "pair_total", "silver": "pair_total", "reads": "pair_part", **keys},
            "input": {"uri": "memory://in.json", "sha256": "invented"}}


def test_the_worker_runs_a_declared_build_from_the_unit_s_table_and_the_verifier_reads_it_back(stores, monkeypatch):
    runtime = registered(stores, copy.deepcopy(SPEC))
    monkeypatch.setattr(silver_derive, "engines", lambda: (runtime, None))
    monkeypatch.setattr(runtime, "dispose", lambda: None)
    store = Artifacts()
    out = silver_derive.execute(unit(), store)
    receipt = json.loads(store.written[out["uri"]])
    assert (receipt["table"], receipt["rows"]) == ("pair_total", 2)
    assert silver_derive.check({**unit(), "candidate": {"uri": out["uri"], "sha256": "x"}}, store) == (
        {"silver.derived": True}, [])


def test_the_worker_refuses_a_unit_that_reads_a_table_the_build_does_not(stores, monkeypatch):
    runtime = registered(stores, copy.deepcopy(SPEC))
    monkeypatch.setattr(silver_derive, "engines", lambda: (runtime, None))
    monkeypatch.setattr(runtime, "dispose", lambda: None)
    with pytest.raises(ValueError, match="reads"):
        silver_derive.execute(unit(reads="company_fact"), Artifacts())


def test_the_worker_refuses_a_table_whose_spec_declares_no_build(stores, monkeypatch):
    runtime = registered(stores, copy.deepcopy(SPEC))
    monkeypatch.setattr(silver_derive, "engines", lambda: (runtime, None))
    monkeypatch.setattr(runtime, "dispose", lambda: None)
    with pytest.raises(ValueError, match="declares no build"):
        silver_derive.execute(unit(silver="pair_part", unit="pair_part"), Artifacts())


def test_one_rebuild_builds_a_declared_table_after_the_tables_it_reads(stores):
    runtime = registered(stores, copy.deepcopy(SPEC))
    assert silver_derive.rebuild(runtime, None) == {"pair_total": 2}
    assert held(runtime) == {"a": Decimal("9.0000"), "b": Decimal("15.0000")}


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
