"""Run one Snowflake Postgres mirror statement as the deployer."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "data-operations" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mirror_sql  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import snowflake_deploy  # noqa: E402
PROGRESS = {
    "suspended": ("mirror_suspend", "suspended", "LIST_MIRRORS"),
    "reconciled": ("mirror_restore", "reconciled", ""),
    "restarted": ("mirror_restore", "restarted", "RESTART_MIRROR"),
    "readback": ("mirror_restore", "readback", "LIST_MIRRORED_TABLES"),
}


def run_mirror_statement(sql: str) -> list[dict]:
    return snowflake_deploy.execute(sql, "mirror")


def publication_tables(stores: Path, managed: dict) -> list[str]:
    """Read the live source bindings, not Snowflake's last target inventory."""
    import load_jobs
    import psycopg2
    from bezalel.database_connections import store_url

    try:
        url = store_url("mdm", load_jobs.load_env(stores / "reader.env"))
        if url.database != managed["postgres_database"]:
            raise ValueError("Source connection does not name the managed mirror database.")
        with psycopg2.connect(url.set(drivername="postgresql").render_as_string(hide_password=False),
                              connect_timeout=10, options="-c statement_timeout=15000") as conn:
            conn.set_session(readonly=True)
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT p.puballtables, t.schemaname, t.tablename
                    FROM pg_publication p LEFT JOIN pg_publication_tables t ON t.pubname = p.pubname
                    WHERE p.pubname = %s ORDER BY t.schemaname, t.tablename
                """, (managed["mirror"],))
                rows = cursor.fetchall()
    except (OSError, KeyError, psycopg2.Error):
        raise ValueError("Could not read the source publication with reader.env.") from None
    if not rows or rows[0][0]:
        raise ValueError("Expected an existing explicit-table source publication.")
    return [f"{schema}.{table}" for _, schema, table in rows if schema is not None]


def reconcile_publication(stores: Path, *, approved_digest: str | None) -> list[dict]:
    managed, exposure = mirror_sql.load_list(mirror_sql.MANAGED), mirror_sql.load_list(mirror_sql.EXPOSURE)
    target = mirror_sql.load(mirror_sql.NAMES)["mirror"]["database"]
    rows = run_mirror_statement(mirror_sql.lifecycle(managed, "status"))
    matches = [row for row in rows if row.get("MIRROR_NAME") == managed["mirror"]]
    if (len(matches) != 1 or matches[0].get("STATUS") != "SUSPENDED"
            or matches[0].get("POSTGRES_DATABASE") != managed["postgres_database"]
            or matches[0].get("TARGET_DATABASE") != target):
        raise ValueError("The configured source and target do not have a verified suspended mirror.")
    held = publication_tables(stores, managed)
    expected = set(mirror_sql.tables(managed, exposure))
    try:
        statement = mirror_sql.alter(managed, exposure, held, add_only=True)
    except SystemExit as error:
        raise ValueError(str(error)) from None
    missing = sorted(expected - set(held))
    checklist = {"instance": matches[0].get("POSTGRES_INSTANCE"), "source": managed["postgres_database"],
            "target": target, "publication": managed["mirror"], "bound": len(held), "add": missing}
    digest = hashlib.sha256(json.dumps(checklist, sort_keys=True).encode()).hexdigest()
    if approved_digest is None:
        return [{**checklist, "checklist_sha256": digest}]
    if digest != approved_digest:
        raise ValueError("Source publication checklist changed; review the new checklist before applying.")
    if statement:
        run_mirror_statement(statement)
        held = publication_tables(stores, managed)
    if set(held) != expected:
        raise ValueError(f"Source publication is incomplete: {', '.join(sorted(expected - set(held)))}; "
                         f"unexpected: {', '.join(sorted(set(held) - expected))}")
    return [{"publication": managed["mirror"], "bound": len(held)}]


def verify_progress_unit(unit: str, rows: list[dict]) -> None:
    managed, exposure = mirror_sql.load_list(mirror_sql.MANAGED), mirror_sql.load_list(mirror_sql.EXPOSURE)
    if unit == "suspended":
        mirror = managed["mirror"]
        state = next((str(row.get("STATUS", row.get("status", ""))).upper()
                      for row in rows if row.get("MIRROR_NAME", row.get("mirror_name")) == mirror), "")
        if state != "SUSPENDED":
            raise ValueError("The configured mirror is not SUSPENDED.")
    elif unit == "readback":
        mirror_sql.readback(managed, exposure, rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--progress-run-id", help="Record a verified mirror step in a clear run")
    parser.add_argument("--progress-unit", choices=sorted(PROGRESS), help="The mirror step this statement verifies")
    parser.add_argument("--stores-folder", type=Path)
    parser.add_argument("--rebind-publication", action="store_true",
                        help="list the missing source bindings from PostgreSQL as a checklist; takes no SQL input")
    parser.add_argument("--apply", action="store_true", help="apply the add-only publication checklist")
    parser.add_argument("--checklist-sha256", help="digest of the reviewed add-only publication checklist")
    args = parser.parse_args(argv)
    if bool(args.progress_run_id) != bool(args.progress_unit):
        parser.error("--progress-run-id and --progress-unit must be used together")
    if args.rebind_publication:
        if not args.stores_folder:
            parser.error("--rebind-publication needs --stores-folder")
        if args.apply and args.progress_unit != "reconciled":
            parser.error("publication apply needs a run ID and --progress-unit reconciled")
        if args.apply != bool(args.checklist_sha256):
            parser.error("publication apply requires --checklist-sha256")
        if not args.apply and args.progress_unit:
            parser.error("the publication checklist does not record progress")
        from bezalel.hosted_store_clear_progress import record_unit, require_steps_complete
        try:
            if args.apply:
                require_steps_complete(args.progress_run_id, ("mirror_suspend", "reset", "initialize", "rdm"),
                                       args.stores_folder)
            rows = reconcile_publication(args.stores_folder, approved_digest=args.checklist_sha256)
            if args.apply:
                record_unit(args.progress_run_id, "mirror_restore", "reconciled", "completed", args.stores_folder)
        except (snowflake_deploy.DeploymentRefused, ValueError, FileNotFoundError) as error:
            print(str(error), file=sys.stderr)
            return 1
        print(json.dumps(rows))
        return 0
    if args.apply or args.checklist_sha256 or args.progress_unit == "reconciled":
        parser.error("use --rebind-publication to reconcile a reset mirror")
    statement = sys.stdin.read().strip()
    unit = args.progress_unit
    if not statement:
        print("no statement on standard input", file=sys.stderr)
        return 2
    if unit:
        step, unit_id, expected = PROGRESS[unit]
        if expected not in statement.upper():
            print("statement does not match the requested mirror progress check", file=sys.stderr)
            return 2
        from bezalel.hosted_store_clear_progress import record_unit, require_steps_complete, snapshot
        try:
            prerequisites = {
                "suspended": ("preflight", "backups", "checklists"),
                "restarted": ("reset", "initialize", "rdm"),
            }
            if unit in prerequisites:
                require_steps_complete(args.progress_run_id, prerequisites[unit], args.stores_folder)
            if unit in {"restarted", "readback"}:
                current = snapshot(args.progress_run_id, args.stores_folder)
                prior_unit = "reconciled" if unit == "restarted" else "restarted"
                if current["steps"]["mirror_restore"]["units"].get(prior_unit) != "completed":
                    raise ValueError(f"The mirror step '{prior_unit}' is not verified for this clear run.")
        except ValueError as error:
            print(str(error), file=sys.stderr)
            return 1
        record_unit(args.progress_run_id, step, unit_id, "running", args.stores_folder)
    try:
        rows = run_mirror_statement(statement)
        if unit:
            verify_progress_unit(unit, rows)
            record_unit(args.progress_run_id, step, unit_id, "completed", args.stores_folder)
    except (snowflake_deploy.DeploymentRefused, ValueError, SystemExit) as refused:
        if unit and record_unit:
            record_unit(args.progress_run_id, step, unit_id, "failed", args.stores_folder)
        if isinstance(refused, snowflake_deploy.DeploymentRefused):
            print(f"Snowflake error {refused}", file=sys.stderr)
        else:
            print(str(refused), file=sys.stderr)
        return 1
    json.dump(rows, sys.stdout, default=str, indent=1)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
