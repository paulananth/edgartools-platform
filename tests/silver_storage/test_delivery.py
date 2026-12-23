"""The normal Silver registration and delivery caller; invented data only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from tests.support.duty import duty_url
from bezalel.control_contract import Blocked
from bezalel.silver_writer.database import init, register
from bezalel.silver_writer.context import TableContext
from bezalel.silver_writer.relational import DatabaseSink
from bezalel.silver_writer.tables import data_table
from bezalel.silver_writer.writer import land
from tests.support.silver_spec import a_spec


@pytest.fixture
def silver(database_factory):
    with database_factory(store="silver") as (owner, runtime, role):
        with pytest.raises(Blocked, match="not initialized"):
            init(owner, runtime_role=role, existing_only=True)
        installed = init(owner, runtime_role=role)
        assert init(owner, runtime_role=role, existing_only=True) == installed
        yield owner, runtime, role


def spec(**values):
    return a_spec(table="delivery_" + uuid4().hex[:10], links=[], master_through="member", **values)


def rows():
    return [{"visit_id": 1, "member_id": "invented-a", "amount": "1.50", "visited_on": "2026-10-01", "tags": ["x"]},
            {"visit_id": 2, "member_id": "invented-b", "amount": None, "visited_on": None, "tags": None}]


def stored(runtime, config):
    with runtime.connect() as conn:
        table = data_table(config, runtime.dialect.name)
        return [dict(r) for r in conn.execute(select(*(c for c in table.c if not c.name.startswith("_silver_"))).order_by(table.c.visit_id)).mappings()]


@pytest.mark.parametrize("mode", ["append", "upsert", "snapshot"])
def test_normal_modes_repeat_and_populated_init(silver, mode):
    owner, runtime, role = silver
    config = spec(load_mode=mode)
    assert {k: v for k, v in register(owner, config, runtime_role=role).items() if k in ("created", "same")} == \
        {"created": True, "same": False}
    assert {k: v for k, v in register(owner, config, runtime_role=role).items() if k in ("created", "same")} == \
        {"created": False, "same": True}
    sink = DatabaseSink(runtime)
    first = land(sink, config["table"], rows())
    assert (first["inserted"], first["changed"], first["deleted"]) == (2, 0, 0)
    before = stored(runtime, config)
    again = land(sink, config["table"], rows())
    assert (again["inserted"], again["changed"], again["deleted"]) == (0, 0, 0)
    assert stored(runtime, config) == before
    changed = [{**r, "amount": "4"} if r["visit_id"] == 1 else r for r in rows()]
    if mode == "append":
        with pytest.raises(Blocked, match="append only"): land(sink, config["table"], changed)
        assert stored(runtime, config) == before
    else:
        result = land(sink, config["table"], changed)
        assert (result["inserted"], result["changed"]) == (0, 1)
        after = stored(runtime, config)
        assert str(after[0]["amount"]) == "4.00" and after[1] == before[1]
        assert after[0]["loaded_at"] >= before[0]["loaded_at"]
    if mode == "snapshot":
        assert land(sink, config["table"], changed[:1])["deleted"] == 1
        assert [row["visit_id"] for row in stored(runtime, config)] == [1]
        with pytest.raises(Blocked, match="empty delivery"): land(sink, config["table"], [])
    assert init(owner, runtime_role=role, existing_only=True)
    assert land(sink, config["table"], changed[:1] if mode == "snapshot" else rows())["inserted"] == 0


def by_member(**values):
    """A table keyed by member and visit: each member's rows are one partition of its key."""
    config = spec(key=["member_id", "visit_id"], **values)
    next(c for c in config["columns"] if c["name"] == "member_id")["nullable"] = False
    return config


def test_a_snapshot_delivered_within_partitions_replaces_only_their_rows(silver):
    owner, runtime, role = silver
    config = by_member(load_mode="snapshot")
    register(owner, config, runtime_role=role)
    sink, table = DatabaseSink(runtime), config["table"]
    third = {"visit_id": 3, "member_id": "invented-a", "amount": "2.00", "visited_on": "2026-10-02", "tags": None}
    land(sink, table, rows() + [third])
    # invented-a's rows are what this delivery holds: visit 1 changed, visit 3 gone; invented-b's row stays.
    changed = {**rows()[0], "amount": "4"}
    result = land(sink, table, [changed], within={"member_id": ["invented-a"]})
    assert (result["inserted"], result["changed"], result["deleted"]) == (0, 1, 1)
    assert [(r["visit_id"], str(r["amount"]) if r["amount"] is not None else None) for r in stored(runtime, config)] == [
        (1, "4.00"), (2, None)]
    # A partition named with no row delivered is emptied, and only it.
    assert land(sink, table, [], within={"member_id": ["invented-b"]})["deleted"] == 1
    assert [r["visit_id"] for r in stored(runtime, config)] == [1]
    # A row outside the named partitions is refused, and nothing changes.
    with pytest.raises(Blocked, match="outside the partitions"):
        land(sink, table, rows(), within={"member_id": ["invented-a"]})
    assert [r["visit_id"] for r in stored(runtime, config)] == [1]


