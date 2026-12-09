"""A silver table built from other silver tables by the SQL its spec declares (`build`).

A spec's `build` names the silver tables it reads (`reads`), its named steps (`steps`, each one `WITH` step) and the
statement that gives the table's rows (`select`). A step writes a table it reads, a value or a lookup as `{name}`, and an
earlier step by its bare name. The statement runs with no schema on its search path, and before it runs, PostgreSQL's
plan of it is read: a build that would read any table it does not declare is refused.

- `values`: named small tables (`columns` and `rows`) and single values (`type` and `value`), each typed by a logical
  type. A spec file may take one from a rules file beside it (`from: {file, at}`); the file is read when the spec file
  is, so the registered spec holds the values themselves.
- `lookups`: named fields of each key's master, read from MDM by the key's Dataset Contract (`source_code`), for the keys
  a column of a read table holds (`keys: {table, column}`). Its rows are `key` and each field, as text; a key with no
  master has no row.

The statement is PostgreSQL. The whole table is rebuilt from it: its rows land through the writer.
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from edgar_warehouse.control_contract import Blocked

from .spec import postgres_type, quote

BUILD = {"reads", "steps", "select"}
BUILD_OPTIONAL = {"values", "lookups"}
LOOKUP = {"source_code", "fields", "keys"}
_PLACE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
_NAME = re.compile(r"[a-z][a-z0-9_]{0,62}")
_QUALIFIED = re.compile(r'(?<![\w"])"?silver"?\s*\.', re.IGNORECASE)


# --- SQL text --------------------------------------------------------------------------------------------------------

def lit(text: str | None) -> str:
    return "NULL" if text is None else "'" + text.replace("'", "''") + "'"


def values(columns: str, rows: list[tuple], empty: str) -> str:
    if not rows:
        return f"SELECT * FROM (SELECT {empty}) AS v({columns}) WHERE false"
    return f"SELECT * FROM (VALUES {', '.join('(' + ', '.join(r) + ')' for r in rows)}) AS v({columns})"


def query(steps: list[tuple[str, str]], final: str) -> str:
    """The steps as one statement (PostgreSQL); `WITH RECURSIVE` when a step reads its own rows."""
    recursive = any(re.search(rf"\b{re.escape(name.split('(')[0])}\b", body) for name, body in steps)
    return ("WITH RECURSIVE " if recursive else "WITH ") + ",\n".join(f"{name} AS ({body})" for name, body in steps) + "\n" + final


def steered(steps: list[tuple[str, str]], final: str) -> list[str]:
    """The query as one statement, with the planner kept off nested loops for its transaction: left to guess each
    step's rows, PostgreSQL picks nested loops over millions of rows and never finishes. A session setting, not a
    temporary table: run-time code issues no DDL. Both statements run in one transaction, or `SET LOCAL` is lost."""
    return ["SET LOCAL enable_nestloop = off", query(steps, final)]


# --- the spec's build ------------------------------------------------------------------------------------------------

def check(spec: dict) -> None:
    """Refuse a build that could read anything but its declared tables, values and lookups. Raises Blocked."""
    build = spec["build"]
    if not isinstance(build, dict) or not BUILD <= set(build) or set(build) - BUILD - BUILD_OPTIONAL:
        raise Blocked(f"A build holds {sorted(BUILD)} (and optionally {sorted(BUILD_OPTIONAL)})")
    reads = build["reads"]
    if not isinstance(reads, list) or not reads or not all(isinstance(r, str) and _NAME.fullmatch(r) for r in reads) \
            or len(set(reads)) != len(reads):
        raise Blocked("A build reads one or more silver tables, each named once")
    named = set(reads)
    for name, value in (build.get("values") or {}).items():
        _value(name, value)
        named.add(_unique(name, named))
    for name, lookup in (build.get("lookups") or {}).items():
        _lookup(name, lookup, reads)
        named.add(_unique(name, named))
    steps = build["steps"]
    if not isinstance(steps, list) or not all(isinstance(s, dict) and set(s) == {"name", "sql"} for s in steps):
        raise Blocked("A build's steps are a list of {name, sql}")
    texts = [s["sql"] for s in steps] + [build["select"]]
    for step in steps:
        if not isinstance(step["name"], str) or not _NAME.fullmatch(step["name"]):
            raise Blocked(f"A step's name is lower-case letters, digits and _: {step['name']!r}")
        named.add(_unique(step["name"], named))
    used = set()
    for sql in texts:
        if not isinstance(sql, str) or not sql.strip():
            raise Blocked("A step's sql and the build's select are SQL text")
        if ";" in sql:
            raise Blocked("A step's sql and the build's select are one statement each, with no ;")
        if _QUALIFIED.search(sql):
            raise Blocked("A build names a table only as {table}, one it reads: never by its schema")
        for place in _PLACE.findall(sql):
            if place not in set(reads) | set(build.get("values") or {}) | set(build.get("lookups") or {}):
                raise Blocked(f"A build names {{{place}}}, which is none of its reads, values or lookups")
            used.add(place)
    unused = set(reads) - used
    if unused:
        raise Blocked(f"A build reads unused tables: {sorted(unused)}")


def _unique(name: str, named: set) -> str:
    if name in named:
        raise Blocked(f"A build names {name} once: a read, a value, a lookup and a step each have their own name")
    return name


def _value(name: str, value) -> None:
    if not _NAME.fullmatch(str(name)) or not isinstance(value, dict):
        raise Blocked(f"A value is named in lower-case and holds its type and value, or its columns and rows: {name!r}")
    if "from" in value:
        raise Blocked(f"Value {name} is read from its file when the spec file is read: register the spec from its file")
    if set(value) == {"type", "value"}:
        postgres_type(value["type"])
        _cell(value["value"], name)
        return
    if set(value) != {"columns", "rows"} or not isinstance(value["columns"], list) or not value["columns"] \
            or not isinstance(value["rows"], list):
        raise Blocked(f"Value {name} holds type and value, or columns and rows")
    for column in value["columns"]:
        if not isinstance(column, dict) or set(column) != {"name", "type"} or not _NAME.fullmatch(str(column["name"])):
            raise Blocked(f"Value {name}: a column holds its name and type")
        postgres_type(column["type"])
    for row in value["rows"]:
        if not isinstance(row, list) or len(row) != len(value["columns"]):
            raise Blocked(f"Value {name}: a row holds one cell a column")
        for cell in row:
            _cell(cell, name)


def _cell(cell, name: str) -> None:
    """A cell is exact: a binary float is refused (write a decimal as text, `'0.02'`)."""
    if not (cell is None or isinstance(cell, (str, int, bool, Decimal))):
        raise Blocked(f"Value {name}: a cell is text, a whole number, an exact decimal, true or false, or empty")


def _lookup(name: str, lookup, reads: list) -> None:
    if not _NAME.fullmatch(str(name)) or not isinstance(lookup, dict) or set(lookup) != LOOKUP:
        raise Blocked(f"A lookup holds {sorted(LOOKUP)}: {name!r}")
    if not isinstance(lookup["source_code"], str) or not lookup["source_code"]:
        raise Blocked(f"Lookup {name}: source_code names the Dataset Contract whose record key the column holds")
    fields = lookup["fields"]
    if not isinstance(fields, list) or not fields or not all(isinstance(f, str) and _NAME.fullmatch(f) for f in fields) \
            or "key" in fields:
        raise Blocked(f"Lookup {name}: fields names the master's fields, other than key")
    keys = lookup["keys"]
    if not isinstance(keys, dict) or set(keys) != {"table", "column"} or keys["table"] not in reads:
        raise Blocked(f"Lookup {name} takes its keys from a table the build reads: keys holds table and column")


def resolve(spec: dict, folder: Path) -> dict:
    """The spec with each value it takes from a rules file (`from: {file, at}`, the file beside the spec) read in."""
    from edgar_warehouse.rules import files

    for name, value in ((spec.get("build") or {}).get("values") or {}).items():
        if not isinstance(value, dict) or "from" not in value:
            continue
        source = value.pop("from")
        if not isinstance(source, dict) or set(source) != {"file", "at"}:
            raise Blocked(f"Value {name}: from names the rules file beside the spec and the key it reads (file, at)")
        path = (folder / source["file"]).resolve()
        if path.parent != folder.resolve():
            raise Blocked(f"Value {name}: its file is beside the spec")
        body = files.load(path)
        if source["at"] not in body:
            raise Blocked(f"Value {name}: {source['file']} holds no {source['at']}")
        found = body[source["at"]]
        if "columns" in value:
            names = [c["name"] for c in value["columns"]] if isinstance(value["columns"], list) else []
            value["rows"] = [[row.get(n) for n in names] if isinstance(row, dict) else row for row in found]
        else:
            value["value"] = found
    return spec


# --- running it ------------------------------------------------------------------------------------------------------

def _literal(cell, logical: str) -> str:
    if cell is None:
        text = "NULL"
    elif isinstance(cell, bool):
        text = "true" if cell else "false"
    else:
        text = lit(str(cell))
    return f"CAST({text} AS {postgres_type(logical)})"


def _table(columns: list[dict], rows: list[list]) -> str:
    names = ", ".join(quote(c["name"]) for c in columns)
    typed = [tuple(_literal(cell, c["type"]) for cell, c in zip(row, columns)) for row in rows]
    return f"({values(names, typed, ', '.join(_literal(None, c['type']) for c in columns))})"


def statements(spec: dict, found: dict[str, dict[str, dict]] | None = None) -> list[str]:
    """The build as the statements one transaction runs. `found` holds each lookup's rows: key -> {field: value}."""
    build, found = spec["build"], found or {}
    places = {table: f"silver.{quote(table)}" for table in build["reads"]}
    for name, value in (build.get("values") or {}).items():
        places[name] = _literal(value["value"], value["type"]) if "type" in value else _table(value["columns"], value["rows"])
    for name, lookup in (build.get("lookups") or {}).items():
        columns = [{"name": "key", "type": "VARCHAR"}] + [{"name": f, "type": "VARCHAR"} for f in lookup["fields"]]
        rows = [[key, *[None if body.get(f) is None else str(body[f]) for f in lookup["fields"]]]
                for key, body in sorted(found.get(name, {}).items())]
        places[name] = _table(columns, rows)

    def placed(sql: str) -> str:
        return _PLACE.sub(lambda m: places[m.group(1)], sql)

    steering, statement = steered([(s["name"], placed(s["sql"])) for s in build["steps"]], placed(build["select"]))
    # No schema on the path: a bare name is found only among the steps and pg_catalog; `run` refuses any table the plan
    # reads beyond the declared ones, however it is named.
    return [steering, "SET LOCAL search_path = pg_catalog", statement]


