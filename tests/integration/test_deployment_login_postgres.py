"""The one deployment login: the stores' schemas and objects belong to a group the administrator and the deployer
are both in, so the deployer changes any of them and holds no role or database right. The administrator here is no
superuser, as a hosted instance's is not. Every name is invented."""

from __future__ import annotations

import copy
import importlib.util
from pathlib import Path
from uuid import uuid4

import psycopg2
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from edgar_warehouse.silver_writer import database as silver
from edgar_warehouse.silver_writer.sink import PostgresSink
from edgar_warehouse.silver_writer.writer import land

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("provision_for_deployer",
                                              ROOT / "skills/data-platform/scripts/provision_hosted_store.py")
provision = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(provision)
PASSWORD = "invented-" + uuid4().hex


def table(name: str, definition: str = "An invented thing.") -> dict:
    return {"table": name, "definition": definition, "grain": "one row per thing",
            "columns": [{"name": "thing_key", "type": "VARCHAR", "nullable": False, "definition": "Its key.",
                         "source": "invented", "sensitivity": "none"},
                        {"name": "seen_at", "type": "DATE", "nullable": False, "definition": "When it was seen.", "source": "invented",
                         "sensitivity": "none"}],
            "key": ["thing_key"], "links": [], "time": {"as_of": None, "as_at": "seen_at", "event_time": None},
            "partition": [], "load_mode": "upsert", "why": "Invented.", "holds_no_master": True}


@pytest.fixture
def stores(postgres):
    """A silver database an administrator that is no superuser set up, with a reader that reads every table."""
    server = postgres[0].execution_options(isolation_level="AUTOCOMMIT")
    n = uuid4().hex[:8]
    boss, group, login, reader, runtime, name = (f"{w}_{n}" for w in ("boss", "owners", "deployer", "reader", "runtime", "data"))
    with server.connect() as conn:
        conn.execute(text(f"CREATE ROLE {boss} LOGIN PASSWORD '{PASSWORD}' NOSUPERUSER CREATEDB CREATEROLE"))
    engine = lambda user, database: create_engine(server.url.set(username=user, password=PASSWORD, database=database))
    admin_server = engine(boss, server.url.database).execution_options(isolation_level="AUTOCOMMIT")
    with admin_server.connect() as conn:
        for role in (login, reader, runtime):
            conn.execute(text(f"CREATE ROLE {role} LOGIN PASSWORD '{PASSWORD}' NOSUPERUSER NOCREATEDB NOCREATEROLE"))
        conn.execute(text(f"CREATE DATABASE {name} OWNER {boss}"))
    owner = engine(boss, name)
    engines = [owner, admin_server]
    try:
        with owner.begin() as conn:
            conn.execute(text(f"GRANT CONNECT ON DATABASE {name} TO {login}, {reader}, {runtime}"))
        silver.init(owner, runtime_role=runtime)
        silver.register(owner, table("thing"), runtime_role=runtime)
        raw = psycopg2.connect(host=owner.url.host, port=owner.url.port, user=boss, password=PASSWORD, dbname=name)
        try:
            raw.autocommit = True  # as the script's own connections are
            provision.read_everything(raw, reader, boss, name, True, group=group)
            before = provision.owner_group(raw, boss, login, group, True)
            moved = provision.hand_over(raw, boss, group, name, True)
            again = provision.hand_over(raw, boss, group, name, True)
        finally:
            raw.close()
        own, reading, writing = engine(login, name), engine(reader, name), engine(runtime, name)
        engines += [own, reading, writing]
        yield {"deployer": own, "reader": reading, "runtime": writing, "role": runtime, "group": group, "owner": owner,
               "steps": before + moved, "again": again}
    finally:
        for one in engines:
            one.dispose()
        with server.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"))
            for role in (login, reader, runtime, group, boss):
                if conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname=:r"), {"r": role}):
                    conn.execute(text(f"DROP OWNED BY {role}"))
                    conn.execute(text(f"DROP ROLE {role}"))


def test_the_deployer_changes_a_table_the_administrator_made_and_adds_one(stores):
    own, runtime = stores["deployer"], stores["role"]
    assert silver.register(own, table("thing", "An invented thing, said again."), runtime_role=runtime)["created"] is False
    assert silver.register(own, table("other_thing"), runtime_role=runtime)["created"] is True
    silver.init(own, runtime_role=runtime)  # a later schema file
    land(PostgresSink(stores["runtime"]), "other_thing", [{"thing_key": "a", "seen_at": "2026-01-01"}])
    with stores["reader"].connect() as conn:  # a table the deployer made is read as the administrator's are
        assert conn.scalar(text("SELECT count(*) FROM silver.other_thing")) == 1
    with stores["owner"].connect() as conn:  # whoever deploys, the objects have one owner
        owners = set(conn.scalars(text(
            "SELECT pg_get_userbyid(relowner) FROM pg_class WHERE relnamespace = 'silver'::regnamespace")))
    assert owners == {stores["group"]}


@pytest.mark.parametrize("statement", ["CREATE ROLE invented_role NOLOGIN", "CREATE DATABASE invented_database"])
def test_the_deployer_makes_no_role_and_no_database(stores, statement):
    with pytest.raises(DBAPIError), stores["deployer"].connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text(statement))


def test_a_second_hand_over_moves_nothing(stores):
    assert any("silver" in step for step in stores["steps"])
    assert stores["again"] == []