def test_only_a_snapshot_is_delivered_within_partitions_of_one_of_its_key_columns(silver):
    owner, runtime, role = silver
    upserted, snapshot, unkeyed = by_member(load_mode="upsert"), by_member(load_mode="snapshot"), spec(load_mode="snapshot")
    for config in (upserted, snapshot, unkeyed):
        register(owner, config, runtime_role=role)
    sink = DatabaseSink(runtime)
    with pytest.raises(Blocked, match="only a snapshot"):
        land(sink, upserted["table"], rows(), within={"member_id": ["invented-a"]})
    # A column outside the key would let a delivered row move another partition's row into this one.
    with pytest.raises(Blocked, match="one of its key columns"):
        land(sink, unkeyed["table"], rows(), within={"member_id": ["invented-a"]})
    for wrong in ({"member": ["invented-a"]}, {"member_id": ["invented-a"], "visit_id": [1]}):
        with pytest.raises(Blocked, match="one of its key columns"):
            land(sink, snapshot["table"], rows(), within=wrong)
    for wrong in ([], ["invented-a", None]):
        with pytest.raises(Blocked, match="names each partition"):
            land(sink, snapshot["table"], rows(), within={"member_id": wrong})
    # A value is its partition whatever its Python type: visit 2 given as text is visit 2.
    result = land(sink, snapshot["table"], rows())
    assert land(sink, snapshot["table"], rows()[1:], within={"visit_id": ["2"]})["deleted"] == 0 == result["deleted"]


@pytest.mark.parametrize("bad,pattern", [("type", "not its column's type"), ("null", "is empty"),
                                        ("duplicate", "key more than once|append only"), ("nested", "not a nested value")])
def test_bad_delivery_is_atomic(silver, bad, pattern):
    owner, runtime, role = silver
    config = spec()
    register(owner, config, runtime_role=role)
    delivery = rows()
    if bad == "type": delivery[1]["visited_on"] = "not-a-date"
    if bad == "null": delivery[1]["visit_id"] = None
    if bad == "duplicate": delivery[1]["visit_id"] = 1
    if bad == "nested": delivery[1]["amount"] = {"unexpected": 1}
    with pytest.raises(Blocked, match=pattern): land(DatabaseSink(runtime), config["table"], delivery)
    assert stored(runtime, config) == []


def test_context_rights_and_changed_registration(silver):
    owner, runtime, role = silver
    config = spec()
    register(owner, config, runtime_role=role)
    with pytest.raises(Blocked, match="registered as a new table"):
        register(owner, {**config, "partition": []}, runtime_role=role)
    with pytest.raises(Blocked, match="Separate schema owner"):
        register(runtime, config, runtime_role=role)
    context = TableContext(runtime).table(config["table"])
    assert context["key"] == ["visit_id"] and context["load_mode"] == "append"
    assert TableContext(runtime).table(None)[0]["table_name"] == config["table"]
    with runtime.connect() as conn:
        assert conn.exec_driver_sql(context["next_step"]).all() == []
    target = "config.table_spec" if runtime.dialect.name == "postgresql" else "table_spec"
    with pytest.raises(DBAPIError):
        with runtime.begin() as conn: conn.execute(text("DELETE FROM " + target))


