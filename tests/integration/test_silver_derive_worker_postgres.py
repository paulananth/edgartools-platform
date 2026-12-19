"""ticket 169: the `silver.derive` worker rebuilds a derived silver table, leaves a
receipt of its keys, and its verifier reads the table back. Every name and number
here is invented."""

from __future__ import annotations

import contextlib
import copy
import json

import pytest
from sqlalchemy import create_engine, event, text

from bezalel.control_contract import Blocked
from bezalel.rules import files
from bezalel.silver_writer import database as silver
from bezalel.silver_writer import derived
from bezalel.silver_writer.cli import spec_file
from bezalel.silver_writer.sink import PostgresSink
from bezalel.silver_writer.writer import land
from bezalel.workers import silver_derive
from tests.integration import test_company_line_item_silver as line_tests
from tests.integration import test_company_measure_silver as measure_tests
from tests.integration.test_silver_land_worker_postgres import Artifacts
from tests.integration.test_silver_writer_postgres import RUNTIME, silver_database
from tests.support.patching import checked

FOLDER = files.sources_root() / "sec.company-facts"
TABLES = ("silver-company-fact.yaml", "silver-company-split.yaml", "silver-company-line-item.yaml", "silver-company-line-item-input.yaml",
          "silver-company-measure.yaml", "silver-company-measure-input.yaml")


# A table whose spec declares its build: the unit names the table and the table it reads, and no build.
DECLARED = {"company_line_item": "company_fact", "company_line_item_input": "company_fact",
            "company_measure": "company_line_item", "company_measure_input": "company_line_item"}


def envelope(unit, checks=("silver.derived",)):
    keys = {"unit": unit, "silver": unit, "reads": DECLARED[unit]}
    return {"checks": list(checks), "output": f"memory://{unit}.json", "keys": keys,
            "input": {"uri": "memory://in.json", "sha256": "invented"}}


class Master:
    """The MDM engine the worker opens; it only has to be disposed."""

    def dispose(self):
        pass


CHANGES = files.ROOT / "silver" / "silver-changed-partition.yaml"


@pytest.fixture
def silver_store(postgres, monkeypatch):
    with _store(postgres, monkeypatch, change_list=False) as runtime:
        yield runtime


@pytest.fixture
def listed_store(postgres, monkeypatch):
    """A store that keeps the change list: a build rebuilds only the companies a delivery changed."""
    with _store(postgres, monkeypatch, change_list=True) as runtime:
        yield runtime