def masters(mdm, source_code: str, keys: set[str], fields: list[str]) -> dict[str, dict]:
    """Each key's master's `fields`, read from MDM by the key's Dataset Contract; a key with no master is left out."""
    from edgar_warehouse.mastering import reads
    from edgar_warehouse.mastering.store import open_store

    store = open_store(mdm)
    try:
        bound = reads.master_ids(store, source_code, keys)
        bodies = store.master_bodies(set(bound.values()))
    finally:
        store.rollback()
        store.close()
    return {key: {f: (bodies[master]["fields"].get(f) or {}).get("value") or None for f in fields}  # empty: no value
            for key, master in bound.items()}


def run(silver_engine, mdm_engine, sink, table: str) -> dict:
    """Build `table` from its registered spec's `build` and land its rows through the writer."""
    from sqlalchemy import text

    from .writer import land

    spec = sink.spec(table)
    if not spec.get("build"):
        raise Blocked(f"silver.{table} declares no build")
    found = {}
    for name, lookup in (spec["build"].get("lookups") or {}).items():
        if mdm_engine is None:
            raise Blocked(f"silver.{table} reads its keys' masters ({name}): source the loader file, which names MDM")
        keys = lookup["keys"]
        with silver_engine.connect() as conn:
            held = set(conn.scalars(text(f"SELECT DISTINCT {quote(keys['column'])} FROM silver.{quote(keys['table'])}")))
        found[name] = masters(mdm_engine, lookup["source_code"], held, lookup["fields"])
    with silver_engine.connect() as conn, conn.begin():
        *steps, final = statements(spec, found)
        for step in steps:  # sent as written: a value's text may hold a colon, which `text` would read as a parameter
            conn.exec_driver_sql(step)
        plan = conn.exec_driver_sql("EXPLAIN (VERBOSE, FORMAT JSON) " + final).scalar()
        outside = relations(plan) - {("silver", t) for t in spec["build"]["reads"]}
        if outside:
            raise Blocked(f"silver.{table} reads {['.'.join(r) for r in sorted(outside)]}, which its build does not declare")
        rows = [dict(r._mapping) for r in conn.exec_driver_sql(final)]
    return land(sink, table, rows)


def relations(plan) -> set[tuple[str, str]]:
    """Every table PostgreSQL's plan reads, as (schema, table), from a verbose plan (which names each scan's schema):
    the planner's own list, so a name the text hides (a quoted or escaped schema, a catalog table) is found too."""
    import json

    found, nodes = set(), json.loads(plan) if isinstance(plan, str) else plan
    stack = list(nodes)
    while stack:
        node = stack.pop()
        node = node.get("Plan", node)
        if "Relation Name" in node:
            found.add((node.get("Schema", ""), node["Relation Name"]))
        stack.extend(node.get("Plans", []))  # every child: joins, subqueries and init plans alike
    return found
