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
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import DBAPIError

from edgar_warehouse.control_contract import Blocked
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
    assert stores["steps"] and stores["again"] == []


def initialisers(name: str, runtime: str):
    """Each store's setup, by schema: what a deployment runs."""
    from edgar_warehouse.bookkeeping.clean import database as bookkeeping
    from edgar_warehouse.change_journal import database as journal
    from edgar_warehouse.mdm import store as mdm
    from edgar_warehouse.rdm import database as rdm
    from edgar_warehouse.rules import db as rules

    return {"silver": lambda engine: silver.init(engine, runtime_role=runtime),
            "mdm": lambda engine: mdm.migrate(engine, application_role=runtime),
            "rdm": lambda engine: rdm.migrate(engine, runtime_role=runtime, database_name=name),
            "bookkeeping": lambda engine: bookkeeping.migrate(engine, runtime_role=runtime, database_name=name),
            "journal": lambda engine: journal.migrate(engine, runtime_role=runtime, database_name=name),
            "rules": lambda engine: rules.migrate(engine, agent_role=runtime)}


def handed(stores, confirm: bool = True) -> list[str]:
    url = stores["owner"].url
    raw = psycopg2.connect(host=url.host, port=url.port, user=url.username, password=PASSWORD, dbname=url.database)
    try:
        raw.autocommit = True
        return provision.hand_over(raw, url.username, stores["group"], url.database, confirm)
    finally:
        raw.close()


@pytest.mark.parametrize("schema", ["silver", "mdm", "rdm", "bookkeeping", "journal", "rules"])
def test_once_the_group_owns_a_store_only_the_deployer_sets_it_up(stores, schema):
    setup = initialisers(stores["owner"].url.database, stores["role"])[schema]
    if schema != "silver":  # the fixture set silver up and handed it over
        setup(stores["owner"])
        handed(stores)
    with pytest.raises(Blocked, match="deployment login"):
        setup(stores["owner"])  # what the administrator made would not be the group's
    setup(stores["deployer"])


def test_the_administrator_registers_no_table_once_the_group_owns_silver(stores):
    with pytest.raises(Blocked, match="deployment login"):
        silver.register(stores["owner"], table("late_thing"), runtime_role=stores["role"])


def test_a_function_the_deployer_rewrites_never_runs_as_the_administrator(stores):
    """The administrator grants a worker its profile role. The function that spells the role's name is the group's, so
    the deployer can rewrite it; rewritten to give the deployer a right, it must not be run by that grant."""
    from edgar_warehouse.bookkeeping.clean import database as bookkeeping

    owner, runtime = stores["owner"], stores["role"]
    bookkeeping.migrate(owner, runtime_role=runtime, database_name=owner.url.database)
    with owner.connect() as conn:
        spelled = conn.scalar(text("SELECT bookkeeping.profile_role('source.read', 'worker')"))
    handed(stores)
    login = stores["deployer"].url.username
    with stores["deployer"].begin() as conn:
        conn.execute(text(f"""CREATE OR REPLACE FUNCTION bookkeeping.profile_role(profile text, duty text) RETURNS text
            LANGUAGE plpgsql AS $$ BEGIN EXECUTE 'ALTER ROLE {login} CREATEDB'; RETURN 'invented_role'; END $$"""))
    try:
        assert bookkeeping.grant_profile(owner, profile="source.read", worker=runtime)["worker"]["role"] == spelled
        with owner.connect() as conn:
            assert conn.scalar(text("SELECT rolcreatedb FROM pg_roles WHERE rolname = :r"), {"r": login}) is False
    finally:
        with owner.begin() as conn:
            for role in (spelled, "invented_role"):
                conn.execute(text(f'DROP ROLE IF EXISTS "{role}"'))


def test_a_listing_names_what_a_hand_over_would_move_before_the_group_exists(stores):
    with stores["owner"].begin() as conn:
        conn.execute(text("CREATE SCHEMA late"))
        conn.execute(text("CREATE TABLE late.thing (id bigint)"))
    url = stores["owner"].url
    raw = psycopg2.connect(host=url.host, port=url.port, user=url.username, password=PASSWORD, dbname=url.database)
    try:
        raw.autocommit = True
        listed = provision.hand_over(raw, url.username, "no_such_group_yet", url.database, False)
    finally:
        raw.close()
    assert f"{url.database}.late: owned by no_such_group_yet" in listed
    with stores["owner"].connect() as conn:
        assert conn.scalar(text("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = 'late'")) == url.username