def test_a_spec_changed_only_in_links_or_wording_keeps_its_table_and_a_changed_shape_is_refused(silver):
    """Operator, 2026-11-28: "Compare table shape (Recommended)": links and words build no table, so a spec changed only
    there, and a changed load mode, rewrite the recorded spec and its landed rows stay; a column, key, partition or check change is refused."""
    owner, runtime, role = silver
    first = a_spec(table="relinked_" + uuid4().hex[:10])
    register(owner, first, runtime_role=role)
    sink = DatabaseSink(runtime)
    land(sink, first["table"], rows())
    link = {"columns": ["member_id"], "kinds": ["person", "company"], "identifier": "invented-id", "source_key": "member_id"}
    relinked = {**first, "links": [link], "why": "Invented wording, changed",
                "columns": [{**c, "definition": "Invented, reworded."} for c in first["columns"]]}
    recorded = register(owner, relinked, runtime_role=role)
    assert (recorded["created"], recorded["same"]) == (False, False)   # recorded over the held spec, not unchanged
    assert TableContext(runtime).table(first["table"])["links"][0]["identifier"] == "invented-id"
    assert land(sink, first["table"], rows())["inserted"] == 0   # the same table, its rows kept, under the new spec
    assert len(stored(runtime, first)) == 2
    other = "snapshot" if relinked["load_mode"] != "snapshot" else "upsert"
    recorded = register(owner, {**relinked, "load_mode": other}, runtime_role=role)
    assert (recorded["created"], recorded["same"]) == (False, False)
    assert TableContext(runtime).table(first["table"])["load_mode"] == other
    assert len(stored(runtime, first)) == 2
    relinked = {**relinked, "load_mode": other}
    check = {"id": "allowed", "check": "in_set", "column": "member_id", "values": ["invented-a"], "on_fail": "flag",
             "why": "Invented quality policy"}
    for shape in ({"partition": []}, {"key": ["visit_id", "visited_on"],   # a key column is never empty, so the key change also makes visited_on required
                   "columns": [{**c, "nullable": False} if c["name"] == "visited_on" else c for c in first["columns"]]},
                  {"columns": [{**c, "type": "VARCHAR"} if c["name"] == "amount" else c for c in first["columns"]]},
                  {"columns": [{**c, "nullable": False} if c["name"] == "amount" else c for c in first["columns"]]}):
        with pytest.raises(Blocked, match="registered as a new table"):
            register(owner, {**relinked, **shape}, runtime_role=role)


def test_a_changed_dq_check_is_recorded_over_the_held_spec_and_adds_no_column(silver):
    """DQ checks build no table: a spec changed only in its checks is recorded over the held spec, and no column is added;
    a changed column is still refused."""
    owner, runtime, role = silver
    first = a_spec(table="checked_" + uuid4().hex[:10])
    register(owner, first, runtime_role=role)
    sink = DatabaseSink(runtime)
    land(sink, first["table"], rows())
    check = {"id": "allowed", "check": "in_set", "column": "member_id", "values": ["invented-a"], "on_fail": "flag",
             "why": "Invented quality policy"}
    checked = {**first, "dq_checks": [check]}
    recorded = register(owner, checked, runtime_role=role)
    assert (recorded["created"], recorded["same"]) == (False, False)
    again = land(sink, first["table"], rows())
    assert (again["inserted"], again["changed"]) == (0, 0)
    assert again["quality"]["checks"]["allowed"]["rows_failed"] == 1   # the same rows, delivered again, are checked
    assert "quality" not in stored(runtime, checked)[0]
    other = {**checked, "dq_checks": [{**check, "id": "allowed_b", "values": ["invented-b"]}]}
    assert register(owner, other, runtime_role=role)["same"] is False
    with pytest.raises(Blocked, match="registered as a new table"):
        register(owner, {**other, "columns": [{**c, "type": "VARCHAR"} if c["name"] == "amount" else c
                                              for c in first["columns"]]}, runtime_role=role)


def test_a_table_that_already_holds_a_quality_column_keeps_landing_and_never_writes_it(silver):
    """A table made before DQ checks added no column keeps its column: inserts, repeats and changes leave it unset."""
    from sqlalchemy import JSON, Column
    from sqlalchemy.schema import CreateColumn
    owner, runtime, role = silver
    config = spec(load_mode="upsert", dq_checks=[{"id": "allowed", "check": "in_set", "column": "member_id",
                                               "values": ["invented-a"], "on_fail": "flag", "why": "Invented quality policy"}])
    register(owner, config, runtime_role=role)
    table = data_table(config, owner.dialect.name)
    with owner.begin() as conn:
        conn.execute(text(f"ALTER TABLE {conn.dialect.identifier_preparer.format_table(table)} ADD COLUMN "
                          + str(CreateColumn(Column("quality", JSON)).compile(dialect=conn.dialect))))
    sink = DatabaseSink(runtime)
    first = land(sink, config["table"], rows())
    assert (first["inserted"], first["quality"]["rows_flagged"]) == (2, 1)   # the flagged row landed
    again = land(sink, config["table"], rows())
    assert (again["inserted"], again["changed"]) == (0, 0)
    changed = [{**r, "amount": "4"} if r["visit_id"] == 1 else r for r in rows()]
    assert land(sink, config["table"], changed)["changed"] == 1
    with runtime.connect() as conn:
        assert conn.scalar(text(f"SELECT count(*) FROM {conn.dialect.identifier_preparer.format_table(table)} "
                                "WHERE quality IS NOT NULL")) == 0


