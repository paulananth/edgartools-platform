"""The silver schema on PostgreSQL: one repeatable schema file, then one table per
registered spec. The schema owner initializes and registers; the restricted runtime
only reads specs and writes rows into registered tables."""

from __future__ import annotations

import copy
import hashlib
import time
from pathlib import Path

from sqlalchemy import Index, column, func, inspect, select, table, text
from sqlalchemy.exc import SQLAlchemyError

from bezalel.control_contract import Blocked, canonical, digest as spec_digest, sets_up, runs_on

from . import spec as specs
from .tables import CONFIG_SCHEMA, JOURNAL_SCHEMA, silver_schema

SCHEMA = Path(__file__).parent / "schema"
LOCK = 730706  # the advisory lock that serialises init and registering


# A silver type as PostgreSQL spells it: the store-neutral name, but for these three.
POSTGRES = {"double": "double precision", "binary": "bytea", "json": "jsonb"}


def postgres(silver: str) -> str:
    return POSTGRES.get(silver, silver)


def init(engine, *, runtime_role: str, existing_only: bool = False) -> dict:
    """Bring the silver schema to the current schema file (every statement is repeatable), then let the runtime role
    read the registry and nothing else; each registered table grants its own rows."""
    sets_up(engine, "silver")
    runs_on("silver", engine.dialect.name)
    source = (SCHEMA / "schema.sql").read_text()
    with engine.begin() as conn:
        _separate(conn, runtime_role)
        conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": LOCK})
        exists = conn.scalar(text("SELECT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname='silver')"))
        if existing_only and not exists:
            raise Blocked("Silver is not initialized; run silver init first")
        if exists and not conn.scalar(text("SELECT to_regclass('config.table_spec') IS NOT NULL")):
            raise Blocked("Refusing to adopt an untracked silver schema")
        conn.execute(text(source))
        runtime = _quote(conn, runtime_role)
        for schema in (CONFIG_SCHEMA, JOURNAL_SCHEMA, "silver"):
            conn.exec_driver_sql(f"REVOKE ALL ON SCHEMA {schema} FROM PUBLIC,{runtime}")
            conn.exec_driver_sql(f"GRANT USAGE ON SCHEMA {schema} TO {runtime}")
        conn.exec_driver_sql(f"REVOKE ALL ON config.table_spec, config.table_context FROM PUBLIC,{runtime}")
        conn.exec_driver_sql(f"GRANT SELECT ON config.table_spec, config.table_context TO {runtime}")
        if (any(conn.scalar(text("SELECT has_schema_privilege(:r,:s,'CREATE')"), {"r": runtime_role, "s": schema})
                for schema in (CONFIG_SCHEMA, JOURNAL_SCHEMA, "silver"))
                or conn.scalar(text("SELECT has_table_privilege(:r,'config.table_spec','INSERT,UPDATE,DELETE,TRUNCATE')"),
                               {"r": runtime_role})):
            raise Blocked("Runtime inherits silver schema ownership or registry rights")
    return {"schema.sql": hashlib.sha256(source.encode()).hexdigest()}


def created(engine, spec: dict) -> dict:
    """Whether the spec's table is registered in the store, and with this spec. Reads the registry only."""
    from sqlalchemy import select

    from .storage import registry
    spec = specs.check(spec)
    catalog = registry(engine.dialect.name)
    with engine.connect() as conn:
        held = conn.scalar(select(catalog.c.sha256).where(catalog.c.table_name == spec["table"]))
    return {"table": spec["table"], "created": held is not None, "same": held == spec_digest(spec)}


