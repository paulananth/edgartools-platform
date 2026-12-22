#!/usr/bin/env python3
"""Audit the stores' physical design (keys, indexes and column types) as the read-only login. Changes nothing.

Run from a checkout with a reader's file sourced (its DATA_URL):
  PYTHONPATH=. uv run --extra mdm python <this file> [--stores mdm,reference,silver] [--answers <probe answers>.json ...]

It reports, by table and column, never a value:
  keys      tables with no primary key, and tables with no foreign key
  indexes   each column the answers' queries (declared questions and joins) filter, join, group or sort on that no index leads with, with the queries that use it and
            the slowest of them (`--answers`: the files `ask_questions.py --probe` writes)
  types     whole numbers held narrower than BIGINT, fractions held in floating point, and text columns, other than identifiers, whose
            every sampled value is a whole number, a decimal or a date
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import sqlalchemy as sa

SAMPLE = 200  # the values a text column is judged by
DEMAND = (None, "no parent")  # the questions whose queries say what an index is wanted for: declared ones and joins, not a probe's per-column counts
NAMED = re.compile(r'\b(?:FROM|JOIN)\s+"?(\w+)"?\s*\.\s*"?(\w+)"?(?:\s+(?:AS\s+)?(?!(?:ON|WHERE|JOIN|LEFT|RIGHT|INNER|FULL|CROSS|GROUP|ORDER|LIMIT|USING)\b)"?(\w+)"?)?',
                   re.IGNORECASE)
CLAUSE = re.compile(r"\b(WHERE|ON|GROUP\s+BY|ORDER\s+BY|HAVING|PARTITION\s+BY)\b(.*?)(?=\b(?:SELECT|FROM|WHERE|JOIN|LEFT|RIGHT|INNER|FULL|GROUP\s+BY|"
                    r"ORDER\s+BY|HAVING|LIMIT|UNION|WINDOW|OVER)\b|\)\s*(?:AS\s+)?\w+\s*(?:,|$)|$)", re.IGNORECASE | re.DOTALL)


def columns_used(sql, held):
    """{(store, table, column)} the query filters, joins, groups or sorts on, among the columns of the tables it names (`held`)."""
    tables = {}
    for store, table, alias in NAMED.findall(sql or ""):
        if (store, table) in held:
            tables[(alias or table).casefold()] = (store, table)
            tables.setdefault(table.casefold(), (store, table))
    used = set()
    for _, body in CLAUSE.findall(sql or ""):
        for prefix, name in re.findall(r'(?:"?(\w+)"?\s*\.\s*)?"?(\b\w+\b)"?', body):
            owners = [tables[prefix.casefold()]] if prefix and prefix.casefold() in tables else [] if prefix else list(dict.fromkeys(tables.values()))
            having = [(owner, column) for owner in owners for column in held[owner] if column.casefold() == name.casefold()]
            if len(having) == 1:  # a bare column two named tables hold is not credited to either
                used.add((*having[0][0], having[0][1]))
    return used


def led(inspector, store, table):
    """The columns an index or the primary key of the table leads with."""
    first = {index["column_names"][0] for index in inspector.get_indexes(table, schema=store) if index["column_names"] and index["column_names"][0]}
    key = inspector.get_pk_constraint(table, schema=store)["constrained_columns"]
    return first | ({key[0]} if key else set())


def held_as_text(values):
    """What every sampled value is, when all are one thing: a whole number, a decimal or a date; else None."""
    def kind(value):
        text = str(value).strip()
        if re.fullmatch(r"[+-]?\d+", text) and not (len(text) > 1 and text.startswith("0")):  # a leading zero is an identifier
            return "whole number"
        try:
            Decimal(text)
            if re.fullmatch(r"[+-]?\d*\.\d+", text):
                return "decimal"
        except InvalidOperation:
            pass
        try:
            date.fromisoformat(text[:10])
            return "date" if len(text) in (10, 19, 20, 25, 26, 32) else None
        except ValueError:
            return None

    kinds = {kind(value) for value in values}
    if kinds == {"whole number", "decimal"}:  # an amount: some values have no fraction
        return "decimal"
    return kinds.pop() if values and len(kinds) == 1 and None not in kinds else None


def storage(engine, inspector, store, table, columns):
    """[(column, what is wrong)] of a table's columns."""
    found = []
    key = set(inspector.get_pk_constraint(table, schema=store)["constrained_columns"])
    named = sa.table(table, *(sa.column(each["name"]) for each in columns), schema=store)
    for column in columns:
        kind = column["type"]
        if isinstance(kind, sa.Integer) and not isinstance(kind, sa.BigInteger):
            found.append((column["name"], f"a whole number held as {kind.__class__.__name__.upper()}, narrower than BIGINT"))
        elif isinstance(kind, sa.Float):
            found.append((column["name"], f"a fraction held in floating point ({kind.__class__.__name__.upper()}), not NUMBER"))
        elif isinstance(kind, sa.String) and column["name"] not in key and not column["name"].endswith("_id"):  # an identifier is kept as is
            with engine.connect() as reading:
                values = reading.execute(sa.select(named.c[column["name"]]).where(named.c[column["name"]].is_not(None)).limit(SAMPLE)).scalars().all()
            if (is_one := held_as_text(values)) is not None:
                found.append((column["name"], f"every sampled value is a {is_one}, held as text"))
    return found