def test_quality_and_configured_master_links(silver):
    owner, runtime, role = silver
    link = {"columns": ["member_id"], "kinds": ["invented-kind"], "source_code": "invented-source",
            "source_key": "member_id"}
    config = a_spec(table="linked_" + uuid4().hex[:10], links=[link], dq_checks=[{
        "id": "allowed", "check": "in_set", "column": "member_id", "values": ["invented-a"],
        "on_fail": "flag", "why": "Invented quality policy"}])
    register(owner, config, runtime_role=role)
    sink = DatabaseSink(runtime)
    first = land(sink, config["table"], rows())
    assert first["quality"]["rows_flagged"] == 1
    before = stored(runtime, config)
    assert [r["member_id"] for r in before] == ["invented-a", "invented-b"]   # the flagged row landed, with no column of its own
    assert "quality" not in before[0]
    assert first["quality"]["checks"]["allowed"]["rows_failed"] == 1
    assert "linked_id" not in before[0]  # a master is found by a join, never a written id


def test_exact_types_and_structural_json_replay(silver):
    from datetime import date, time, timedelta, timezone
    from decimal import Decimal
    owner, runtime, role = silver
    types = {"visit_id": "BIGINT", "wide": "HUGEINT", "unsigned": "UBIGINT", "money": "DECIMAL(30,8)",
             "instant": "TIMESTAMP WITH TIME ZONE", "local_time": "TIME", "local_stamp": "TIMESTAMP",
             "day": "DATE", "duration": "INTERVAL", "document": "JSON", "binary": "BLOB",
             "identity": "UUID", "flag": "BOOLEAN", "floating": "DOUBLE", "words": "VARCHAR"}
    config = spec(columns=[{"name": name, "type": logical, "nullable": name != "visit_id"}
                           for name, logical in types.items()], partition=[],
                  time={"as_of": None, "as_at": "loaded_at", "event_time": None})
    register(owner, config, runtime_role=role)
    delivered = {"visit_id": 1, "wide": 10**38, "unsigned": 2**64-1, "money": "12345678901234567890.12345678",
        "instant": datetime(2026, 10, 1, 1, 2, 3, 456789, tzinfo=timezone(timedelta(hours=5, minutes=30))),
        "local_time": time(1, 2, 3, 456789), "local_stamp": datetime(2026, 10, 1, 1, 2, 3, 456789),
        "day": date(2026, 10, 1), "duration": timedelta(days=-2, microseconds=123456),
        "document": {"large": 10**60, "nested": [None, "Ω 😀"], "other": True},
        "binary": b"\x00\xff", "identity": "12345678-1234-5678-1234-567812345678", "flag": True,
        "floating": 1.25, "words": "Ω 😀 \t\n"}
    sink = DatabaseSink(runtime)
    assert land(sink, config["table"], [delivered])["inserted"] == 1
    with runtime.connect() as conn:
        table = data_table(config, runtime.dialect.name)
        result = dict(conn.execute(select(*(c for c in table.c if not c.name.startswith("_silver_")))).mappings().one())
    for key in delivered:
        expected = Decimal(delivered[key]) if key == "money" else delivered[key]
        assert result[key] == expected, key
    again = {**delivered, "document": dict(reversed(list(delivered["document"].items())))}
    assert land(sink, config["table"], [again])["changed"] == 0


def test_long_exact_text_keys_do_not_alias(silver):
    owner, runtime, role = silver
    config = spec(columns=[{"name": "visit_id", "type": "VARCHAR", "nullable": False},
                           {"name": "member_id", "type": "VARCHAR", "nullable": True},
                           ], partition=[],
                  time={"as_of": None, "as_at": "loaded_at", "event_time": None})
    register(owner, config, runtime_role=role)
    keys = ["prefix" * 1000 + suffix for suffix in ("a", "b", "A", "a ")]
    sink = DatabaseSink(runtime)
    values = [{"visit_id": key, "member_id": key} for key in keys]
    assert land(sink, config["table"], values)["inserted"] == 4
    assert land(sink, config["table"], values)["changed"] == 0
    assert {r["member_id"] for r in stored(runtime, config)} == set(keys)


