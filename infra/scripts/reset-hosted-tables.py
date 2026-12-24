#!/usr/bin/env python3
"""Plan or apply a schema reset on one hosted store.

    uv run python infra/scripts/reset-hosted-tables.py --store mdm --drop-schema
    uv run python infra/scripts/reset-hosted-tables.py --store mdm --drop-schema \
        --apply --words "<the operator's exact approval>" --checklist-sha256 <reviewed digest>

The schema and its objects are dropped from the live store inventory. This
script does not recreate schemas or tables; the source init commands do that.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import sqlalchemy as sa

from bezalel.config_home import config_home

# The stores of the data and control databases. Rules, in the config database, is never reset: a reload needs it.
STORE_SCHEMAS = {
    "mdm": "mdm",
    "rdm": "rdm",
    "bookkeeping": "bookkeeping",
    "change_journal": "journal",
    "silver": "silver",
}
# Schemas that hold a store's own records beside its tables: reset with the store, never apart from it.
ALSO = {"silver": ("config", "silver_change_journal")}
# Views over both MDM and silver, made again by `bezalel mdm views`: a reset of either drops them.
DERIVED = {"mdm": ("master",), "silver": ("master",)}


class BlockedError(RuntimeError):
    """A session other than an idle managed worker is connected to the store."""


class ReceiptError(RuntimeError):
    pass



def fail(message: str, code: int = 2) -> int:
    print(message, file=sys.stderr)
    return code


def quote(engine, identifier: str) -> str:
    return engine.dialect.identifier_preparer.quote(identifier)


def schemas(store: str) -> tuple[str, ...]:
    return (STORE_SCHEMAS[store], *ALSO.get(store, ()), *DERIVED.get(store, ()))


def live(conn, store: str) -> list[dict]:
    """Every relation of each of the store's schemas, each naming its schema."""
    return [{"schema": schema, **row} for schema in schemas(store) for row in inventory(conn, schema)]


def inventory(conn, schema: str) -> list[dict]:
    rows = conn.execute(sa.text("""
        SELECT c.oid, c.relname, c.relkind, c.relpersistence,
               EXISTS (SELECT 1 FROM pg_inherits i WHERE i.inhrelid = c.oid OR i.inhparent = c.oid) AS inherited,
               c.reltuples::bigint
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = :schema AND c.relkind IN ('r', 'p', 'v', 'm', 'S', 'f')
        ORDER BY c.relname
    """), {"schema": schema}).all()
    return [{"oid": oid, "table": str(name), "kind": kind, "persistence": persistence, "inherited": inherited,
             "rows_estimate": None if estimate < 0 else int(estimate)}
            for oid, name, kind, persistence, inherited, estimate in rows]




def external_dependencies(conn, schema: str, inside: tuple[str, ...] = ()) -> list[dict[str, str]]:
    """Find cascading dependents outside this schema, including views via their rewrite rules."""
    rows = conn.execute(sa.text("""
        WITH RECURSIVE affected(classid, objid, objsubid) AS (
            SELECT 'pg_namespace'::regclass::oid, oid, 0
            FROM pg_namespace WHERE nspname = :schema
            UNION
            SELECT edge.classid, edge.objid, edge.objsubid
            FROM affected a
            CROSS JOIN LATERAL (
                SELECT d.classid, d.objid, d.objsubid FROM pg_depend d
                WHERE (d.refclassid, d.refobjid) = (a.classid, a.objid)
                  AND (a.objsubid = 0 OR d.refobjsubid = a.objsubid)
                  AND d.deptype <> 'p'
                UNION ALL
                SELECT d.refclassid, d.refobjid, d.refobjsubid FROM pg_depend d
                WHERE (d.classid, d.objid, d.objsubid) = (a.classid, a.objid, a.objsubid)
                  AND d.deptype = 'i'
            ) edge
        )
        SELECT DISTINCT coalesce(ident.schema, '(global)'), ident.identity
        FROM affected a
        CROSS JOIN LATERAL pg_identify_object(a.classid, a.objid, a.objsubid) ident
        WHERE (ident.schema IS NOT NULL AND ident.schema NOT IN (:schema, 'pg_toast'))
           OR (ident.schema IS NULL AND a.classid IN ('pg_extension'::regclass, 'pg_publication'::regclass))
        ORDER BY 1, 2
    """), {"schema": schema}).all()
    return [{"schema": name, "identity": identity} for name, identity in rows if name not in inside]


