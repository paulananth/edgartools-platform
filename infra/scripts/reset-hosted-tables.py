#!/usr/bin/env python3
"""Plan or apply a full table reset on one hosted store.

    uv run python infra/scripts/reset-hosted-tables.py --store mdm --inventory
    uv run python infra/scripts/reset-hosted-tables.py --store mdm
    uv run python infra/scripts/reset-hosted-tables.py --store mdm --apply \
        --words "<the operator's exact words>" --plan-sha256 <the reviewed plan digest>

a database, schema or table with CASCADE. A full reset truncates every
supported table found in the selected store's live inventory.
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

# The stores of the data and control databases. Rules, in the config database, is never reset: a reload needs it.
STORE_SCHEMAS = {
    "mdm": "mdm",
    "rdm": "rdm",
    "bookkeeping": "bookkeeping",
    "change_journal": "journal",
    "silver": "silver",
}
PERSISTENT_TABLES = """
    SELECT c.relkind, c.relpersistence,
           EXISTS (SELECT 1 FROM pg_inherits i WHERE i.inhrelid = c.oid OR i.inhparent = c.oid) AS partitioned,
           c.reltuples::bigint
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = :schema AND c.relname = :table
"""


class BlockedError(RuntimeError):
    """A session other than an idle managed worker is connected to the store."""


class ReceiptError(RuntimeError):
    pass



def fail(message: str, code: int = 2) -> int:
    print(message, file=sys.stderr)
    return code


def quote(engine, identifier: str) -> str:
    return engine.dialect.identifier_preparer.quote(identifier)


def inventory(conn, schema: str) -> list[dict]:
    rows = conn.execute(sa.text("""
        SELECT c.relname, c.relkind, c.relpersistence,
               EXISTS (SELECT 1 FROM pg_inherits i WHERE i.inhrelid = c.oid OR i.inhparent = c.oid) AS inherited,
               c.reltuples::bigint
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = :schema AND c.relkind IN ('r', 'p')
        ORDER BY c.relname
    """), {"schema": schema}).all()
    return [{"table": str(name), "kind": kind, "persistence": persistence, "inherited": inherited,
             "rows_estimate": None if estimate < 0 else int(estimate)}
            for name, kind, persistence, inherited, estimate in rows]


def truncate_triggers(conn, schema: str, table: str) -> list[dict[str, str]]:
    """Read user triggers for TRUNCATE from PostgreSQL's live catalog."""
    rows = conn.execute(sa.text("""
        SELECT t.tgname, t.tgenabled
        FROM pg_trigger t
        JOIN pg_class c ON c.oid = t.tgrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = :schema AND c.relname = :table
          AND NOT t.tgisinternal AND (t.tgtype & 32) = 32
        ORDER BY t.tgname
    """), {"schema": schema, "table": table}).all()
    return [{"name": str(name), "enabled": enabled} for name, enabled in rows]


