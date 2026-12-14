#!/usr/bin/env python3
"""Exact row count of every table of each configured store, as the sourced duty file's login sees it.

    set -a; . <stores folder>/reader.env; set +a; uv run --no-sync python skills/data-operations/scripts/row_counts.py

Each store is reached through `bezalel.database_connections` (the duty file names its database, never this script) and
read with SQLAlchemy, so it serves every supported engine. A table the login cannot read prints its error class, never
the error text: a driver's message can hold the address. Prints counts only, never a value.
"""
import sys
from pathlib import Path

from sqlalchemy import func, inspect, select, table

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from bezalel.database_connections import STORES, configured, store_engine  # noqa: E402


def counts(engine, store: str) -> list[tuple[str, int | str]]:
    """Each table of the store with its row count, or the error class when the login cannot count it."""
    inspector = inspect(engine)
    schema = store if store in inspector.get_schema_names() else None  # an engine with a database a store has no schema
    found = []
    with engine.connect() as connection:
        for name in sorted(inspector.get_table_names(schema=schema)):
            try:
                found.append((name, connection.execute(select(func.count()).select_from(table(name, schema=schema))).scalar_one()))
            except Exception as exc:  # noqa: BLE001
                connection.rollback()
                found.append((name, f"not readable ({type(exc).__name__})"))
    return found


def report(engine, store: str) -> list[str]:
    found = counts(engine, store)
    total = sum(count for _, count in found if isinstance(count, int))
    return [f"{store}: {len(found)} tables, {total:,} rows"] + [
        f"  {name}: {count:,}" if isinstance(count, int) else f"  {name}: {count}" for name, count in found]


def main() -> int:
    stores = [store for store in STORES if configured(store)]
    if not stores:
        print("no store is configured: source the stores folder's reader.env first", file=sys.stderr)
        return 1
    for store in stores:
        print("\n".join(report(store_engine(store), store)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