def relation_scope(item: dict) -> dict:
    return {key: item[key] for key in ("schema", "oid", "table", "kind", "persistence", "inherited")}


def read_checklist(conn, engine, store: str, tables: list[dict], *, require_all: bool = False) -> dict:
    schema = STORE_SCHEMAS[store]
    if engine.dialect.name != "postgresql":
        raise ValueError("Hosted schema reset supports PostgreSQL only")
    database = conn.scalar(sa.text("SELECT current_database()"))
    version = int(conn.scalar(sa.text("SHOW server_version_num")))
    oids = {name: conn.scalar(sa.text("SELECT oid FROM pg_namespace WHERE nspname=:schema"), {"schema": name})
            for name in schemas(store)}
    schema_oid = oids[schema]
    if require_all:
        if [relation_scope(item) for item in tables] != [relation_scope(item) for item in live(conn, store)]:
            raise ValueError("Live relation inventory changed while reading the checklist")
    if dependents := [found for name in schemas(store) for found in external_dependencies(conn, name, schemas(store))]:
        names = ", ".join(f"{item['schema']}.{item['identity']}" for item in dependents)
        raise ValueError(f"Schema has dependent objects outside the reset scope: {names}")
    checklist = {
        "store": store,
        "database": database,
        "postgres_major": version // 10000,
        "schema": schema,
        "schema_oid": int(schema_oid) if schema_oid is not None else None,
        "also": {name: int(oid) if oid is not None else None for name, oid in oids.items() if name != schema},
        "action": "drop_schema",
        "tables": tables,
    }
    scope = {key: value for key, value in checklist.items() if key != "tables"}
    scope["relations"] = [relation_scope(item) for item in tables]
    checklist["checklist_sha256"] = hashlib.sha256(
        json.dumps(scope, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return checklist


def print_inventory(engine, store: str) -> int:
    with engine.connect() as conn:
        database = conn.scalar(sa.text("SELECT current_database()"))
        rows = live(conn, store)
    print(f"Store: {store}; database: {database}; schema: {', '.join(schemas(store))}")
    print("Live relation inventory; a schema reset removes all objects in these schemas:")
    for item in rows:
        estimate = "unknown" if item["rows_estimate"] is None else str(item["rows_estimate"])
        print(f"  {item['schema']}.{item['table']}: relkind={item['kind']}; estimated rows={estimate}")
    print(f"{len(rows)} relations listed; nothing changed")
    return 0


def approval_log() -> Path:
    folder = Path(os.environ.get("STORES_FOLDER") or config_home() / "hosted")
    return folder / "table-reset-approvals.jsonl"


def append_receipt(record: dict) -> None:
    path = approval_log()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as output:
        output.write(json.dumps(record, sort_keys=True) + "\n")
        output.flush()
        os.fsync(output.fileno())
    path.chmod(0o600)


def blocking_sessions(conn, mirror_suspended: bool = False) -> str:
    """Report clients and active transactions without exposing SQL or addresses."""
    return ", ".join(
        f"{kind} pid={pid} state={state or 'none'}"
        for pid, kind, state in conn.execute(sa.text("""
            SELECT a.pid, coalesce(a.backend_type, 'unknown'), a.state
            FROM pg_stat_activity a
            WHERE a.datname = current_database() AND a.pid <> pg_backend_pid()
              AND NOT (a.backend_type IS NOT DISTINCT FROM 'pg base extension worker'
                       AND (a.state IS NULL OR a.state = 'idle') AND a.xact_start IS NULL)
              AND NOT (:mirror_suspended AND a.backend_type IS NOT DISTINCT FROM 'walsender'
                       AND a.xact_start IS NULL AND EXISTS (
                           SELECT 1 FROM pg_replication_slots s
                           WHERE s.active_pid = a.pid AND s.plugin = 'snowflake_cdc'
                       ))
            ORDER BY a.pid
        """), {"mirror_suspended": mirror_suspended})
    )


def wait_for_quiet(engine, minutes: float, every: float = 30, mirror_suspended: bool = False) -> None:
    """Wait at most the requested number of minutes for blocking sessions to leave."""
    deadline = time.monotonic() + minutes * 60
    while True:
        with engine.connect() as conn:
            blocking = blocking_sessions(conn, mirror_suspended)
        if not blocking:
            return
        if time.monotonic() >= deadline:
            waited = f" after {minutes:g} minutes" if minutes > 0 else ""
            raise BlockedError(f"Refusing reset while connected to this store{waited}: {blocking}")
        print(f"waiting for the store to be quiet: {blocking}", flush=True)
        time.sleep(every)


def show_checklist(checklist: dict) -> None:
    print(f"Store: {checklist['store']}; database: {checklist['database']}; PostgreSQL {checklist['postgres_major']}")
    present = [name for name, oid in ((checklist["schema"], checklist["schema_oid"]), *checklist["also"].items())
               if oid is not None]
    if not present:
        print(f"Schema {checklist['schema']} is absent; nothing to drop")
    else:
        print(f"Drop schema {', '.join(present)} CASCADE; {len(checklist['tables'])} live relations")
        for item in checklist["tables"]:
            print(f"  {item['schema']}.{item['table']} (relkind={item['kind']})")
    print(f"Schema scope SHA-256: {checklist['checklist_sha256']}")


def apply_checklist(engine, store: str, tables: list[dict], words: str, expected_digest: str, *,
               mirror_suspended: bool = False) -> dict:
    checklist = None
    try:
        with engine.begin() as conn:
            if blocking := blocking_sessions(conn, mirror_suspended):
                raise BlockedError(f"Refusing reset while connected to this store: {blocking}")
            conn.exec_driver_sql("SET LOCAL lock_timeout = '2s'")
            checklist = read_checklist(conn, engine, store, tables, require_all=True)
            if checklist["checklist_sha256"] != expected_digest:
                raise ValueError("Schema scope changed since it was reviewed; read the checklist again")
            append_receipt({"at": datetime.now(ZoneInfo("America/New_York")).isoformat(), "status": "pending",
                            "words": words, **checklist})
            for name in schemas(store):
                conn.exec_driver_sql(f"DROP SCHEMA IF EXISTS {quote(engine, name)} CASCADE")
                if conn.scalar(sa.text("SELECT to_regnamespace(:schema) IS NOT NULL"), {"schema": name}):
                    raise ValueError("Schema remains after the reset")
    except Exception as exc:
        if checklist is not None:
            append_receipt({"at": datetime.now(ZoneInfo("America/New_York")).isoformat(), "status": "failed",
                            "reason": type(exc).__name__, "words": words, **checklist})
        raise
    try:
        append_receipt({"at": datetime.now(ZoneInfo("America/New_York")).isoformat(), "status": "complete",
                        "words": words, **checklist})
    except OSError as exc:
        raise ReceiptError("Database committed but the completion receipt failed") from exc
    return checklist


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--store", choices=sorted(STORE_SCHEMAS), required=True)
    parser.add_argument("--inventory", action="store_true", help="list the live tables; change nothing")
    parser.add_argument("--drop-schema", action="store_true", help="show the checklist of, or apply, a full live-schema reset")
    parser.add_argument("--apply", action="store_true", help="drop the selected store schema")
    parser.add_argument("--words", help="the operator's exact approval words; required with --apply")
    parser.add_argument("--checklist-sha256", help="the reviewed schema-scope digest; required with --apply")
    parser.add_argument("--with-suspended-mirror", action="store_true",
                        help="allow the verified suspended mirror's walsender and idle workers")
    parser.add_argument("--wait-minutes", type=float, default=0,
                        help="with --apply: wait this long for other sessions to leave")
    parser.add_argument("--progress-run-id", help="record checklist or reset progress in this clear run")
    args = parser.parse_args(argv)
    if args.inventory and (args.apply or args.drop_schema):
        return fail("--inventory cannot be combined with a schema reset")
    if not args.inventory and not args.drop_schema:
        return fail("Choose --inventory or --drop-schema")
    if args.apply and (not args.words or not args.words.strip() or not args.checklist_sha256):
        return fail("--apply requires exact --words and --checklist-sha256")
    if args.apply and (len(args.checklist_sha256) != 64 or any(c not in "0123456789abcdef" for c in args.checklist_sha256)):
        return fail("--checklist-sha256 must be the 64-character lowercase hex digest shown by the checklist")
    if args.apply and (not args.progress_run_id or not args.with_suspended_mirror):
        return fail("--apply requires --progress-run-id and a verified suspended mirror")
    if args.with_suspended_mirror and not args.apply:
        return fail("--with-suspended-mirror requires --apply")
    if not args.apply and (args.words is not None or args.checklist_sha256 is not None):
        return fail("--words and --checklist-sha256 require --apply")
    from bezalel.database_connections import store_engine

    stores_folder = Path(os.environ.get("STORES_FOLDER") or config_home() / "hosted")
    try:
        if args.progress_run_id:
            from bezalel.hosted_store_clear_progress import record_unit, snapshot
            snapshot(args.progress_run_id, stores_folder)
        engine = store_engine(args.store)
        try:
            if args.inventory:
                return print_inventory(engine, args.store)
            if not args.apply and args.progress_run_id:
                record_unit(args.progress_run_id, "checklists", args.store, "running", stores_folder)
            try:
                with engine.connect() as conn:
                    tables = live(conn, args.store)
                    checklist = read_checklist(conn, engine, args.store, tables, require_all=True)
                if not args.apply:
                    if args.progress_run_id:
                        record_unit(args.progress_run_id, "checklists", args.store, "completed", stores_folder)
                    show_checklist(checklist)
                    print("Plan only; nothing changed")
                    return 0
                from bezalel.hosted_store_clear_progress import require_steps_complete, snapshot as clear_snapshot
                try:
                    require_steps_complete(args.progress_run_id, ("preflight", "backups", "checklists"), stores_folder)
                    progress = clear_snapshot(args.progress_run_id, stores_folder)
                except (FileNotFoundError, ValueError) as blocked:
                    return fail(str(blocked))
                if progress["steps"]["mirror_suspend"]["units"].get("suspended") != "completed":
                    return fail("The clear run has no verified suspended-mirror status")
                record_unit(args.progress_run_id, "reset", args.store, "running", stores_folder)
                try:
                    wait_for_quiet(engine, args.wait_minutes, mirror_suspended=True)
                    checklist = apply_checklist(engine, args.store, tables, args.words.strip(), args.checklist_sha256,
                                      mirror_suspended=True)
                except Exception:
                    record_unit(args.progress_run_id, "reset", args.store, "failed", stores_folder)
                    raise
                record_unit(args.progress_run_id, "reset", args.store, "completed", stores_folder)
                show_checklist(checklist)
                print(f"Dropped schema {checklist['schema']} and its objects; receipt recorded in the private stores folder")
                return 0
            except Exception:
                if not args.apply and args.progress_run_id:
                    record_unit(args.progress_run_id, "checklists", args.store, "failed", stores_folder)
                raise
        finally:
            engine.dispose()
    except BlockedError as exc:
        return fail(str(exc))
    except ReceiptError as exc:
        return fail(str(exc) + "; inspect the pending approval receipt before retrying", 3)
    except (KeyError, OSError):
        return fail("Schema reset refused; inspect the live inventory and store configuration")
    except ValueError as exc:
        return fail(str(exc))
    except sa.exc.DBAPIError as exc:
        code = getattr(exc.orig, "pgcode", None) or getattr(exc.orig, "sqlstate", None) or "database error"
        return fail(f"Schema reset refused by the database ({code})")

if __name__ == "__main__":
    raise SystemExit(main())