def register(engine, spec: dict, *, runtime_role: str) -> dict:
    """Create the table a spec describes, with a comment on it and every column,
    and record the spec. The result says whether the table was created, and whether the store already held this
    spec (`same`). The same spec again changes nothing; a spec of the same
    shape (`specs.shape`: only its links, words, DQ checks or load mode differ) is recorded over the held
    one with its comments; any other changed spec for a registered table is
    refused: register it as a new table. Each index the spec declares that the table lacks is created."""
    sets_up(engine, "silver")
    if spec.get("build"):  # a table built from other silver tables, checked against their registered specs
        from .derived import check
        from .storage import registered

        check(spec, lambda name: next((row["spec"] for row in registered(engine, name)), None))
        held = next(iter(registered(engine, spec["table"])), None)
        asked = specs.without_indexes(specs.check(copy.deepcopy(spec)))
        if held is None or spec_digest(specs.without_indexes(held["spec"])) != spec_digest(asked):
            # A new or changed build rebuilds every partition: each is named in the change list before the spec is
            # recorded, so a failed registration leaves one rebuild too many, never one too few.
            from .relational import every_partition
            every_partition(engine, spec)
    result = _register_postgres(engine, spec, runtime_role=runtime_role)
    _create_indexes(engine, spec)
    from .relational import CHANGES, every_partition
    if spec["table"] == CHANGES and result["created"]:
        # A store's builds registered before its change list rebuild every partition once, then what changes.
        from .storage import registered
        for row in registered(engine):
            if row["spec"].get("build"):
                every_partition(engine, row["spec"])
    return result


def filled(engine, names, seconds: int = 60, total: int = 600):
    """For each of these that is a silver table: (table, (rows, {column: values filled})), the completeness of what a
    load holds, or (table, why) when it could not be counted within `seconds`, or `total` seconds are spent. One
    statement a table; a name that is no silver table (a master check's source) is left out."""
    deadline = time.monotonic() + total
    for name in names:
        try:
            if time.monotonic() > deadline:
                yield name, "time limit"
                continue
            reads = inspect(engine)
            if not reads.has_table(name, schema=silver_schema(name)):
                continue
            columns = [held["name"] for held in reads.get_columns(name, schema=silver_schema(name))]
            held = table(name, *(column(each) for each in columns), schema=silver_schema(name))
            with engine.begin() as conn:
                conn.execute(select(func.set_config("statement_timeout", str(seconds * 1000), True)))
                rows, *counts = conn.execute(select(func.count(), *(func.count(held.c[each]) for each in columns))
                                             .select_from(held)).one()
        except SQLAlchemyError as error:  # its message quotes the address: the type says enough
            yield name, type(getattr(error, "orig", None) or error).__name__
        else:
            yield name, (rows, dict(zip(columns, counts)))


def drop(engine, name: str, *, runtime_role: str) -> dict:
    """Drop a silver table and the spec registered for it, together, so a changed spec can be registered and the table
    loaded again from its captures. A table something else depends on, such as a view, is refused by the database."""
    sets_up(engine, "silver")
    with engine.begin() as conn:
        _separate(conn, runtime_role)
        conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": LOCK})
        if not conn.scalar(text("SELECT 1 FROM config.table_spec WHERE table_name=:t"), {"t": name}):
            raise Blocked(f"silver.{name} has no registered spec; nothing is dropped")
        conn.execute(text(f"DROP TABLE {silver_schema(name)}.{specs.quote(name)}"))
        conn.execute(text("DELETE FROM config.table_spec WHERE table_name=:t"), {"t": name})
    return {"table": name, "dropped": True}


def _create_indexes(engine, spec: dict) -> None:
    """Create each index the spec declares that its table lacks: a table that holds rows gains it in place."""
    from .tables import data_table
    table = data_table(spec, engine.dialect.name)
    for columns in spec.get("indexes") or []:
        if columns not in [held["column_names"] for held in inspect(engine).get_indexes(table.name, schema=table.schema)]:
            name = f"{table.name[:40]}_by_{spec_digest([table.name, columns])[:12]}"
            Index(name, *(table.c[column] for column in columns)).create(engine)


