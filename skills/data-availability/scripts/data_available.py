"""Say whether the stores hold the data named by some words: `python data_available.py <words>...`.

A table matches when its name and definition hold every word. A column matches when its table and itself hold
every word and itself holds one. A word matches the start of a word, `_` being a space. A match is held when a
row has a value for it, and empty when none has. The stores are the schemas the source list names, in the data
database of the sourced duty file. Only names, definitions and counts are read out, never a value.
Exit 0: something is held. Exit 1: every match is empty, or nothing matches. Exit 2: something was not read.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.engine import reflection

SOURCES = Path("infra/catalog-sources.json")


def spelled(*parts):
    return " ".join(part or "" for part in parts).lower().replace("_", " ")


def matching(engine, stores, words):
    """(schema, table, column or None, definition) for every match."""
    wanted = [re.compile(r"\b" + re.escape(word)) for given in words for word in spelled(given).split()]
    inspector = sa.inspect(engine)
    missing = sorted(set(stores) - set(inspector.get_schema_names()))
    if missing:  # another database, or a store never made: that is not "nothing matches"
        raise LookupError("no schema " + ", ".join(missing))
    for schema in stores:
        everything = dict(schema=schema, kind=reflection.ObjectKind.ANY)
        try:
            remarks = inspector.get_multi_table_comment(**everything)
        except NotImplementedError:  # a store that keeps no definitions
            remarks = {}
        for key, columns in sorted(inspector.get_multi_columns(**everything).items(), key=lambda item: item[0][1]):
            table, remark = key[1], (remarks.get(key) or {}).get("text")
            if all(word.search(spelled(table, remark)) for word in wanted):
                yield schema, table, None, remark
            for column in columns:
                own = spelled(column["name"], column.get("comment"))
                if any(word.search(own) for word in wanted) and all(
                        word.search(spelled(table, remark) + " " + own) for word in wanted):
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
    """Each match with whether it is held; one that cannot be read (too slow, not permitted) says so."""
    found = []
    for schema, table, column, definition in matching(engine, stores, words):
        item = {"store": schema, "table": table, "column": column, "definition": definition}
        try:
            item.update(held(engine, schema, table, column, count))
        except sa.exc.DBAPIError as error:
            item.update(held=None, not_read=type(error.orig).__name__)
        found.append(item)
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("words", nargs="+", help="business words or names; a match holds them all")
    parser.add_argument("--sources", type=Path, default=SOURCES, help="the source list that names the stores")
    parser.add_argument("--count", action="store_true", help="count rows and filled values (reads whole tables)")
    args = parser.parse_args(argv)
    try:
        from bezalel.database_connections import store_engine

        # a `<schema>_shown` store holds views of tables its schema already answers for
        stores = [store for source in json.loads(args.sources.read_text())["sources"] for store in source["stores"]
                  if not store.endswith("_shown")]
        found = available(store_engine("silver"), stores, args.words, args.count)
    except Exception as error:  # a driver's message can quote the address
        why = f": {error}" if type(error) is LookupError else ""
        print(f"The stores were not read: {type(error).__name__}{why}", file=sys.stderr)
        return 2
    print(json.dumps({"words": args.words, "stores": stores, "found": found}, indent=1))
    if any(item["held"] for item in found):
        return 0
    return 2 if any(item["held"] is None for item in found) else 1


if __name__ == "__main__":
    sys.exit(main())