def read_plan(conn, engine, store: str, tables: list[dict[str, str]], *, require_all: bool = False) -> dict:
    schema = STORE_SCHEMAS[store]
    if engine.dialect.name != "postgresql":
        raise ValueError("Hosted table reset supports PostgreSQL only")
    database = conn.scalar(sa.text("SELECT current_database()"))
    version = int(conn.scalar(sa.text("SHOW server_version_num")))
    if version // 10000 != 16:
        raise ValueError("Hosted table reset requires PostgreSQL 16")
    if require_all:
        selected = {item["table"] for item in tables}
        current = {row["table"] for row in inventory(conn, schema)}
        if selected != current:
            raise ValueError("Live table inventory changed while planning")
        if any(item["action"] != "truncate" for item in tables):
            raise ValueError("A full store reset truncates every table")
    plan_tables = []
    for item in tables:
        relation = conn.execute(sa.text(PERSISTENT_TABLES),
                                {"schema": item["schema"], "table": item["table"]}).first()
        if relation is None:
            raise ValueError("A selected table is missing")
        relkind, persistence, partitioned, estimate = relation
        if relkind != "r" or persistence != "p" or partitioned:
            raise ValueError("Only ordinary, persistent, non-partitioned tables can be reset")
        planned = {**item, "rows_estimate": None if estimate < 0 else int(estimate)}
        planned["truncate_triggers"] = truncate_triggers(conn, item["schema"], item["table"])
        plan_tables.append(planned)
    plan = {"store": store, "database": database, "postgres_major": version // 10000, "tables": plan_tables}
    if require_all:
        plan["require_all_tables"] = True
    canonical = json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()
    plan["plan_sha256"] = hashlib.sha256(canonical).hexdigest()
    return plan


def print_inventory(engine, store: str) -> int:
    schema = STORE_SCHEMAS[store]
    with engine.connect() as conn:
        database = conn.scalar(sa.text("SELECT current_database()"))
        exists = bool(conn.scalar(sa.text("SELECT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname=:schema)"),
                                  {"schema": schema}))
        if not exists:
            raise ValueError("Selected store schema is missing")
        rows = inventory(conn, schema)
    print(f"Store: {store}; database: {database}; schema: {schema}")
    print("Table rows are planner estimates; only ordinary persistent non-partitioned tables can be reset:")
    for item in rows:
        supported = item["kind"] == "r" and item["persistence"] == "p" and not item["inherited"]
        estimate = "unknown" if item["rows_estimate"] is None else str(item["rows_estimate"])
        note = "supported" if supported else "unsupported table shape"
        print(f"  {item['table']}: {estimate} rows; {note}")
    print(f"{len(rows)} tables listed; nothing changed")
    return 0


def reset_tables(store: str, rows: list[dict]) -> list[dict[str, str]]:
    """Select every table from this store's live inventory."""
    schema = STORE_SCHEMAS[store]
    return [{"schema": schema, "table": row["table"], "action": "truncate"} for row in rows]

def approval_log() -> Path:
    folder = Path(os.environ.get("STORES_FOLDER") or Path.home() / ".config/edgartools/hosted")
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
    """The sessions that block a reset, by kind and number ("walsender 1"), or "" when none does. A managed worker with no
    session state and no open transaction never blocks. With the mirror suspended, its own sessions (its walsender, and a
    managed worker with no open transaction) stay connected through the reset; the mirror is restarted after it, which
    takes a new snapshot of the emptied tables. A client session blocks always."""
    return ", ".join(f"{kind} {count}" for kind, count in conn.execute(sa.text("""
        SELECT coalesce(backend_type, 'unknown'), count(*) FROM pg_stat_activity
        WHERE datname = current_database() AND pid <> pg_backend_pid()
          AND NOT (backend_type IS NOT DISTINCT FROM 'pg base extension worker'
                   AND (state IS NULL OR :mirror_suspended) AND xact_start IS NULL)
          AND NOT (:mirror_suspended AND backend_type IS NOT DISTINCT FROM 'walsender')
        GROUP BY 1 ORDER BY 1
    """), {"mirror_suspended": mirror_suspended}))


def wait_for_quiet(engine, minutes: float, every: float = 30, mirror_suspended: bool = False) -> None:
    """Wait until no session blocks the reset, checking every `every` seconds for at most `minutes`. A suspended mirror's
    walsender stays connected for a while after the suspend; this is the wait for it to leave."""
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


def show_plan(plan: dict) -> None:
    print(f"Store: {plan['store']}; database: {plan['database']}; PostgreSQL {plan['postgres_major']}")
    for item in plan["tables"]:
        count = "unknown" if item["rows_estimate"] is None else f"about {item['rows_estimate']}"
        print(f"  {item['action']} {item['schema']}.{item['table']}: {count} rows (planner estimate)")
        for trigger in item["truncate_triggers"]:
            print(f"    pause and restore trigger: {trigger['name']} (state {trigger['enabled']})")
    print(f"Plan SHA-256: {plan['plan_sha256']}")


def apply_plan(engine, store: str, tables: list[dict[str, str]], words: str, expected_digest: str, *,
               require_all: bool = False, mirror_suspended: bool = False) -> dict:
    plan = None
    schema = STORE_SCHEMAS[store]
    try:
        with engine.begin() as conn:
            if blocking := blocking_sessions(conn, mirror_suspended):
                raise BlockedError(f"Refusing reset while connected to this store: {blocking}")
            conn.exec_driver_sql("SET LOCAL lock_timeout = '2s'")
            for item in tables:
                qualified = f"{quote(engine, schema)}.{quote(engine, item['table'])}"
                conn.exec_driver_sql(f"LOCK TABLE {qualified} IN ACCESS EXCLUSIVE MODE NOWAIT")
            if blocking := blocking_sessions(conn, mirror_suspended):
                raise BlockedError(f"Refusing reset while connected to this store: {blocking}")
            plan = read_plan(conn, engine, store, tables, require_all=require_all)
            if plan["plan_sha256"] != expected_digest:
                raise ValueError("Plan changed since it was reviewed; plan and review it again")
            append_receipt({"at": datetime.now(ZoneInfo("America/New_York")).isoformat(), "status": "pending",
                            "words": words, **plan})
            trigger_targets = []
            for item in plan["tables"]:
                qualified = f"{quote(engine, schema)}.{quote(engine, item['table'])}"
                for trigger in item["truncate_triggers"]:
                    if trigger["enabled"] != "D":
                        trigger_targets.append((qualified, trigger))
                        name = quote(engine, trigger["name"])
                        conn.exec_driver_sql(f"ALTER TABLE ONLY {qualified} DISABLE TRIGGER {name}")
            targets = [f"{quote(engine, schema)}.{quote(engine, item['table'])}" for item in plan["tables"]]
            if targets:
                conn.exec_driver_sql(f"TRUNCATE TABLE {', '.join(targets)}")
            for qualified, trigger in trigger_targets:
                name = quote(engine, trigger["name"])
                enable = {
                    "O": "ENABLE TRIGGER",
                    "R": "ENABLE REPLICA TRIGGER",
                    "A": "ENABLE ALWAYS TRIGGER",
                }.get(trigger["enabled"])
                if enable is None:
                    raise ValueError("A truncate trigger has an unknown enabled state")
                conn.exec_driver_sql(f"ALTER TABLE ONLY {qualified} {enable} {name}")
            for item in plan["tables"]:
                qualified = f"{quote(engine, schema)}.{quote(engine, item['table'])}"
                if int(conn.scalar(sa.text(f"SELECT count(*) FROM {qualified}"))) != 0:
                    raise ValueError("Truncated table is not empty")
    except Exception as exc:
        if plan is not None:
            append_receipt({"at": datetime.now(ZoneInfo("America/New_York")).isoformat(), "status": "failed",
                            "reason": type(exc).__name__, "words": words, **plan})
        raise
    try:
        append_receipt({"at": datetime.now(ZoneInfo("America/New_York")).isoformat(), "status": "complete",
                        "words": words, **plan})
    except OSError as exc:
        raise ReceiptError("Database committed but the completion receipt failed") from exc
    return plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--store", choices=sorted(STORE_SCHEMAS), required=True)
    parser.add_argument("--inventory", action="store_true", help="list tables and planner row estimates; change nothing")
    parser.add_argument("--apply", action="store_true", help="apply the reviewed full-store truncate plan")
    parser.add_argument("--words", help="the operator's exact approval words; required with --apply")
    parser.add_argument("--plan-sha256", help="the reviewed plan digest; required with --apply")
    parser.add_argument("--with-suspended-mirror", action="store_true",
                        help="the verified suspended mirror may keep its walsender and idle managed workers connected")
    parser.add_argument("--wait-minutes", type=float, default=0,
                        help="with --apply: wait this long for blocking sessions to leave")
    parser.add_argument("--progress-run-id", help="record plan or reset progress in this clear run")
    args = parser.parse_args(argv)
    if args.inventory and args.apply:
        return fail("--inventory cannot be combined with --apply")
    if args.apply and (not args.words or not args.words.strip() or not args.plan_sha256):
        return fail("--apply requires exact --words and --plan-sha256")
    if args.apply and (not args.progress_run_id or not args.with_suspended_mirror):
        return fail("--apply requires --progress-run-id and a verified suspended mirror")
    if args.with_suspended_mirror and not args.apply:
        return fail("--with-suspended-mirror requires --apply")
    if not args.apply and (args.words is not None or args.plan_sha256 is not None):
        return fail("--words and --plan-sha256 require --apply")
    from edgar_warehouse.database_connections import store_engine

    stores_folder = Path(os.environ.get("STORES_FOLDER") or Path.home() / ".config" / "edgartools" / "hosted")
    try:
        if args.progress_run_id:
            from edgar_warehouse.hosted_store_clear_progress import record_unit, snapshot
            snapshot(args.progress_run_id, stores_folder)
        engine = store_engine(args.store)
        try:
            if args.inventory:
                return print_inventory(engine, args.store)
            if not args.apply and args.progress_run_id:
                record_unit(args.progress_run_id, "plans", args.store, "running", stores_folder)
            try:
                with engine.connect() as conn:
                    tables = reset_tables(args.store, inventory(conn, STORE_SCHEMAS[args.store]))
                    if not tables:
                        raise ValueError("The live inventory has no resettable tables")
                    plan = read_plan(conn, engine, args.store, tables, require_all=True)
                if not args.apply:
                    if args.progress_run_id:
                        record_unit(args.progress_run_id, "plans", args.store, "completed", stores_folder)
                    show_plan(plan)
                    print("Plan only; nothing changed")
                    return 0
                from edgar_warehouse.hosted_store_clear_progress import require_steps_complete, snapshot as clear_snapshot
                try:
                    require_steps_complete(args.progress_run_id, ("preflight", "backups", "plans"), stores_folder)
                    progress = clear_snapshot(args.progress_run_id, stores_folder)
                except (FileNotFoundError, ValueError) as blocked:
                    return fail(str(blocked))
                if progress["steps"]["mirror_suspend"]["units"].get("suspended") != "completed":
                    return fail("The clear run has no verified suspended-mirror status")
                record_unit(args.progress_run_id, "reset", args.store, "running", stores_folder)
                try:
                    wait_for_quiet(engine, args.wait_minutes, mirror_suspended=True)
                    plan = apply_plan(engine, args.store, tables, args.words.strip(), args.plan_sha256,
                                      require_all=True, mirror_suspended=True)
                except Exception:
                    record_unit(args.progress_run_id, "reset", args.store, "failed", stores_folder)
                    raise
                record_unit(args.progress_run_id, "reset", args.store, "completed", stores_folder)
                show_plan(plan)
                print(f"Applied {len(plan['tables'])} table actions; receipt recorded in the private stores folder")
                return 0
            except Exception:
                if not args.apply and args.progress_run_id:
                    record_unit(args.progress_run_id, "plans", args.store, "failed", stores_folder)
                raise
        finally:
            engine.dispose()
    except BlockedError as exc:
        return fail(str(exc))
    except ReceiptError as exc:
        return fail(str(exc) + "; inspect the pending approval receipt before retrying", 3)
    except (KeyError, OSError, ValueError):
        return fail("Table reset refused; inspect the live inventory and store configuration")
    except sa.exc.DBAPIError as exc:
        code = getattr(exc.orig, "pgcode", None) or getattr(exc.orig, "sqlstate", None) or "database error"
        return fail(f"Table reset refused by the database ({code})")

if __name__ == "__main__":
    raise SystemExit(main())