@contextlib.contextmanager
def _store(postgres, monkeypatch, *, change_list: bool):
    admin, _ = postgres
    with silver_database(admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        if change_list:
            silver.register(owner, spec_file(CHANGES, None), runtime_role=RUNTIME)
        for name in TABLES:
            silver.register(owner, spec_file(FOLDER / name, None), runtime_role=RUNTIME)
        monkeypatch.setattr(silver_derive, "engines", lambda: (runtime, Master()))
        monkeypatch.setattr(runtime, "dispose", lambda: None)
        monkeypatch.setattr(derived, "masters", lambda mdm, source, keys, fields: {
            k: dict(zip(fields, measure_tests.COMPANIES[k])) for k in keys if k in measure_tests.COMPANIES})
        yield runtime


def test_line_items_are_rebuilt_from_the_facts_and_the_verifier_reads_them_back(silver_store):
    land(PostgresSink(silver_store), "company_fact", copy.deepcopy(line_tests.FACTS))
    store = Artifacts()
    out = silver_derive.execute(envelope("company_line_item"), store)
    receipt = json.loads(store.written[out["uri"]])
    with silver_store.connect() as conn:
        held = conn.execute(text("SELECT count(*) FROM silver.company_line_item")).scalar()
    assert receipt["rows"] == held > 0 and receipt["table"] == "company_line_item"
    again = Artifacts()
    silver_derive.execute(envelope("company_line_item"), again)  # a second run rebuilds the same table
    assert again.written == store.written
    assert silver_derive.check({**envelope("company_line_item"), "candidate": {"uri": out["uri"], "sha256": "x"}}, store) == (
        {"silver.derived": True}, [])


def test_the_verifier_refuses_a_table_that_no_longer_matches_its_receipt(silver_store):
    land(PostgresSink(silver_store), "company_fact", copy.deepcopy(line_tests.FACTS))
    store = Artifacts()
    out = silver_derive.execute(envelope("company_line_item"), store)
    with silver_store.begin() as conn:
        conn.execute(text("DELETE FROM silver.company_line_item WHERE ctid IN "
                          "(SELECT ctid FROM silver.company_line_item LIMIT 1)"))
    with pytest.raises(ValueError, match="differs from the table"):
        silver_derive.check({**envelope("company_line_item"), "candidate": {"uri": out["uri"], "sha256": "x"}}, store)


def test_a_build_without_the_master_database_is_refused(silver_store, monkeypatch):
    monkeypatch.setattr(silver_derive, "engines", lambda: (silver_store, None))
    for table in ("company_measure", "company_measure_input"):
        with pytest.raises(Blocked, match="reads its keys' masters \\(company\\): source the loader file"):
            silver_derive.execute(envelope(table), Artifacts())


def test_measures_are_rebuilt_from_the_line_items(silver_store):
    land(PostgresSink(silver_store), "company_line_item", copy.deepcopy(measure_tests.LINES))
    store = Artifacts()
    out = silver_derive.execute(envelope("company_measure"), store)
    assert json.loads(store.written[out["uri"]])["rows"] > 0
    assert silver_derive.check({**envelope("company_measure"), "candidate": {"uri": out["uri"], "sha256": "x"}}, store)[0] == {
        "silver.derived": True}


def test_each_input_table_is_its_own_build_over_the_same_query(silver_store):
    land(PostgresSink(silver_store), "company_fact", copy.deepcopy(line_tests.FACTS))
    land(PostgresSink(silver_store), "company_line_item", copy.deepcopy(measure_tests.LINES))
    for table in ("company_line_item_input", "company_measure_input"):
        store = Artifacts()
        out = silver_derive.execute(envelope(table), store)
        receipt = json.loads(store.written[out["uri"]])
        with silver_store.connect() as conn:
            held = conn.execute(text(f"SELECT count(*) FROM silver.{table}")).scalar()
        assert receipt["table"] == table and receipt["rows"] == held > 0


def test_a_unit_naming_a_build_or_another_check_is_refused(silver_store):
    named = envelope("company_measure")
    named["keys"]["build"] = "measures"
    with pytest.raises(ValueError, match="names the table it writes .silver. and the table it reads .reads., and no build"):
        silver_derive.execute(named, Artifacts())
    with pytest.raises(ValueError, match="verifies silver.derived only"):
        silver_derive.execute(envelope("company_line_item", checks=("x",)), Artifacts())


def test_a_build_that_gives_no_rows_from_a_source_that_holds_rows_is_refused(silver_store, monkeypatch):
    land(PostgresSink(silver_store), "company_fact", copy.deepcopy(line_tests.FACTS))
    checked(monkeypatch, derived, "run", lambda *a, **k: {})  # a build that wrote nothing
    with pytest.raises(ValueError, match="is empty although"):
        silver_derive.execute(envelope("company_line_item"), Artifacts())


def test_a_unit_that_names_another_table_than_its_build_reads_is_refused(silver_store):
    declared = envelope("company_line_item")
    declared["keys"]["reads"] = "company_line_item"
    with pytest.raises(ValueError, match="reads .*, not company_line_item"):
        silver_derive.execute(declared, Artifacts())


def test_a_snapshot_delivery_of_some_companies_removes_the_others(silver_store):
    """Why a derived table is rebuilt whole: the writer deletes every row a snapshot delivery lacks."""
    sink = PostgresSink(silver_store)
    land(sink, "company_line_item", copy.deepcopy(measure_tests.LINES))
    with silver_store.connect() as conn:
        whole = conn.execute(text("SELECT count(DISTINCT company_key) FROM silver.company_line_item")).scalar()
    one = measure_tests.LINES[0]["company_key"]
    land(sink, "company_line_item", [r for r in copy.deepcopy(measure_tests.LINES) if r["company_key"] == one])
    with silver_store.connect() as conn:
        left = conn.execute(text("SELECT count(DISTINCT company_key) FROM silver.company_line_item")).scalar()
    assert whole > 1 and left == 1


def test_links_land_as_one_row_a_period_and_a_second_build_keeps_them(postgres, monkeypatch):
    """`silver links`: the table built whole from the stored records, each build given the last one's links."""
    from bezalel.mastering import links, store as stores

    admin, _ = postgres
    edge = {"relationship_id": "invented", "type": "ISSUED_BY", "scope": "invented", "source_id": "a", "target_id": "b",
            "evidence": [{"assertion_id": "c"}], "periods": [{"valid_from": "2026-03-01T00:00:00+00:00",
                                                              "valid_from_basis": "observed", "valid_to": None,
                                                              "properties": {}}]}
    seen = []

    def portions(db, policy, as_of, last, spool, *, report):
        seen.append(list(last))
        yield [edge], {"no_master": 2}

    with silver_database(admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        for name in ("relationship", "relationship-evidence", "relationship-path", "master-binding", "set-aside"):
            silver.register(owner, spec_file(files.ROOT / "silver" / f"silver-{name}.yaml", None), runtime_role=RUNTIME)
        stores.install(owner, runtime_role=RUNTIME)  # the binding is built by a statement over the mdm tables (none hold a record here)
        monkeypatch.setattr(links, "portions", portions)
        monkeypatch.setattr(stores, "open_store", lambda engine: Master2())
        monkeypatch.setattr("bezalel.rules.registry.engine", lambda: Rules())
        monkeypatch.setattr("bezalel.rules.registry.policy", lambda conn, digest: {"relationships": {}})
        progress = []
        first = links.build(runtime, MasterPolicy(), "invented", "2026-11-06T00:00:00+00:00", progress=progress.append)
        phases = [line.split(" (elapsed", 1)[0] for line in progress]
        assert phases.index("silver links: write relationship") < phases.index("silver links: write relationship_evidence")
        assert phases.index("silver links: write relationship_evidence") < phases.index("silver links: build master bindings")
        links.build(runtime, MasterPolicy(), "invented", "2026-11-06T00:00:00+00:00")
        assert first == {"table": "relationship", "links": 1, "rows": 1, "bindings": 0, "set_aside": 0,
                         "waiting": {"no_master": 2}}
        assert seen[0] == [] and [(r["relationship_id"], r["valid_from_basis"]) for r in seen[1]] == [("invented", "observed")]
        with runtime.connect() as conn:
            evidence = [tuple(r) for r in conn.execute(text("SELECT relationship_id, assertion_id FROM silver.relationship_evidence"))]
        assert evidence == [("invented", "c")]


def test_a_store_whose_first_load_makes_no_link_builds_an_empty_table_and_a_full_one_is_never_emptied(postgres, monkeypatch):
    """A first load can make no link (its links wait for other sources): its binding is still built."""
    from bezalel.mastering import links, store as stores

    admin, _ = postgres
    edge = {"relationship_id": "invented", "type": "ISSUED_BY", "scope": "invented", "source_id": "a", "target_id": "b",
            "evidence": [{"assertion_id": "c"}], "periods": [{"valid_from": "2026-03-01T00:00:00+00:00",
                                                              "valid_from_basis": "observed", "valid_to": None,
                                                              "properties": {}}]}
    made = []
    with silver_database(admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        for name in ("relationship", "relationship-evidence", "relationship-path", "master-binding", "set-aside"):
            silver.register(owner, spec_file(files.ROOT / "silver" / f"silver-{name}.yaml", None), runtime_role=RUNTIME)
        stores.install(owner, runtime_role=RUNTIME)
        monkeypatch.setattr(links, "portions", lambda db, policy, as_of, last, spool, *, report: iter([(list(made), {"unresolved_endpoint": 1})]))
        monkeypatch.setattr(stores, "open_store", lambda engine: Master2())
        monkeypatch.setattr("bezalel.rules.registry.engine", lambda: Rules())
        monkeypatch.setattr("bezalel.rules.registry.policy", lambda conn, digest: {"relationships": {}})
        build = lambda: links.build(runtime, MasterPolicy(), "invented", "2026-11-06T00:00:00+00:00")
        assert build() == {"table": "relationship", "links": 0, "rows": 0, "bindings": 0, "set_aside": 0,
                           "waiting": {"unresolved_endpoint": 1}}
        made.append(edge)
        assert build()["rows"] == 1
        made.clear()
        with pytest.raises(Blocked, match="snapshot"):
            build()
        with runtime.connect() as conn:
            assert conn.scalar(text("SELECT count(*) FROM silver.relationship")) == 1  # nothing was removed


def test_a_links_build_whose_inputs_and_tables_are_unchanged_does_nothing_and_any_change_builds_again(postgres, monkeypatch):
    """The second build over the same stored records, policy and day reads nothing and writes nothing; a new record or an
    altered table builds again."""
    from bezalel.mastering import links, merge, store as stores
    from bezalel.mastering.store import open_store
    from tests.storage_adapters.test_mastering import COMPANY, SEC, record

    admin, _ = postgres
    edge = {"relationship_id": "invented", "type": "ISSUED_BY", "scope": "invented", "source_id": "a", "target_id": "b",
            "evidence": [{"assertion_id": "c"}], "periods": [{"valid_from": "2026-03-01T00:00:00+00:00",
                                                              "valid_from_basis": "observed", "valid_to": None,
                                                              "properties": {}}]}
    calculated = []

    def portions(db, policy, as_of, last, spool, *, report):
        calculated.append(as_of)
        yield [edge], {"no_master": 2}

    with silver_database(admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        for name in ("relationship", "relationship-evidence", "relationship-path", "master-binding", "set-aside"):
            silver.register(owner, spec_file(files.ROOT / "silver" / f"silver-{name}.yaml", None), runtime_role=RUNTIME)
        stores.install(owner, runtime_role=RUNTIME)
        monkeypatch.setattr(links, "portions", portions)
        monkeypatch.setattr("bezalel.rules.registry.engine", lambda: Rules())
        monkeypatch.setattr("bezalel.rules.registry.policy", lambda conn, digest: {"relationships": {}})
        day = "2026-11-06T00:00:00+00:00"

        def build(when=day):
            phases = []
            result = links.build(runtime, runtime, "invented", when, progress=lambda line: phases.append(line.split(" (elapsed", 1)[0]))
            return result, phases

        first, phases = build()
        assert len(calculated) == 1 and "silver links: reuse links" not in phases
        again, phases = build("2026-11-06T23:00:00+00:00")  # the same day, a later hour
        assert len(calculated) == 1 and "silver links: reuse links" in phases and "silver links: read link assertions" not in phases
        assert again == first

        _, phases = build("2026-11-07T00:00:00+00:00")  # a new day
        assert len(calculated) == 2

        db = open_store(runtime)  # a record the links are calculated from
        merge.merge_file(db, COMPANY, [record(SEC, "K1", cik="0000000017")])
        db.commit()
        db.close()
        build("2026-11-07T01:00:00+00:00")
        assert len(calculated) == 3

        with owner.begin() as conn:  # a table a build wrote, changed
            conn.execute(text("DELETE FROM silver.relationship"))
        build("2026-11-07T02:00:00+00:00")
        assert len(calculated) == 4
        with runtime.connect() as conn:
            assert conn.scalar(text("SELECT count(*) FROM silver.relationship")) == 1


def test_a_unit_naming_the_links_build_is_refused():
    with pytest.raises(ValueError, match="and no build"):
        silver_derive._unit({"keys": {"build": "links", "silver": "relationship", "reads": "mastering_record"}})


@contextlib.contextmanager
def bare_tables(admin, facts: tuple, lines: tuple):
    """The two tables the floor reads, holding only company keys (each an expression over 1..count),
    behind a login with little memory and five seconds for a statement."""
    with silver_database(admin) as (owner, _):
        with owner.begin() as conn:
            conn.execute(text("CREATE SCHEMA silver"))
            conn.execute(text(f"CREATE TABLE silver.company_fact AS SELECT ({facts[0]})::text AS company_key "
                              f"FROM generate_series(1, {facts[1]}) n"))
            conn.execute(text(f"CREATE TABLE silver.company_line_item AS SELECT ({lines[0]})::text AS company_key "
                              f"FROM generate_series(1, {lines[1]}) n"))
        small = create_engine(owner.url, connect_args={"options": "-c work_mem=64kB -c statement_timeout=5000"})
        try:
            yield small
        finally:
            small.dispose()


def test_the_floor_is_answered_in_seconds_over_a_source_larger_than_memory(postgres):
    admin, _ = postgres
    with bare_tables(admin, ("n % 20000", 400000), ("n % 20000", 20000)) as small:
        silver_derive._floor(small, PostgresSink(small), "company_line_item", "company_fact", 20000, keyed=True)


def test_the_floor_refuses_a_company_the_source_does_not_hold(postgres):
    admin, _ = postgres
    with bare_tables(admin, ("n", 3), ("n", 5)) as small:
        with pytest.raises(ValueError, match="holds 2 companies that silver.company_fact does not"):
            silver_derive._floor(small, PostgresSink(small), "company_line_item", "company_fact", 5, keyed=True)


class Rules:
    """The Rules Database: links.build reads the policy there."""
    def connect(self):
        from contextlib import nullcontext

        return nullcontext(None)

    def dispose(self):
        pass


class MasterPolicy(Master):
    def connect(self):
        from contextlib import nullcontext

        return nullcontext(None)


class Master2:
    def close(self):
        pass

    def bindings(self):
        return []

    def held_back_sources(self):
        return []

    def held_back(self, paths):
        return iter(())


def test_a_deferred_build_leaves_the_table_as_it_is_and_its_receipt_says_so(silver_store):
    land(PostgresSink(silver_store), "company_fact", copy.deepcopy(line_tests.FACTS))
    unit = envelope("company_line_item")
    unit["keys"]["deferred"] = "true"
    store = Artifacts()

    written = silver_derive.execute(unit, store)

    assert json.loads(store.verified(written)) == {"version": 1, "build": "company_line_item", "table": "company_line_item",
                                                   "deferred": True}
    with silver_store.connect() as conn:
        assert conn.execute(text("select count(*) from silver.company_line_item")).scalar() == 0
    assert silver_derive.check({**unit, "candidate": written}, store)[0] == {"silver.derived": True}


def test_one_rebuild_after_the_loads_builds_every_derived_table(silver_store):
    land(PostgresSink(silver_store), "company_fact", copy.deepcopy(line_tests.FACTS))

    built = silver_derive.rebuild(silver_store, Master())

    assert list(built) == ["company_split", "company_line_item", "company_line_item_input", "company_measure", "company_measure_input"]
    with silver_store.connect() as conn:
        for table, rows in built.items():
            assert conn.execute(text(f"select count(*) from silver.{table}")).scalar() == rows
    assert built["company_line_item"] > 0 and built["company_measure"] > 0


def test_a_rebuild_of_a_store_with_no_facts_builds_nothing(silver_store):
    assert silver_derive.rebuild(silver_store, Master()) == {}


BUILT = ("company_split", "company_line_item", "company_line_item_input", "company_measure", "company_measure_input")


@contextlib.contextmanager
def statements(engine):
    """Every statement the engine sends while the block runs, its whitespace folded."""
    seen = []

    def note(conn, cursor, statement, parameters, context, executemany):
        seen.append(" ".join(statement.split()))

    event.listen(engine, "before_cursor_execute", note)
    try:
        yield seen
    finally:
        event.remove(engine, "before_cursor_execute", note)


def fact_reads(seen: list[str]) -> list[str]:
    """The statements that read the facts' rows for a build (in key order), not a count or a distinct."""
    return [s for s in seen if "FROM silver.company_fact" in s and "ORDER BY" in s]


def held(engine) -> dict:
    """Each derived table's rows, the landing time left out."""
    with engine.connect() as conn:
        return {name: sorted(tuple(v for v in row if not hasattr(v, "tzinfo")) for row in conn.execute(text(f"SELECT * FROM silver.{name}")))
                for name in BUILT}


def test_a_rebuild_reads_the_facts_once_a_batch_for_every_build(silver_store):
    land(PostgresSink(silver_store), "company_fact", copy.deepcopy(line_tests.FACTS))

    with statements(silver_store) as seen:
        silver_derive.rebuild(silver_store, Master())

    # Four companies are one batch: the splits, the line items and the measures read their facts in one query.
    assert len(fact_reads(seen)) == 1


def test_a_rebuild_leaves_no_change_row_so_the_next_one_reads_no_fact(listed_store):
    land(PostgresSink(listed_store), "company_fact", copy.deepcopy(line_tests.FACTS))
    first = silver_derive.rebuild(listed_store, Master())

    with listed_store.connect() as conn:  # the rows its own landings recorded (a split read by the line items) go too
        assert conn.execute(text("SELECT count(*) FROM silver.changed_partition")).scalar() == 0
    with statements(listed_store) as seen:
        assert silver_derive.rebuild(listed_store, Master()) == first
    assert fact_reads(seen) == []


def test_building_the_tables_together_equals_building_each_on_its_own(listed_store):
    land(PostgresSink(listed_store), "company_fact", copy.deepcopy(line_tests.FACTS))
    silver_derive.rebuild(listed_store, Master())
    together = held(listed_store)

    sink = PostgresSink(listed_store)
    for table in ("company_split", "company_line_item", "company_measure"):
        derived.run(listed_store, Master(), sink, table, together=True, every=True)

    assert held(listed_store) == together
    # The facts hold no stock split, so the splits table is empty and every other table holds rows.
    assert {name: bool(rows) for name, rows in together.items()} == {name: name != "company_split" for name in BUILT}


def test_the_companies_dealt_out_to_workers_build_what_one_worker_builds(listed_store, monkeypatch):
    from bezalel.workers.lanes import spread

    land(PostgresSink(listed_store), "company_fact", copy.deepcopy(line_tests.FACTS))
    shares = []

    def in_turn(task, before, items, lanes, after=()):  # each share as a process would take it, here one after another
        parts = [share for share in spread(items, lanes) if share]
        shares.extend(parts)
        return [task(*before, share, *after) for share in parts]

    monkeypatch.setattr(silver_derive, "in_lanes", in_turn)
    mdm = Master()
    mdm.url = listed_store.url  # a worker opens its MDM engine from the URL it is given; the masters are stubbed
    silver_derive.rebuild(listed_store, mdm, workers=2)
    dealt, two = held(listed_store), list(shares)
    silver_derive.rebuild(listed_store, Master(), every=True)

    assert two == [["0000000001", "0000000003"], ["0000000002", "0000000004"]]
    assert held(listed_store) == dealt
