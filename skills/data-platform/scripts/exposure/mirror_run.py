"""Run one Snowflake Postgres mirror statement as the mirror operator."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "data-operations" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mirror_sql  # noqa: E402
import readiness  # noqa: E402
PROGRESS = {
    "suspended": ("mirror_suspend", "suspended", "LIST_MIRRORS"),
    "reconciled": ("mirror_restore", "reconciled", "LIST_MIRRORED_TABLES"),
    "restarted": ("mirror_restore", "restarted", "RESTART_MIRROR"),
    "readback": ("mirror_restore", "readback", "LIST_MIRRORED_TABLES"),
}


def verify_progress_unit(unit: str, rows: list[dict]) -> None:
    managed, exposure = mirror_sql.load(mirror_sql.MANAGED), mirror_sql.load(mirror_sql.EXPOSURE)
    if unit == "suspended":
        mirror = managed["mirror"]
        state = next((str(row.get("STATUS", row.get("status", ""))).upper()
                      for row in rows if row.get("MIRROR_NAME", row.get("mirror_name")) == mirror), "")
        if state != "SUSPENDED":
            raise ValueError("The configured mirror is not SUSPENDED.")
    elif unit == "reconciled":
        actual = {
            f"{str(row.get('SOURCE_SCHEMA_NAME', row.get('source_schema_name', '')))}."
            f"{str(row.get('SOURCE_TABLE_NAME', row.get('source_table_name', '')))}".lower()
            for row in rows
        }
        expected = set(mirror_sql.tables(managed, exposure))
        if missing := sorted(expected - actual):
            raise ValueError(f"Mirror table inventory is missing: {', '.join(missing)}")
        if extra := sorted(actual - expected):
            raise ValueError(f"Mirror table inventory has unexpected tables: {', '.join(extra)}")
    elif unit == "readback":
        mirror_sql.readback(managed, exposure, rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--progress-run-id", help="Record a verified mirror step in a clear run")
    parser.add_argument("--progress-unit", choices=sorted(PROGRESS), help="The mirror step this statement verifies")
    parser.add_argument("--stores-folder", type=Path)
    args = parser.parse_args(argv)
    if bool(args.progress_run_id) != bool(args.progress_unit):
        parser.error("--progress-run-id and --progress-unit must be used together")
    statement = sys.stdin.read().strip()
    unit = args.progress_unit
    if not statement and unit == "reconciled":
        managed = mirror_sql.load(mirror_sql.MANAGED)
        statement = mirror_sql.verify(managed)
    if not statement:
        print("no statement on standard input", file=sys.stderr)
        return 2
    if unit:
        step, unit_id, expected = PROGRESS[unit]
        if expected not in statement.upper():
            print("statement does not match the requested mirror progress check", file=sys.stderr)
            return 2
        from edgar_warehouse.hosted_store_clear_progress import record_unit, require_steps_complete, snapshot
        try:
            prerequisites = {
                "suspended": ("preflight", "backups", "plans"),
                "reconciled": ("reset", "initialize", "rdm"),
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
        rows = readiness.run_as_mirror_operator(statement)
        if unit:
            verify_progress_unit(unit, rows)
            record_unit(args.progress_run_id, step, unit_id, "completed", args.stores_folder)
    except (readiness.SnowflakeRefused, ValueError, SystemExit) as refused:
        if unit and record_unit:
            record_unit(args.progress_run_id, step, unit_id, "failed", args.stores_folder)
        if isinstance(refused, readiness.SnowflakeRefused):
            print(f"Snowflake error {refused}", file=sys.stderr)
        else:
            print(str(refused), file=sys.stderr)
        return 1
    json.dump(rows, sys.stdout, default=str, indent=1)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