def _register_postgres(engine, spec: dict, *, runtime_role: str) -> dict:
    spec = specs.check(spec)
    digest = spec_digest(spec)
    name = spec["table"]
    with engine.begin() as conn:
        _separate(conn, runtime_role)
        conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": LOCK})
        held = conn.execute(text("SELECT sha256, spec FROM config.table_spec WHERE table_name=:t"), {"t": name}).first()
        q = specs.quote
        table = f"{silver_schema(name)}.{q(name)}"
        if held and held.sha256 == digest:
            return {"table": name, "sha256": digest, "created": False, "same": True}
        if held and specs.shape(held.spec) == specs.shape(spec):
            _comments(conn, table, spec, digest)
            conn.execute(text("UPDATE config.table_spec SET spec = CAST(:s AS jsonb), sha256 = :h WHERE table_name = :t"),
                         {"t": name, "s": canonical(spec), "h": digest})
            return {"table": name, "sha256": digest, "created": False, "same": False}
        if held:
            raise Blocked(f"silver.{name} holds another spec ({held.sha256[:12]}); a changed spec is registered as a new table")
        if conn.scalar(text("SELECT to_regclass(:t) IS NOT NULL"), {"t": table}):
            raise Blocked(f"silver.{name} exists without a registered spec; refusing to adopt it")
        lines = [f"{q(c['name'])} {postgres(specs.silver_type(c['type']))}{'' if c['nullable'] else ' NOT NULL'}"
                 for c in spec["columns"]]
        lines += [f"{q(c)} timestamp with time zone NOT NULL" for c in specs.added_time(spec)]
        lines.append(f"PRIMARY KEY ({', '.join(q(k) for k in spec['key'])})")
        _ddl(conn, f"CREATE TABLE {table} ({', '.join(lines)})")
        if spec["partition"]:
            # Rows are read by partition; the warehouse sink partitions physically, here an index serves.
            _ddl(conn, f"CREATE INDEX ON {table} ({', '.join(q(p) for p in spec['partition'])})")
        _comments(conn, table, spec, digest)
        runtime = q(runtime_role)
        _ddl(conn, f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO {runtime}")
        conn.execute(text("INSERT INTO config.table_spec(table_name, spec, sha256) VALUES (:t, CAST(:s AS jsonb), :h)"),
                     {"t": name, "s": canonical(spec), "h": digest})
    return {"table": name, "sha256": digest, "created": True, "same": False}


def _comments(conn, table: str, spec: dict, digest: str) -> None:
    """The table's and every column's comment, from the spec's words."""
    q = specs.quote
    _comment(conn, f"TABLE {table}", f"One row per {spec['grain'].removeprefix('one row per ')}. "
             f"{spec.get('definition') or spec['why']} Load mode: {spec['load_mode']}. Spec sha256 {digest}.")
    for c in spec["columns"]:
        words = c.get("definition") or f"From {c.get('source') or 'the source'}; not yet defined by a steward."
        if c.get("sensitivity") not in (None, "none"):
            words += f" Sensitivity: {c['sensitivity']}."
        _comment(conn, f"COLUMN {table}.{q(c['name'])}", words)
    for c in specs.added_time(spec):
        _comment(conn, f"COLUMN {table}.{q(c)}", "When the row's delivered values were last written (the as-at "
                 "time); filling an MDM id later does not change it.")


def _separate(conn, runtime_role: str) -> None:
    role = conn.execute(text("SELECT rolsuper,rolcreatedb,rolcreaterole,rolbypassrls FROM pg_roles WHERE rolname=:r"),
                        {"r": runtime_role}).first()
    if (not role or any(role) or conn.scalar(text("SELECT current_user")) == runtime_role
            or conn.scalar(text("SELECT pg_has_role(:r,current_user,'MEMBER')"), {"r": runtime_role})):
        raise Blocked("Separate schema owner and restricted runtime are required")


def _quote(conn, name: str) -> str:
    return conn.dialect.identifier_preparer.quote_identifier(name)


def _ddl(conn, sql: str) -> None:
    """A statement built from spec names, sent as written: names may hold `%` or `:`,
    which a parameter-formatting call would read as placeholders."""
    with conn.connection.driver_connection.cursor() as cursor:
        cursor.execute(sql)


def _comment(conn, target: str, words: str) -> None:
    _ddl(conn, f"COMMENT ON {target} IS '" + words.replace("'", "''") + "'")