def test_concurrent_deliveries_serialize_and_replay(silver):
    owner, runtime, role = silver
    config = spec(load_mode="upsert")
    register(owner, config, runtime_role=role)
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(land, DatabaseSink(runtime), config["table"], rows()) for _ in range(2)]
        results = [job.result(timeout=20) for job in jobs]
    assert sorted(r["inserted"] for r in results) == [0, 2]
    assert all(r["changed"] == 0 for r in results)
    assert len(stored(runtime, config)) == 2


def test_structurally_equal_json_numbers_do_not_change_append_rows(silver):
    owner, runtime, role = silver
    config = spec()
    register(owner, config, runtime_role=role)
    sink = DatabaseSink(runtime)
    first = [{**r, "tags": {"x": 1, "zero": 0}} for r in rows()]
    second = [{**r, "tags": {"zero": -0.0, "x": 1.0}} for r in rows()]
    land(sink, config["table"], first)
    assert land(sink, config["table"], second)["changed"] == 0


def test_binary_keys_land_and_repeat_exactly(silver):
    owner, runtime, role = silver
    config = spec(columns=[{"name": "visit_id", "type": "BLOB", "nullable": False}], partition=[],
                  time={"as_of": None, "as_at": "loaded_at", "event_time": None})
    register(owner, config, runtime_role=role)
    values = [{"visit_id": b"\x00\xff"}, {"visit_id": b"\x00\x00"}]
    sink = DatabaseSink(runtime)
    assert land(sink, config["table"], values)["inserted"] == 2
    assert land(sink, config["table"], values)["inserted"] == 0


def test_out_of_range_delivery_never_commits(silver):
    owner, runtime, role = silver
    config = spec()
    register(owner, config, runtime_role=role)
    bad = rows()
    bad[1]["visit_id"] = 2**63
    with pytest.raises(Blocked, match="not its column's type"):
        land(DatabaseSink(runtime), config["table"], bad)
    assert stored(runtime, config) == []


def test_normal_cli_reads_configured_connection(silver, tmp_path, monkeypatch, capsys):
    import json
    from bezalel.cli import main
    owner, runtime, role = silver
    config = spec()
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(config))
    delivered = tmp_path / "rows.jsonl"
    delivered.write_text("\n".join(json.dumps(row) for row in rows()))
    monkeypatch.setenv("DATA_URL", duty_url(owner, "silver"))
    assert main(["silver", "register", str(path), "--runtime-role", role]) == 0
    assert json.loads(capsys.readouterr().out)["created"]
    monkeypatch.setenv("DATA_URL", duty_url(runtime, "silver"))  # the loader file, from here on
    assert main(["silver", "land", config["table"], str(delivered)]) == 0
    assert json.loads(capsys.readouterr().out)["inserted"] == 2
    assert main(["silver", "describe", config["table"]]) == 0
    assert json.loads(capsys.readouterr().out)["key"] == ["visit_id"]


def test_key_lookup_uses_destination_unique_index(silver):
    import json
    from sqlalchemy import LargeBinary, cast, func, literal
    owner, runtime, role = silver
    config = spec()
    register(owner, config, runtime_role=role)
    land(DatabaseSink(runtime), config["table"], rows())
    table = data_table(config, runtime.dialect.name)
    query = select(table.c.visit_id).where(table.c.visit_id == 1)
    with owner.begin() as conn:
        if conn.dialect.name == "mysql":
            query = query.where(table.c._silver_key == func.sha2(cast(func.json_array(literal(1)), LargeBinary), 256))
        else:
            conn.execute(text("SET LOCAL enable_seqscan=off"))
        sql = str(query.compile(dialect=conn.dialect, compile_kwargs={"literal_binds": True}))
        if conn.dialect.name == "mysql":
            plan = conn.execute(text("EXPLAIN " + sql)).mappings().one()
            assert plan["key"] == "silver_key" and plan["type"] in {"const", "ref"}
        else:
            plan = conn.scalar(text("EXPLAIN (FORMAT JSON) " + sql))
            assert "Index" in json.dumps(plan)