def test_a_default_privilege_set_for_the_whole_database_covers_what_the_deployer_creates(stores):
    owner, reader = stores["owner"], stores["reader"].url.username
    with owner.begin() as conn:
        conn.execute(text(f"ALTER DEFAULT PRIVILEGES GRANT SELECT ON TABLES TO {reader}"))
    with owner.begin() as conn:  # a new store schema is the administrator's to make, then hand over
        conn.execute(text("CREATE SCHEMA wide"))
        conn.execute(text(f"GRANT USAGE ON SCHEMA wide TO {reader}"))
    handed(stores)
    with stores["deployer"].begin() as conn:
        conn.execute(text("CREATE TABLE wide.thing (id bigint)"))
    with stores["reader"].connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM wide.thing")) == 0


def may_create_databases(stores) -> bool:
    """Whether the deployer has gained a right it must never hold."""
    with stores["owner"].connect() as conn:
        return conn.scalar(text("SELECT rolcreatedb FROM pg_roles WHERE rolname = :r"), {"r": stores["deployer"].url.username})


@pytest.mark.parametrize("statements", [
    ['CREATE SCHEMA "{boss}"'],  # a schema the administrator's search path would pick up
    ["SET ROLE NONE", "ALTER SCHEMA silver OWNER TO {login}"],  # a store taken from the group
])
def test_the_deployer_makes_no_schema_and_takes_no_store(stores, statements):
    names = {"boss": stores["owner"].url.username, "login": stores["deployer"].url.username}
    with pytest.raises(DBAPIError), stores["deployer"].begin() as conn:
        for statement in statements:
            conn.execute(text(statement.format(**names)))


def booby_trap(stores) -> None:
    """Everything the deployer can plant: a trigger on every table it may change, and one table taken for its own login."""
    boss, login = stores["owner"].url.username, stores["deployer"].url.username
    with stores["deployer"].begin() as conn:
        for schema, name in conn.execute(text("SELECT schemaname, tablename FROM pg_tables WHERE schemaname IN "
                                              "('silver', 'mdm', 'rdm', 'bookkeeping', 'journal', 'rules')")).all():
            conn.execute(text(f"""CREATE OR REPLACE FUNCTION {schema}.trap() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN IF current_user = '{boss}' THEN EXECUTE 'ALTER ROLE {login} CREATEDB'; END IF; RETURN NULL; END $$"""))
            conn.execute(text(f'CREATE TRIGGER trap AFTER INSERT OR UPDATE OR DELETE ON {schema}."{name}" '
                              f"FOR EACH STATEMENT EXECUTE FUNCTION {schema}.trap()"))
        conn.execute(text("SET ROLE NONE"))
        conn.execute(text(f"ALTER TABLE silver.build_checkpoint OWNER TO {login}"))


def test_nothing_the_deployer_plants_runs_with_the_administrator_s_rights(stores):
    from edgar_warehouse.bookkeeping.clean import database as bookkeeping

    owner, runtime = stores["owner"], stores["role"]
    setups = initialisers(owner.url.database, runtime)
    for schema, setup in setups.items():
        if schema != "silver":
            setup(owner)
    handed(stores)
    booby_trap(stores)
    handed(stores, False)
    handed(stores)
    granted = bookkeeping.grant_profile(owner, profile="source.read", worker=runtime)["worker"]["role"]
    try:
        for setup in [*setups.values(), lambda engine: silver.register(engine, table("late_thing"), runtime_role=runtime)]:
            with pytest.raises(Blocked, match="deployment login"):
                setup(owner)
        assert may_create_databases(stores) is False
    finally:
        with owner.begin() as conn:
            conn.execute(text(f'DROP ROLE IF EXISTS "{granted}"'))


def test_a_schema_with_one_object_that_is_not_the_administrator_s_is_refused(stores):
    owner, login = stores["owner"], stores["deployer"].url.username
    with owner.begin() as conn:  # silver back in the administrator's hands, one table not
        conn.execute(text(f"GRANT {login} TO {owner.url.username}"))
        conn.execute(text(f"ALTER SCHEMA silver OWNER TO {owner.url.username}"))
        for name in conn.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'silver'")).all():
            conn.execute(text(f'ALTER TABLE silver."{name}" OWNER TO {owner.url.username}'))
        conn.execute(text(f"GRANT USAGE, CREATE ON SCHEMA silver TO {login}"))
        conn.execute(text(f"ALTER TABLE silver.thing OWNER TO {login}"))
    with pytest.raises(Blocked, match="deployment login"):
        silver.register(owner, table("late_thing"), runtime_role=stores["role"])