def review(engine, stores, answers):
    inspector = sa.inspect(engine)
    held = {(store, table): {column["name"]: column for column in inspector.get_columns(table, schema=store)}
            for store in stores for table in inspector.get_table_names(schema=store)}
    no_key = sorted(f"{store}.{table}" for store, table in held if not inspector.get_pk_constraint(table, schema=store)["constrained_columns"])
    no_link = sorted(f"{store}.{table}" for store, table in held if not inspector.get_foreign_keys(table, schema=store))
    queries = defaultdict(list)
    for answer in answers:
        if answer.get("kind") in DEMAND and isinstance(answer.get("answer"), dict) and answer["answer"].get("sql"):
            for used in columns_used(answer["answer"]["sql"], held):
                queries[used].append(answer.get("query_seconds"))
    leading = {}
    unindexed = []
    for (store, table, column), seconds in sorted(queries.items()):
        if (store, table) not in leading:
            leading[(store, table)] = led(inspector, store, table)
        if column not in leading[(store, table)]:
            timed = [each for each in seconds if isinstance(each, (int, float))]
            unindexed.append({"column": f"{store}.{table}.{column}", "queries": len(seconds), "slowest_seconds": max(timed, default=None)})
    stored = [{"column": f"{store}.{table}.{column}", "finding": finding}
              for (store, table), columns in sorted(held.items()) for column, finding in storage(engine, inspector, store, table, list(columns.values()))]
    return {"tables": len(held), "no_primary_key": no_key, "no_foreign_key": no_link,
            "unindexed": sorted(unindexed, key=lambda each: (-(each["slowest_seconds"] or 0), -each["queries"])), "storage": stored}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stores", default="mdm,reference,silver", help="The stores (schemas) to review")
    parser.add_argument("--answers", nargs="*", type=Path, default=[], help="Answer files of `ask_questions.py --probe`")
    args = parser.parse_args(argv)
    from bezalel.database_connections import configured, store_engine, url_variable

    if not configured("silver"):
        sys.exit(f"Source a reader's file first ({url_variable('silver')})")
    answers = [each for path in args.answers for each in json.loads(path.read_text())]
    try:
        found = review(store_engine("silver"), args.stores.split(","), answers)
    except Exception as error:  # a driver's message can hold the address
        sys.exit(f"Stopped ({type(error).__name__})")
    print(json.dumps(found, indent=1))
    print(f"{found['tables']} tables: {len(found['no_primary_key'])} with no primary key, {len(found['no_foreign_key'])} with no foreign key; "
          f"{len(found['unindexed'])} columns the answers' queries use with no index leading; {len(found['storage'])} storage findings",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