def test_structural_json_keys_and_signed_zero_are_unique(silver):
    owner, runtime, role = silver
    for logical, first, same in [("JSON", {"x": 1}, {"x": 1.0}), ("DOUBLE", -0.0, 0.0)]:
        config = spec(columns=[{"name": "visit_id", "type": logical, "nullable": False}], partition=[],
                      time={"as_of": None, "as_at": "loaded_at", "event_time": None})
        register(owner, config, runtime_role=role)
        sink = DatabaseSink(runtime)
        assert land(sink, config["table"], [{"visit_id": first}])["inserted"] == 1
        assert land(sink, config["table"], [{"visit_id": same}])["inserted"] == 0
        if runtime.dialect.name == "postgresql":  # a repeated key is the source extract's to refuse; equal rows change nothing
            again = land(sink, config["table"], [{"visit_id": first}, {"visit_id": same}])
            assert (again["inserted"], again["changed"]) == (0, 0)
            continue
        with pytest.raises(Blocked, match="key more than once"):
            land(sink, config["table"], [{"visit_id": first}, {"visit_id": same}])


def test_raw_json_decimal_transport_does_not_pass_through_float(silver):
    import json
    from decimal import Decimal
    from sqlalchemy import Text, cast
    owner, runtime, role = silver
    config = spec()
    register(owner, config, runtime_role=role)
    raw = '{"large":9007199254740993.0,"fraction":0.123456789012345678901234567890123,"tiny":1e-600}'
    sink = DatabaseSink(runtime)
    delivered = [{**row, "tags": raw} for row in rows()]
    assert land(sink, config["table"], delivered)["inserted"] == 2
    with runtime.connect() as conn:
        table = data_table(config, runtime.dialect.name)
        found = conn.scalar(select(cast(table.c.tags, Text)).where(table.c.visit_id == 1))
    assert json.loads(found, parse_float=Decimal) == json.loads(raw, parse_float=Decimal)
    assert land(sink, config["table"], delivered)["changed"] == 0


def test_text_transport_is_identical_for_native_scalar_inputs(silver):
    from datetime import date
    from decimal import Decimal
    owner, runtime, role = silver
    config = spec(columns=[{"name": "visit_id", "type": "BIGINT", "nullable": False},
                           {"name": "words", "type": "VARCHAR", "nullable": True}], partition=[],
                  time={"as_of": None, "as_at": "loaded_at", "event_time": None})
    register(owner, config, runtime_role=role)
    inputs = [True, False, b"\x00\xff", date(2026, 10, 1), datetime(2026, 10, 1, 1, 2), Decimal("1.50"), 1.25]
    values = [{"visit_id": n, "words": value} for n, value in enumerate(inputs)]
    sink = DatabaseSink(runtime)
    assert land(sink, config["table"], values)["inserted"] == 7
    assert [row["words"] for row in stored(runtime, config)] == ["true", "false", "\\x00ff", "2026-10-01",
                                                               "2026-10-01T01:02:00", "1.50", "1.25"]
    assert land(sink, config["table"], values)["changed"] == 0


def test_configured_partition_index_exists_and_is_used(silver):
    from sqlalchemy import inspect
    owner, runtime, role = silver
    config = spec(partition=["visited_on", "visit_id"])
    register(owner, config, runtime_role=role)
    values = [{"visit_id": n, "visited_on": "2026-09-01"} for n in range(1000)]
    values.append({"visit_id": 1000, "visited_on": "2026-10-01"})
    assert land(DatabaseSink(runtime), config["table"], values)["inserted"] == 1001
    schema = "silver" if owner.dialect.name == "postgresql" else None
    with owner.begin() as conn:
        indexes = inspect(conn).get_indexes(config["table"], schema=schema)
        chosen = [i for i in indexes if i["column_names"] == config["partition"]]
        assert len(chosen) == 1
        table = data_table(config, owner.dialect.name)
        query = select(table.c.visit_id).where(table.c.visited_on == "2026-10-01")
        sql = str(query.compile(dialect=conn.dialect, compile_kwargs={"literal_binds": True}))
        if conn.dialect.name == "postgresql":
            conn.execute(text("SET LOCAL enable_seqscan=off"))
            plan = conn.scalar(text("EXPLAIN (FORMAT JSON) " + sql))
            import json
            assert chosen[0]["name"] in json.dumps(plan)
        else:
            conn.exec_driver_sql("ANALYZE TABLE " + conn.dialect.identifier_preparer.format_table(table)).all()
            plan = conn.execute(text("EXPLAIN " + sql)).mappings().one()
            assert plan["key"] == chosen[0]["name"] and plan["type"] in {"const", "ref", "range"}
    assert not register(owner, config, runtime_role=role)["created"]


