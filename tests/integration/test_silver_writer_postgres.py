"""Real PG16: the silver writer (profiling ticket 06).

The silver schema is created from zero with the owner and a restricted runtime
apart; a spec becomes a table with a comment on every column; the same spec
again changes nothing and a changed spec is refused; each load mode reruns
without change; a link names how a row finds its master by a join, and no id is
written onto the row.

CI starts PG16 in Docker, like every PG16 test here. PG16_ADMIN_URL points the
module at an existing PG16 server instead (a superuser URL).
"""

from __future__ import annotations

import contextlib
import os
import time
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from bezalel.control_contract import Blocked
from bezalel.silver_writer import database as silver
from bezalel.silver_writer.sink import PostgresSink
from bezalel.silver_writer.writer import land
from tests.support import masters
from tests.integration import test_entity_context_postgres as entity_context
from tests.integration import test_mdm_postgres as core
from tests.support import pg16
from tests.support.silver_spec import a_spec

RUNTIME = "silver_runtime"


@pytest.fixture(scope="module")
def postgres():
    if url := os.environ.get("PG16_ADMIN_URL"):  # a server kept between runs
        yield from _servers(url)
        return
    # Docker in CI; PG16_SERVER=pgserver runs on a local PostgreSQL 16 (tests/support/pg16.py).
    with pg16.server() as found:
        yield from _servers(found.url())


def _servers(url):
    admin = create_engine(url)
    deadline = time.monotonic() + 30
    while True:
        try:
            with admin.connect() as conn:
                conn.execute(text("SELECT 1"))
            break
        except DBAPIError:
            if time.monotonic() > deadline:
                pytest.fail("PostgreSQL did not become ready")
            time.sleep(0.1)
    with admin.execution_options(isolation_level="AUTOCOMMIT").connect() as conn:
        # A server kept between runs still holds the MDM template an earlier run made.
        conn.exec_driver_sql(f"DROP DATABASE IF EXISTS {core.TEMPLATE} WITH (FORCE)")
        if not conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname='clean_application'")):
            conn.execute(text("CREATE ROLE clean_application LOGIN PASSWORD 'test' "
                              "NOSUPERUSER NOCREATEDB NOCREATEROLE"))
    app = create_engine(admin.url.set(username="clean_application", password="test"))
    yield admin, app
    app.dispose()
    admin.dispose()
    core._templates.pop(core.server_key(admin), None)