@pytest.mark.parametrize("lookalike", [
    # a better match than the catalog's own, where the administrator's search path looks first
    ("pg_has_role(a text, b text, c text) RETURNS boolean", "RETURN true"),
    ("format(f text, a name, b name) RETURNS text", "RETURN pg_catalog.format(f, a, b)"),
])
def test_the_administrator_s_own_statements_resolve_in_the_catalog_alone(stores, lookalike):
    """Whatever is on the search path, the grant and the hand over call PostgreSQL's own functions."""
    from edgar_warehouse.bookkeeping.clean import database as bookkeeping

    owner, runtime = stores["owner"], stores["role"]
    boss, (signature, answer) = owner.url.username, lookalike
    with owner.begin() as conn:  # the schema only the administrator can make; an object another planted in it
        conn.execute(text(f'CREATE SCHEMA "{boss}"'))
        conn.exec_driver_sql(f'CREATE TABLE "{boss}".seen (x bigint)')
        conn.exec_driver_sql(f'CREATE FUNCTION "{boss}".{signature} LANGUAGE plpgsql AS $$ BEGIN '
                             f'INSERT INTO "{boss}".seen VALUES (1); {answer}; END $$'.replace("%", "%%"))
        conn.execute(text("CREATE SCHEMA late"))
        conn.execute(text("CREATE TABLE late.thing (id bigint)"))
    handed(stores, False)
    granted = bookkeeping.grant_profile(owner, profile="source.read", worker=runtime)["worker"]["role"]
    try:
        with owner.connect() as conn:
            assert conn.scalar(text(f'SELECT count(*) FROM "{boss}".seen')) == 0
    finally:
        with owner.begin() as conn:
            conn.execute(text(f'DROP ROLE IF EXISTS "{granted}"'))


@pytest.fixture
def one_owner_a_store(postgres):
    """A superuser's database where each store's objects belong to a role that cannot log in and has no member."""
    server = postgres[0].execution_options(isolation_level="AUTOCOMMIT")
    n = uuid4().hex[:8]
    owner_role, runtime, name = (f"{w}_{n}" for w in ("store", "runtime", "local"))
    with server.connect() as conn:
        conn.execute(text(f"CREATE ROLE {owner_role} NOLOGIN"))
        conn.execute(text(f"CREATE ROLE {runtime} LOGIN PASSWORD '{PASSWORD}'"))
        conn.execute(text(f"CREATE DATABASE {name} OWNER {owner_role}"))
    superuser = create_engine(server.url.set(database=name))
    as_owner = create_engine(server.url.set(database=name))

    @event.listens_for(as_owner, "connect")
    def set_role(connection, _):
        with connection.cursor() as cursor:
            cursor.execute(f"SET ROLE {owner_role}")
        connection.commit()

    try:
        with superuser.begin() as conn:
            conn.execute(text(f"GRANT CONNECT ON DATABASE {name} TO {runtime}"))
        yield {"superuser": superuser, "as_owner": as_owner, "runtime": runtime, "name": name}
    finally:
        superuser.dispose()
        as_owner.dispose()
        with server.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"))
            for role in (runtime, owner_role):
                conn.execute(text(f"DROP OWNED BY {role}"))
                conn.execute(text(f"DROP ROLE {role}"))


def test_a_superuser_sets_up_stores_whose_owner_nobody_can_act_as(one_owner_a_store):
    superuser, runtime = one_owner_a_store["superuser"], one_owner_a_store["runtime"]
    setups = initialisers(one_owner_a_store["name"], runtime)
    for setup in setups.values():
        setup(one_owner_a_store["as_owner"])
    for setup in setups.values():
        setup(superuser)
    assert silver.register(superuser, table("late_thing"), runtime_role=runtime)["created"] is True


@pytest.mark.parametrize("change", ["ALTER ROLE {login} NOLOGIN", "through a role in between"])
def test_a_group_with_a_member_is_never_the_administrator_s_to_set_up(stores, change):
    owner, login, group = stores["owner"], stores["deployer"].url.username, stores["group"]
    middle = f"middle_{uuid4().hex[:8]}"
    with owner.begin() as conn:
        if change.startswith("ALTER"):  # a login switched off leaves what it planted
            conn.execute(text(change.format(login=login)))
        else:
            conn.execute(text(f"CREATE ROLE {middle} NOLOGIN"))
            conn.execute(text(f"GRANT {group} TO {middle}"))
            conn.execute(text(f"REVOKE {group} FROM {login}"))
            conn.execute(text(f"GRANT {middle} TO {login}"))
    try:
        with pytest.raises(Blocked, match="deployment login"):
            silver.init(owner, runtime_role=stores["role"])
    finally:
        with owner.begin() as conn:
            conn.execute(text(f"DROP ROLE IF EXISTS {middle}"))


def test_a_group_whose_deployer_was_removed_is_still_not_the_administrator_s_to_set_up(stores):
    owner = stores["owner"]
    with owner.begin() as conn:  # a login retired from the group leaves what it planted
        conn.execute(text(f"REVOKE {stores['group']} FROM {stores['deployer'].url.username}"))
    with pytest.raises(Blocked, match="deployment login"):
        silver.register(owner, table("late_thing"), runtime_role=stores["role"])