def test_json_file_and_nested_decimals_keep_exact_digits(silver, tmp_path):
    from decimal import Decimal
    from bezalel.silver_writer.rows import records
    owner, runtime, role = silver
    config = spec(columns=[{"name": "visit_id", "type": "BIGINT", "nullable": False},
                           {"name": "amount", "type": "DECIMAL(30,8)", "nullable": True},
                           {"name": "tags", "type": "JSON", "nullable": True}], partition=[],
                  time={"as_of": None, "as_at": "loaded_at", "event_time": None})
    register(owner, config, runtime_role=role)
    path = tmp_path / "exact.jsonl"
    path.write_text('{"visit_id": 1, "amount": 12345678901234567890.12345678, '
                    '"tags": {"fraction": 0.123456789012345678901234567890123, "tiny": 1e-600}}\n')
    sink = DatabaseSink(runtime)
    assert land(sink, config["table"], records(path))["inserted"] == 1
    result = stored(runtime, config)[0]
    assert result["amount"] == Decimal("12345678901234567890.12345678")
    assert result["tags"] == {"fraction": Decimal("0.123456789012345678901234567890123"),
                               "tiny": Decimal("1e-600")}
    assert land(sink, config["table"], records(path))["changed"] == 0


def test_text_partition_index_keeps_original_values(silver):
    from sqlalchemy import inspect
    owner, runtime, role = silver
    config = spec(partition=["member_id"])
    register(owner, config, runtime_role=role)
    values = [{"visit_id": n, "member_id": "x" * 2000 + end} for n, end in enumerate(["a", "A", "a "])]
    sink = DatabaseSink(runtime)
    assert land(sink, config["table"], values)["inserted"] == 3
    assert [r["member_id"] for r in stored(runtime, config)] == [r["member_id"] for r in values]
    with owner.connect() as conn:
        indexes = inspect(conn).get_indexes(config["table"], schema="silver" if conn.dialect.name == "postgresql" else None)
        assert any(i["column_names"] == ["member_id"] for i in indexes)
    assert land(sink, config["table"], values)["changed"] == 0


def test_decimal_scale_refusal_is_independent_of_python_context(silver):
    from decimal import localcontext
    owner, runtime, role = silver
    config = spec(columns=[{"name": "visit_id", "type": "BIGINT", "nullable": False},
                           {"name": "amount", "type": "DECIMAL(30,8)", "nullable": True}], partition=[],
                  time={"as_of": None, "as_at": "loaded_at", "event_time": None})
    register(owner, config, runtime_role=role)
    with localcontext() as context:
        context.prec = 4
        with pytest.raises(Blocked):
            land(DatabaseSink(runtime), config["table"], [{"visit_id": 1, "amount": "12345678901234567890.123456789"}])
    assert stored(runtime, config) == []


def test_elapsed_interval_text_and_precision_replay(silver):
    from datetime import timedelta
    owner, runtime, role = silver
    config = spec(columns=[{"name": "visit_id", "type": "BIGINT", "nullable": False},
                           {"name": "duration", "type": "INTERVAL", "nullable": True}], partition=[],
                  time={"as_of": None, "as_at": "loaded_at", "event_time": None})
    register(owner, config, runtime_role=role)
    sink = DatabaseSink(runtime)
    delivered = [{"visit_id": 1, "duration": "2 days 01:02:03.123456"},
                 {"visit_id": 2, "duration": "-2 days +01:02:03.123456"},
                 {"visit_id": 3, "duration": "-00:00:00.000001"}]
    assert land(sink, config["table"], delivered)["inserted"] == 3
    results = stored(runtime, config)
    assert [r["duration"] for r in results] == [timedelta(days=2, hours=1, minutes=2, seconds=3, microseconds=123456),
        timedelta(days=-2, hours=1, minutes=2, seconds=3, microseconds=123456), timedelta(microseconds=-1)]
    assert land(sink, config["table"], delivered)["changed"] == 0
    with pytest.raises(Blocked):
        land(sink, config["table"], [{"visit_id": 4, "duration": "00:00:00.0000001"}])
    assert stored(runtime, config) == results
