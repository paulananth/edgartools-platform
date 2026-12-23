"""An index a silver table's spec declares, on each store silver supports: created with the table or added to one that
already holds rows, without rebuilding the table or a build that reads it. Every name and number here is invented."""

from __future__ import annotations

import copy

import pytest
from sqlalchemy import Index, func, inspect, select

from bezalel.control_contract import Blocked
from bezalel.rules import files
from bezalel.silver_writer import spec as specs
from bezalel.silver_writer.cli import spec_file
from bezalel.silver_writer.database import init, register
from bezalel.silver_writer.relational import DatabaseSink
from bezalel.silver_writer.tables import data_table
from bezalel.silver_writer.writer import land
from tests.support.silver_derived import PART, SPEC

CHANGES = files.ROOT / "silver" / "silver-pending-recalculation.yaml"
INDEXED = {**copy.deepcopy(PART), "indexes": [["line", "pair_key"]]}


@pytest.fixture
def silver(database_factory):
    with database_factory(store="silver") as (owner, runtime, role):
        init(owner, runtime_role=role)
        yield owner, runtime, role


def indexed(owner, table: str) -> list[list[str]]:
    schema = "silver" if owner.dialect.name == "postgresql" else None
    return [index["column_names"] for index in inspect(owner).get_indexes(table, schema=schema)]


def rows(runtime, spec) -> int:
    with runtime.connect() as conn:
        return conn.scalar(select(func.count()).select_from(data_table(copy.deepcopy(spec), runtime.dialect.name)))


def test_a_declared_index_is_created_once_with_its_table(silver):
    owner, _, role = silver
    for _ in range(2):
        register(owner, copy.deepcopy(INDEXED), runtime_role=role)
        assert indexed(owner, "pair_part").count(["line", "pair_key"]) == 1


def test_an_index_added_to_a_registered_table_keeps_its_rows(silver):
    owner, runtime, role = silver
    register(owner, copy.deepcopy(PART), runtime_role=role)
    land(DatabaseSink(runtime), "pair_part", [{"pair_key": "a", "line": 1, "amount": 2}])
    assert ["line", "pair_key"] not in indexed(owner, "pair_part")
    register(owner, copy.deepcopy(INDEXED), runtime_role=role)
    assert (indexed(owner, "pair_part").count(["line", "pair_key"]), rows(runtime, PART)) == (1, 1)


def test_an_index_added_to_a_built_table_rebuilds_nothing(silver):
    owner, runtime, role = silver
    changes = spec_file(CHANGES, None)
    register(owner, copy.deepcopy(changes), runtime_role=role)
    register(owner, copy.deepcopy(PART), runtime_role=role)
    land(DatabaseSink(runtime), "pair_part", [{"pair_key": "a", "line": 1, "amount": 2}])
    register(owner, copy.deepcopy(SPEC), runtime_role=role)
    with runtime.begin() as conn:
        conn.execute(data_table(copy.deepcopy(changes), runtime.dialect.name).delete())
    register(owner, {**copy.deepcopy(SPEC), "indexes": [["total"]]}, runtime_role=role)
    assert (["total"] in indexed(owner, "pair_total"), rows(runtime, changes)) == (True, 0)


def test_a_missing_index_is_created_when_the_same_spec_is_registered_again(silver):
    """A registration that stopped before its index was created is finished by running it again."""
    owner, _, role = silver
    register(owner, copy.deepcopy(INDEXED), runtime_role=role)
    table = data_table(copy.deepcopy(PART), owner.dialect.name)
    name = next(i["name"] for i in inspect(owner).get_indexes("pair_part", schema=table.schema)
                if i["column_names"] == ["line", "pair_key"])
    with owner.begin() as conn:
        Index(name, table.c.line, table.c.pair_key).drop(conn)
    register(owner, copy.deepcopy(INDEXED), runtime_role=role)
    assert indexed(owner, "pair_part").count(["line", "pair_key"]) == 1


@pytest.mark.parametrize("wrong", ["line", [[]], ["line"], [["absent"]], [["line", "line"]], [["line"], ["line"]],
                                   [["pair_key"]]], ids=["text", "empty", "not a list", "unknown column",
                                                         "column twice", "index twice", "the key already leads with it"])
def test_an_index_that_names_no_use_of_its_own_is_refused(wrong):
    with pytest.raises(Blocked, match="index"):
        specs.check({**copy.deepcopy(PART), "indexes": wrong})