@contextlib.contextmanager
def silver_database(admin):
    """An empty database for the silver schema, its owner and its restricted runtime login."""
    name = f"silver_{uuid4().hex[:10]}"
    server = admin.execution_options(isolation_level="AUTOCOMMIT")
    with server.connect() as conn:
        if not conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname=:r"), {"r": RUNTIME}):
            conn.exec_driver_sql(f"CREATE ROLE {RUNTIME} LOGIN PASSWORD 'test' NOSUPERUSER NOCREATEDB NOCREATEROLE")
        conn.exec_driver_sql(f"CREATE DATABASE {name}")
    owner = create_engine(admin.url.set(database=name))
    runtime = create_engine(admin.url.set(database=name, username=RUNTIME, password="test"))
    try:
        yield owner, runtime
    finally:
        owner.dispose()
        runtime.dispose()
        with server.connect() as conn:
            conn.exec_driver_sql(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture
def stores(postgres):
    """An initialized silver database."""
    admin, _ = postgres
    with silver_database(admin) as (owner, runtime):
        with pytest.raises(Blocked, match="not initialized"):
            silver.init(owner, runtime_role=RUNTIME, existing_only=True)
        first = silver.init(owner, runtime_role=RUNTIME)
        assert silver.init(owner, runtime_role=RUNTIME, existing_only=True) == first  # installs nothing
        yield owner, runtime


MEMBERS = "openfigi.security.v4"


def member(key: str, *figis: str) -> dict:
    """A master by its FIGI, or a record whose FIGIs reach several."""
    return core.source(key=key, source_code=MEMBERS, kind="security", fields={"name_of_issuer": f"INVENTED {key}"},
                       identifiers={"figi": list(figis) or [masters.figi(f"00TSTX{ord(key) - 90:02d}")]})


def visit_spec(**more):
    link = {"columns": ["member_id"], "kinds": ["security"], "source_code": MEMBERS, "to_part": "member",
            "source_key": "member_id", "inclusion": 1.0}
    return a_spec(links=[link], **more)


def widened():
    """The visit spec with one column's type changed: another table's shape."""
    spec = visit_spec()
    spec["columns"] = [{**c, "type": "VARCHAR"} if c["name"] == "amount" else c for c in spec["columns"]]
    return spec


def visits(*changes):
    base = [{"visit_id": 1, "member_id": "a", "amount": "10.50", "visited_on": "2026-10-01", "tags": ["x"]},
            {"visit_id": 2, "member_id": "b", "amount": "3", "visited_on": "2026-10-02", "tags": None},
            {"visit_id": 3, "member_id": "z", "amount": None, "visited_on": "2026-10-03", "tags": []}]
    for number, field, value in changes:
        base[number - 1] = {**base[number - 1], field: value}
    return base


def table(runtime, name="visit"):
    with runtime.connect() as conn:
        return {r["visit_id"]: dict(r) for r in conn.execute(
            text(f'SELECT * FROM silver."{name}" ORDER BY visit_id')).mappings()}


def test_the_runtime_reads_specs_and_writes_rows_but_cannot_register_or_create(stores):
    owner, runtime = stores
    with runtime.connect() as conn:
        assert not conn.scalar(text("SELECT has_schema_privilege('silver','CREATE')"))
        assert not conn.scalar(text("SELECT has_table_privilege('config.table_spec','INSERT')"))
    with pytest.raises(Blocked, match="Separate schema owner"):
        silver.register(runtime, visit_spec(), runtime_role=RUNTIME)


def test_a_dropped_table_takes_its_spec_so_a_changed_spec_registers_and_a_read_table_stays(stores):
    owner, runtime = stores
    silver.register(owner, visit_spec(), runtime_role=RUNTIME)
    with owner.begin() as conn:
        conn.execute(text("CREATE VIEW silver.visit_reader AS SELECT * FROM silver.visit"))
    with pytest.raises(DBAPIError, match="visit_reader"):
        silver.drop(owner, "visit", runtime_role=RUNTIME)
    assert silver.created(runtime, visit_spec())["same"] is True  # the refused drop left the table and its spec
    with pytest.raises(Blocked, match="Separate schema owner"):
        silver.drop(runtime, "visit", runtime_role=RUNTIME)
    with owner.begin() as conn:
        conn.execute(text("DROP VIEW silver.visit_reader"))
    assert silver.drop(owner, "visit", runtime_role=RUNTIME) == {"table": "visit", "dropped": True}
    assert silver.created(runtime, visit_spec())["created"] is False
    assert silver.register(owner, widened(), runtime_role=RUNTIME)["created"] is True
    with pytest.raises(Blocked, match="no registered spec"):
        silver.drop(owner, "never_registered", runtime_role=RUNTIME)


def test_a_spec_becomes_a_table_with_comments_and_a_changed_spec_is_refused(stores):
    owner, runtime = stores
    assert silver.created(runtime, visit_spec()) == {"table": visit_spec()["table"], "created": False, "same": False}
    assert silver.register(owner, visit_spec(), runtime_role=RUNTIME)["created"] is True
    assert silver.register(owner, visit_spec(), runtime_role=RUNTIME)["created"] is False
    # The runtime login reads whether its table is there, and with which spec, and creates nothing.
    assert silver.created(runtime, visit_spec()) == {"table": visit_spec()["table"], "created": True, "same": True}
    assert silver.created(runtime, widened())["same"] is False
    with pytest.raises(Blocked, match="registered as a new table"):
        silver.register(owner, widened(), runtime_role=RUNTIME)
    with owner.connect() as conn:
        types = dict(conn.execute(text(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema='silver' AND table_name='visit'")).all())
        comments = conn.execute(text(
            "SELECT count(*) FROM information_schema.columns c WHERE table_schema='silver' AND table_name='visit' "
            "AND col_description('silver.visit'::regclass, c.ordinal_position) IS NULL")).scalar()
        context = conn.execute(text("SELECT * FROM config.table_context WHERE table_name='visit'")).mappings().one()
    assert types == {"visit_id": "bigint", "member_id": "text", "amount": "numeric", "visited_on": "date",
                     "tags": "jsonb", "loaded_at": "timestamp with time zone"}
    assert comments == 0  # every column says what it holds
    assert context["links"] == [{"columns": ["member_id"], "kinds": ["security"], "source_code": MEMBERS,
                                 "source_key": "member_id", "inclusion": 1.0}]
    assert context["key"] == ["visit_id"] and context["load_mode"] == "append"


def test_append_lands_typed_rows_reruns_unchanged_and_refuses_a_changed_row(stores):
    owner, runtime = stores
    silver.register(owner, visit_spec(), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    first = land(sink, "visit", visits())
    assert (first["inserted"], first["changed"]) == (3, 0)
    rows = table(runtime)
    assert rows[3]["member_id"] == "z" and "member_id_mdm_id" not in rows[3]  # a master is found by a join
    assert str(rows[1]["amount"]) == "10.50" and rows[1]["tags"] == ["x"] and rows[3]["tags"] == []
    again = land(sink, "visit", visits())
    assert (again["inserted"], again["changed"], again["deleted"]) == (0, 0, 0)
    assert table(runtime) == rows
    with pytest.raises(Blocked, match="append only"):
        land(sink, "visit", visits((2, "amount", "4")))
    assert table(runtime) == rows  # nothing written
    # Initializing again over the populated schema installs nothing and keeps the runtime's rights.
    assert silver.init(owner, runtime_role=RUNTIME, existing_only=True)
    assert land(sink, "visit", visits())["inserted"] == 0


@pytest.mark.parametrize("load_mode", ["append", "upsert", "snapshot"])
def test_a_login_without_temporary_lands_every_load_mode(stores, load_mode):
    owner, runtime = stores
    with owner.execution_options(isolation_level="AUTOCOMMIT").connect() as conn:
        conn.exec_driver_sql(f'REVOKE TEMPORARY ON DATABASE "{conn.scalar(text("SELECT current_database()"))}" '
                             "FROM PUBLIC")
    with runtime.connect() as conn:
        assert not conn.scalar(text("SELECT has_database_privilege(current_database(), 'TEMPORARY')"))
    silver.register(owner, visit_spec(load_mode=load_mode), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    assert land(sink, "visit", visits())["inserted"] == 3
    if load_mode == "append":
        return
    changed = land(sink, "visit", visits((2, "amount", "4"))[:2])
    assert changed["changed"] == 1
    assert sorted(table(runtime)) == ([1, 2] if load_mode == "snapshot" else [1, 2, 3])
    assert table(runtime)[2]["amount"] == 4


def test_a_snapshot_that_may_be_empty_is_emptied_by_an_empty_delivery_and_any_other_refuses_it(stores):
    """A list a parent owns (a chain of links) is empty when the parent has none: its snapshot says so."""
    owner, runtime = stores
    silver.register(owner, visit_spec(load_mode="snapshot", may_be_empty=True), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    assert land(sink, "visit", visits())["inserted"] == 3
    assert land(sink, "visit", [])["deleted"] == 3
    assert table(runtime) == {}


def test_a_snapshot_not_marked_empty_refuses_an_empty_delivery(stores):
    owner, runtime = stores
    silver.register(owner, visit_spec(load_mode="snapshot"), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    land(sink, "visit", visits())
    with pytest.raises(Blocked, match="empty delivery"):
        land(sink, "visit", [])
    assert sorted(table(runtime)) == [1, 2, 3]


def test_a_flagged_row_lands_with_its_failed_checks_and_a_refused_row_does_not(stores, database):
    owner, runtime = stores
    checks = [{"id": "known_member", "check": "in_set", "column": "member_id", "values": ["a", "b"],
               "on_fail": "flag", "why": "members are a or b"},
              {"id": "has_day", "check": "one_value", "column": "member_id", "per": "visited_on",
               "on_fail": "exception", "why": "one member a day"}]
    silver.register(owner, visit_spec(table="checked_visit", dq_checks=checks), runtime_role=RUNTIME)
    with owner.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM pg_attribute WHERE attrelid = 'silver.checked_visit'::regclass "
                                "AND attname = 'quality'")) == 0   # DQ checks add no column
    sink = PostgresSink(runtime)
    delivered = visits() + [{"visit_id": 4, "member_id": "a", "amount": None, "visited_on": "2026-10-09", "tags": None},
                            {"visit_id": 5, "member_id": "b", "amount": None, "visited_on": "2026-10-09", "tags": None}]
    first = land(sink, "checked_visit", delivered)
    assert first["inserted"] == 3 and (first["quality"]["rows_flagged"], first["quality"]["rows_refused"]) == (1, 2)
    rows = table(runtime, "checked_visit")
    assert sorted(rows) == [1, 2, 3]   # the flagged row landed; the two refused rows did not
    assert first["quality"]["checks"]["known_member"]["rows_failed"] == 1
    again = land(sink, "checked_visit", delivered)
    assert (again["inserted"], again["changed"]) == (0, 0)
    assert table(runtime, "checked_visit") == rows
    # One member a day, flagged: delivered together, rows 1 and 2 tie on their day and are both counted;
    # row 1 delivered alone passes. The flags are counted in the landing report and written nowhere else.
    day = [{"id": "one_member_a_day", "check": "one_value", "column": "member_id", "per": "visited_on",
            "on_fail": "flag", "why": "one member a day"}]
    silver.register(owner, visit_spec(table="daily_visit", dq_checks=day), runtime_role=RUNTIME)
    same_day = [{**v, "visited_on": "2026-10-01"} for v in visits()[:2]]
    together = land(sink, "daily_visit", same_day)
    assert together["quality"]["rows_flagged"] == 2
    alone = land(sink, "daily_visit", same_day[:1])
    assert alone["changed"] == 0 and alone["quality"]["rows_flagged"] == 0


def test_a_merged_masters_records_bind_to_the_survivor(database):
    """p and q land apart, then a record holding both FIGIs merges them: both source keys then bind to one master."""
    from bezalel.mastering import reads
    from bezalel.mastering.store import open_store
    p_, q_ = member("p"), member("q")
    found = masters.seed(database.application, [p_]) | masters.seed(database.application, [q_])
    left, right = found["p"], found["q"]
    assert left != right
    survivor = masters.seed(database.application, [member("r", *p_["identifiers"]["figi"], *q_["identifiers"]["figi"])])["r"]
    store = open_store(database.application)
    try:
        bound = {key: entity for code, key, _, entity in store.bindings() if code == MEMBERS}
        assert {reads.master(store, bound["p"])["canonical_id"], reads.master(store, bound["q"])["canonical_id"]} == {survivor}
        assert bound["p"] == bound["q"]
    finally:
        store.rollback(); store.close()


def test_a_name_with_symbols_is_quoted_everywhere(stores):
    owner, runtime = stores
    odd = a_spec(table="Odd % : Table", columns=[
        {"name": "Line No.", "type": "BIGINT", "nullable": False},
        {"name": "Price ($) 100%", "type": "DOUBLE", "nullable": True}],
        key=["Line No."], links=[], master_through="member", time={"as_of": None, "as_at": "loaded_at", "event_time": None}, partition=[])
    silver.register(owner, odd, runtime_role=RUNTIME)
    assert land(PostgresSink(runtime), "Odd % : Table", [{"Line No.": 1, "Price ($) 100%": 2.5}])["inserted"] == 1
    with runtime.connect() as conn:  # the table and its columns carry the names exactly as the spec writes them
        names = conn.execute(text("SELECT column_name FROM information_schema.columns "
                                  "WHERE table_schema='silver' AND table_name=:t ORDER BY ordinal_position"),
                             {"t": "Odd % : Table"}).scalars().all()
    assert names == ["Line No.", "Price ($) 100%", "loaded_at"]


def test_an_agent_reads_a_table_spec_through_context(stores):
    import json

    from bezalel.context import LIMIT_BYTES, ContextError, store_for
    from bezalel.silver_writer.context import TableContext

    owner, runtime = stores
    silver.register(owner, visit_spec(), runtime_role=RUNTIME)
    assert store_for("silver").variable == "silver"
    answer = TableContext(runtime).answer(entity_context.args("silver", "visit"))
    assert len(json.dumps(answer).encode()) <= LIMIT_BYTES
    assert answer["kind"] == "silver table" and answer["key"] == ["visit_id"] and answer["load_mode"] == "append"
    assert answer["links"][0]["source_key"] == "member_id"
    assert answer["trust"]["spec_ref"].startswith("config.table_spec/visit@")
    with runtime.connect() as conn:  # the next step an agent is offered runs as written
        assert conn.exec_driver_sql(answer["next_step"]).all() == []
    listed = TableContext(runtime).answer(entity_context.args("silver"))
    assert [t["table_name"] for t in listed["tables"]] == ["visit"]
    with pytest.raises(ContextError, match="No silver table"):
        TableContext(runtime).answer(entity_context.args("silver", "nope"))


def test_interval_text_transport_is_preserved(stores):
    from datetime import timedelta
    owner, runtime = stores
    config = a_spec(links=[], master_through="member", columns=[{"name": "visit_id", "type": "BIGINT", "nullable": False},
        {"name": "duration", "type": "INTERVAL", "nullable": True}], partition=[],
        time={"as_of": None, "as_at": "loaded_at", "event_time": None})
    silver.register(owner, config, runtime_role=RUNTIME)
    assert land(PostgresSink(runtime), "visit", [{"visit_id": 1, "duration": "2 days 01:02:03.123456"}])["inserted"] == 1
    assert table(runtime)[1]["duration"] == timedelta(days=2, hours=1, minutes=2, seconds=3, microseconds=123456)


def test_two_deliveries_stage_side_by_side_and_only_the_merge_waits(stores):
    """A delivery still sending its rows does not hold up another delivery to the same table: the table is
    locked for the merge of staged rows, not while they are staged."""
    import threading

    owner, runtime = stores
    silver.register(owner, visit_spec(), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    spec = sink.spec("visit")
    first, second, third = visits()
    staging, go, results = threading.Event(), threading.Event(), {}

    def slow_rows():
        yield first
        staging.set()  # its first row is staged; the rest have not arrived
        go.wait(30)
        yield second

    slow = threading.Thread(target=lambda: results.update(slow=sink.write(spec, slow_rows())))
    quick = threading.Thread(target=lambda: results.update(quick=sink.write(spec, [third])))
    slow.start()
    try:
        assert staging.wait(30)
        quick.start()
        quick.join(15)
        landed_meanwhile = not quick.is_alive()
    finally:
        go.set()
        slow.join(30)
        quick.join(30)
    assert landed_meanwhile, "the quick delivery waited for the slow one to finish sending its rows"
    assert (results["slow"]["inserted"], results["quick"]["inserted"]) == (2, 1)
    assert sorted(table(runtime)) == [1, 2, 3]


def _open_insert(runtime, name, visit_id, amount):
    """Another delivery's merge in progress: a row inserted into the table and not yet committed."""
    conn = runtime.connect()
    tx = conn.begin()
    conn.execute(text(f'INSERT INTO silver."{name}" (visit_id, amount, loaded_at) VALUES (:i, :a, now())'),
                 {"i": visit_id, "a": amount})
    return conn, tx


def _waits_on_a_lock(runtime, fragment, seconds=10):
    """Whether a session running a statement with `fragment` is waiting on a lock now (polled, not guessed)."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        with runtime.connect() as conn:
            if conn.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock' "
                                "AND query ILIKE :q AND pid <> pg_backend_pid()"), {"q": f"%{fragment}%"}):
                return True
        time.sleep(0.05)
    return False


def _deliver(sink, spec, rows, results, key):
    try:
        results[key] = sink.write(spec, rows)
    except Blocked as exc:
        results[key] = exc


def test_deliveries_of_different_keys_merge_while_another_merge_is_open(stores):
    """A merge in progress on one table does not hold up a delivery of other keys: no table lock."""
    import threading

    owner, runtime = stores
    silver.register(owner, visit_spec(load_mode="upsert"), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    spec = sink.spec("visit")
    held, tx = _open_insert(runtime, "visit", 100, "1")
    results = {}
    delivery = threading.Thread(target=_deliver, args=(sink, spec, visits()[:2], results, "a"))
    delivery.start()
    try:
        delivery.join(20)
        landed_meanwhile = not delivery.is_alive()
    finally:
        tx.commit()
        held.close()
        delivery.join(30)
    assert landed_meanwhile, "a delivery of other keys waited for another merge on the same table"
    assert results["a"]["inserted"] == 2
    assert sorted(table(runtime)) == [1, 2, 100]


def test_a_snapshot_still_takes_the_whole_table(stores):
    """A snapshot deletes the rows it does not hold, so it merges alone."""
    import threading

    owner, runtime = stores
    silver.register(owner, visit_spec(load_mode="snapshot"), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    spec = sink.spec("visit")
    held, tx = _open_insert(runtime, "visit", 100, "1")
    results = {}
    delivery = threading.Thread(target=_deliver, args=(sink, spec, visits()[:2], results, "a"))
    delivery.start()
    try:
        waited = _waits_on_a_lock(runtime, "LOCK TABLE")
    finally:
        tx.commit()
        held.close()
        delivery.join(30)
    assert waited, "a snapshot merged while another merge on its table was open"
    assert sorted(table(runtime)) == [1, 2]  # key 100 is absent from the snapshot, so the snapshot removed it


def test_the_same_key_delivered_at_once_leaves_one_row_and_an_append_refuses_a_different_value(stores):
    import threading

    owner, runtime = stores
    silver.register(owner, visit_spec(), runtime_role=RUNTIME)  # append
    sink = PostgresSink(runtime)
    spec = sink.spec("visit")
    held, tx = _open_insert(runtime, "visit", 1, "99")  # visit 1 is arriving with another amount
    results = {}
    delivery = threading.Thread(target=_deliver, args=(sink, spec, [visits()[0]], results, "a"))
    delivery.start()
    assert _waits_on_a_lock(runtime, "INSERT INTO silver"), "the delivery did not wait for the delivery holding its key"
    tx.commit()
    held.close()
    delivery.join(30)
    assert isinstance(results["a"], Blocked) and "append only" in str(results["a"])
    assert table(runtime)[1]["amount"] == 99  # the row that was there first is the row that stays
    assert len(table(runtime)) == 1


def test_the_same_rows_delivered_by_two_deliveries_at_once_land_once(stores):
    import threading

    owner, runtime = stores
    silver.register(owner, visit_spec(load_mode="upsert"), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    spec = sink.spec("visit")
    results = {}
    threads = [threading.Thread(target=_deliver, args=(sink, spec, visits(), results, k)) for k in "ab"]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert not any(isinstance(r, Blocked) for r in results.values()), results
    assert sorted(table(runtime)) == [1, 2, 3]
    assert sum(r["inserted"] for r in results.values()) == 3  # each row landed once, whichever delivery got it


def test_two_upserts_of_different_keys_at_once_leave_the_rows_they_leave_in_turn(stores):
    import threading

    owner, runtime = stores
    silver.register(owner, visit_spec(load_mode="upsert"), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    spec = sink.spec("visit")
    first, second, third = visits()
    results = {}
    threads = [threading.Thread(target=_deliver, args=(sink, spec, rows, results, name))
               for name, rows in (("a", [first]), ("b", [second, third]))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert (results["a"]["inserted"], results["b"]["inserted"]) == (1, 2), results
    assert sorted(table(runtime)) == [1, 2, 3]


def test_two_deliveries_changing_the_same_rows_in_opposite_orders_refuse_the_one_the_database_ends(stores):
    """A deadlock between a delivery's updates and another merge's is refused in words ("deliver again"), and the other merge lands."""
    import threading

    owner, runtime = stores
    silver.register(owner, visit_spec(load_mode="upsert"), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    spec = sink.spec("visit")
    sink.write(spec, visits()[:2])
    other = runtime.connect()
    other_tx = other.begin()
    other.execute(text('UPDATE silver."visit" SET amount = 20 WHERE visit_id = 2'))  # the other merge holds row 2
    changed = visits((1, "amount", "11"), (2, "amount", "12"))[:2]
    results = {}
    delivery = threading.Thread(target=_deliver, args=(sink, spec, changed, results, "a"))
    delivery.start()
    try:
        assert _waits_on_a_lock(runtime, "UPDATE silver"), "the delivery did not wait for the row the other merge holds"
        other.execute(text('UPDATE silver."visit" SET amount = 21 WHERE visit_id = 1'))  # it reaches for row 1, which the delivery holds
        other_tx.commit()
    finally:
        other.close()
        delivery.join(30)
    assert isinstance(results["a"], Blocked) and "deliver again" in str(results["a"])
    assert table(runtime)[1]["amount"] == 21 and table(runtime)[2]["amount"] == 20  # the other merge's rows stand


def test_a_delivery_the_database_ends_for_a_deadlock_is_delivered_again(stores):
    """Two parts of a load writing the same rows: the one the database ends is sent again, and neither part stops."""
    import threading

    owner, runtime = stores
    silver.register(owner, visit_spec(load_mode="upsert"), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    sink.write(sink.spec("visit"), visits()[:2])
    other = runtime.connect()
    other_tx = other.begin()
    other.execute(text('UPDATE silver."visit" SET amount = 20 WHERE visit_id = 2'))
    results = {}

    def deliver():
        results["a"] = land(sink, "visit", visits((1, "amount", "11"), (2, "amount", "12"))[:2])

    delivery = threading.Thread(target=deliver)
    delivery.start()
    try:
        assert _waits_on_a_lock(runtime, "UPDATE silver"), "the delivery did not wait for the row the other merge holds"
        other.execute(text('UPDATE silver."visit" SET amount = 21 WHERE visit_id = 1'))
        other_tx.commit()
    finally:
        other.close()
        delivery.join(30)
    assert results["a"]["changed"] == 2
    assert [table(runtime)[key]["amount"] for key in (1, 2)] == [11, 12]


def _many_visits(count):
    return [{"visit_id": n, "member_id": "a", "amount": "1", "visited_on": "2026-10-01", "tags": None} for n in range(1, count + 1)]


@pytest.mark.parametrize("load_mode", ["append", "snapshot"])
def test_a_delivery_costs_one_statement_a_batch_and_returns_no_key_it_already_holds(stores, load_mode):
    """Each 1,000-row batch is one round trip: the missing rows are inserted and the differing ones found in one statement, and a
    snapshot's delivered keys are read from the batch, not echoed back by the server (a landing was three round trips a batch)."""
    from sqlalchemy import event

    owner, runtime = stores
    silver.register(owner, visit_spec(load_mode=load_mode), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    from bezalel.silver_writer import relational

    rows = _many_visits(2 * relational.POSTGRES_BATCH + 500)
    assert land(sink, "visit", rows)["inserted"] == len(rows)
    seen = []
    listener = lambda conn, cur, statement, *rest: seen.append(statement.lower())
    event.listen(runtime, "before_cursor_execute", listener)
    try:
        again = land(sink, "visit", rows)
    finally:
        event.remove(runtime, "before_cursor_execute", listener)
    assert again["inserted"] == 0 and again["changed"] == 0 and again.get("deleted", 0) == 0
    assert len([s for s in seen if "unnest" in s]) == 3  # three batches (two full and one of 500), one statement each


def test_a_snapshot_with_a_changed_row_and_a_row_the_delivery_dropped_still_updates_and_removes(stores):
    owner, runtime = stores
    silver.register(owner, visit_spec(load_mode="snapshot"), runtime_role=RUNTIME)
    sink = PostgresSink(runtime)
    assert land(sink, "visit", _many_visits(2100))["inserted"] == 2100
    delivery = _many_visits(2100)[:2050]
    delivery[1500] = {**delivery[1500], "amount": "9"}
    result = land(sink, "visit", delivery)
    assert (result["inserted"], result["changed"], result["deleted"]) == (0, 1, 50)
    assert len(table(runtime)) == 2050 and table(runtime)[1501]["amount"] == 9
