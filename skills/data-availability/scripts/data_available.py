"""Say whether the stores hold the data named by some words: `python data_available.py <words>...`.

A table or a column matches when its schema, name and definition together hold every word. A match is held when
a row has a value for it, and empty when none has. The stores are the schemas the source list names, read with
the login in DATA_URL. Only names, definitions and counts are read out, never a value. Exit 0: something is
held. Exit 1: nothing is held. Exit 2: the store was not read.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.engine import reflection


def matching(engine, stores, words):
    """(schema, table, column or None, definition) for every match; a table that matches does not list its columns."""
    words = [word.lower() for word in words]
    holds = lambda *parts: all(word in " ".join(part or "" for part in parts).lower() for word in words)
    inspector = sa.inspect(engine)
    for schema in stores:
        everything = dict(schema=schema, kind=reflection.ObjectKind.ANY)
        try:
            remarks = inspector.get_multi_table_comment(**everything)
        except NotImplementedError:  # a store that keeps no definitions
            remarks = {}
        for key, columns in sorted(inspector.get_multi_columns(**everything).items(), key=lambda item: item[0][1]):
            table, remark = key[1], (remarks.get(key) or {}).get("text")
            if holds(schema, table, remark):
                yield schema, table, None, remark
                continue
            for column in columns:
                if holds(schema, table, remark, column["name"], column.get("comment")):
                    yield schema, table, column["name"], column.get("comment")


def held(engine, schema, table, column, count=False):
    """Whether a row has a value; with `count`, how many rows do and how many rows there are."""
    target = sa.table(table, *([sa.column(column)] if column else []), schema=schema)
    with engine.connect() as store:
        if count:
            filled = sa.func.count(target.c[column]) if column else sa.func.count()
            rows, filled = store.execute(sa.select(sa.func.count(), filled).select_from(target)).one()
            return {"held": filled > 0, "rows": rows, "filled": filled}
        query = sa.select(sa.literal(1)).select_from(target)
        if column:
            query = query.where(target.c[column].is_not(None))
        return {"held": store.execute(query.limit(1)).first() is not None}


def available(engine, stores, words, count=False):
    return [{"store": schema, "table": table, "column": column, "definition": definition,
             **held(engine, schema, table, column, count)}
            for schema, table, column, definition in matching(engine, stores, words)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("words", nargs="+", help="business words or names; a match holds them all")
    parser.add_argument("--sources", type=Path, default=Path("infra/catalog-sources.json"),
                        help="the source list that names the stores")
    parser.add_argument("--count", action="store_true", help="count rows and filled values (reads whole tables)")
    args = parser.parse_args(argv)
    stores = [store for source in json.loads(args.sources.read_text())["sources"] for store in source["stores"]]
    url = os.environ.get("DATA_URL")
    if not url:
        print("Set DATA_URL to the read-only login of the data store.", file=sys.stderr)
        return 2
    try:
        engine = sa.create_engine(url)
        found = available(engine, stores, args.words, args.count)
    except Exception as error:  # a driver's message can quote the URL, password included
        print(f"The store was not read: {type(error).__name__}", file=sys.stderr)
        return 2
    print(json.dumps({"words": args.words, "stores": stores, "found": found}, indent=1))
    return 0 if any(item["held"] for item in found) else 1


if __name__ == "__main__":
    sys.exit(main())
