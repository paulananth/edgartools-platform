"""A silver table built from other silver tables by the query its spec declares (`build`), as data.

The declaration names no database and holds no SQL text, so a build reads only what it declares. The engine evaluates
it (`source_contract.Derivation`), one partition at a time: this module reads each declared table for a batch of
partitions through the store's own code, sends the engine each partition's rows, and lands the rows it returns.
`build` holds:

- `reads`: the silver tables it reads;
- `partition`: the column every read holds, whose values the engine evaluates one at a time (a build that would compare
  two partitions is refused when it is checked);
- `values`: named single values (`type`, `value`) and small tables (`columns`, `rows`), each typed by a logical type; a
  spec file may take one from a rules file beside it (`from: {file, at}`), read when the spec file is, so the registered
  spec holds the values themselves;
- `lookups`: named fields of each key's master, read from MDM by the key's Dataset Contract (`source_code`), for the
  keys a column of a read table holds (`keys: {table, column}`); its rows are `key` and each field, as text;
- `steps`: named queries, each reading the reads, values, lookups and earlier steps; a step that builds on its own rows
  is `recursive: {start, then}`, `then` reading the step itself;
- `select`: the query that gives the table's rows, one output column for each of the table's columns, in order.

A query is `from` (`{source, as}`), `join` (a list of `{source, as, on, left}`), `where`, `group_by`, `having`,
`distinct` and `columns`: a list of one-entry mappings, each output column's name and its expression, in order (a list,
since a store's registry may keep a mapping's keys in any order). An expression is:

- `alias.column`; a bare name is a single value; a whole number, true, false or null as written; `{decimal: "0.02"}`
  and `{text: "x"}` (a binary float is refused: numbers are exact);
- `{add|sub|mul|div: [a, b, ...]}`, `{eq|ne|lt|le|gt|ge: [a, b]}`, `{and|or: [...]}`, `{not: a}`, `{is_null: a}`;
- `{case: {when: [[condition, value], ...], else: value}}`, `{cast: [a, logical type]}`;
- `{abs: a}`, `{round: [a, places]}`, `{coalesce: [...]}`, `{ln: a}` and `{exp: a}` (to 40 places);
- `{add_days: [date, days]}`, the date that many days later, and `{between: [a, low, high]}`, both ends included;
- aggregates `{sum|min|max|count|count_distinct: a}` (`count: "*"` counts rows);
- `{window: {function, args, partition_by, order_by}}`, `function` one of `WINDOWS`, `order_by` a list of
  `{asc: a}` or `{desc: a}`;
- `{exists: query}` and `{in: [a, query]}`, a query that may read the outer query's aliases.
"""

from __future__ import annotations

import copy
from decimal import Decimal
from pathlib import Path

from edgar_warehouse.control_contract import Blocked

from . import spec as specs

BUILD = {"reads", "partition", "steps", "select"}
BUILD_OPTIONAL = {"values", "lookups"}
LOOKUP = {"source_code", "fields", "keys"}
QUERY = {"from", "columns"}
QUERY_OPTIONAL = {"join", "where", "group_by", "having", "distinct"}
ARITHMETIC = ("add", "sub", "mul", "div")
COMPARE = ("eq", "ne", "lt", "le", "gt", "ge")
AGGREGATES = ("sum", "min", "max", "count", "count_distinct")
UNARY = ("not", "is_null", "abs", "ln", "exp")
WINDOWS = ("row_number", "rank", "lag", "lead", "sum", "min", "max", "count")


def _name(value) -> bool:
    return isinstance(value, str) and value.isidentifier() and value.islower() and len(value.encode()) <= specs.NAME_BYTES


# --- checking the declaration (no store needed) ------------------------------------------------------------------------

def check(spec: dict) -> None:
    """Refuse a build that reads anything it does not declare, or that is not one of the expressions above."""
    build = spec["build"]
    if not isinstance(build, dict) or not BUILD <= set(build) or set(build) - BUILD - BUILD_OPTIONAL:
        raise Blocked(f"A build holds {sorted(BUILD)} (and optionally {sorted(BUILD_OPTIONAL)})")
    if not _name(build["partition"]):
        raise Blocked("A build's partition is the lower-case name of the column every read holds")
    reads = build["reads"]
    if not isinstance(reads, list) or not reads or not all(_name(r) for r in reads) or len(set(reads)) != len(reads):
        raise Blocked("A build reads one or more silver tables, each named once")
    tables: dict = {r: None for r in reads}  # source -> its columns (None: a read, whose own spec names them)
    scalars: set = set()
    for name, value in (build.get("values") or {}).items():
        _unique(name, tables, scalars)
        if _value(name, value):
            tables[name] = [c["name"] for c in value["columns"]]
        else:
            scalars.add(name)
    for name, lookup in (build.get("lookups") or {}).items():
        _unique(name, tables, scalars)
        _lookup(name, lookup, reads)
        tables[name] = ["key", *lookup["fields"]]
    steps = build["steps"]
    if not isinstance(steps, list):
        raise Blocked("A build's steps are a list of {name, query} or {name, recursive: {start, then}}")
    used: set = set()
    for step in steps:
        if not isinstance(step, dict) or set(step) not in ({"name", "query"}, {"name", "recursive"}):
            raise Blocked(f"A step holds its name and a query, or its name and recursive: {step!r}")
        name = step["name"]
        _unique(name, tables, scalars)
        if "query" in step:
            tables[name] = _query(step["query"], tables, scalars, {}, used)
            continue
        recursive = step["recursive"]
        if not isinstance(recursive, dict) or set(recursive) != {"start", "then"}:
            raise Blocked(f"Step {name}: recursive holds start and then")
        tables[name] = _query(recursive["start"], tables, scalars, {}, used)
        if _query(recursive["then"], tables, scalars, {}, used) != tables[name]:
            raise Blocked(f"Step {name}: then gives the columns start gives, in order")
    columns = _query(build["select"], tables, scalars, {}, used)
    if columns != [c["name"] for c in spec["columns"]]:
        raise Blocked(f"The build's select gives {columns}; the table's columns are {[c['name'] for c in spec['columns']]}")
    unused = (set(reads) | set(build.get("values") or {}) | set(build.get("lookups") or {})) - used
    if unused:
        raise Blocked(f"A build declares what it never reads: {sorted(unused)}")


def _unique(name, tables: dict, scalars: set) -> None:
    if not _name(name) or name in tables or name in scalars:
        raise Blocked(f"A build names {name!r} once: a read, a value, a lookup and a step each have their own lower-case name")


def _query(query, tables: dict, scalars: set, outer: dict, used: set) -> list[str]:
    """The query's output columns; refuses a source, alias or column it does not know."""
    if not isinstance(query, dict) or not QUERY <= set(query) or set(query) - QUERY - QUERY_OPTIONAL:
        raise Blocked(f"A query holds {sorted(QUERY)} (and optionally {sorted(QUERY_OPTIONAL)}): {query!r}")
    aliases = dict(outer)
    for item in [query["from"], *(query.get("join") or [])]:
        keys = {"source", "as"} if item is query["from"] else {"source", "as", "on"}
        if not isinstance(item, dict) or not keys <= set(item) or set(item) - keys - {"left"} \
                or not isinstance(item.get("left", False), bool):
            raise Blocked(f"A source holds {sorted(keys)}, and a join may say left: true: {item!r}")
        if item["source"] not in tables:
            raise Blocked(f"A query reads {item['source']!r}, which is none of the build's reads, values, lookups or "
                          "earlier steps")
        if not _name(item["as"]) or (item["as"] in aliases and item["as"] not in outer):
            raise Blocked(f"A query names each alias once: {item['as']!r}")
        used.add(item["source"])
        aliases[item["as"]] = tables[item["source"]]
    for item in query.get("join") or []:
        _expression(item["on"], aliases, scalars, tables, used)
    for part in ("where", "having"):
        if part in query:
            _expression(query[part], aliases, scalars, tables, used)
    for expression in query.get("group_by") or []:
        _expression(expression, aliases, scalars, tables, used)
    if "distinct" in query and query["distinct"] is not True:
        raise Blocked("distinct is true, or left out")
    columns = _columns(query)
    for expression in columns.values():
        _expression(expression, aliases, scalars, tables, used)
    return list(columns)


def _columns(query: dict) -> dict:
    """A query's output columns, name -> expression, in order: `columns` is a list of one-entry mappings."""
    columns = query["columns"]
    if not isinstance(columns, list) or not columns or not all(isinstance(c, dict) and len(c) == 1 for c in columns):
        raise Blocked("A query's columns are a list, each entry one output column's name and its expression")
    found = {name: expression for column in columns for name, expression in column.items()}
    if len(found) != len(columns) or not all(_name(c) for c in found):
        raise Blocked(f"A query names each output column once, in lower-case: {list(found)}")
    return found


def _expression(node, aliases: dict, scalars: set, tables: dict, used: set) -> None:
    def each(items):
        for item in items:
            _expression(item, aliases, scalars, tables, used)

    if node is None or isinstance(node, bool) or type(node) is int:
        return
    if isinstance(node, str):
        if "." in node:
            alias, column = node.split(".", 1)
            if alias not in aliases:
                raise Blocked(f"{node!r} names alias {alias!r}, which the query does not read")
            if aliases[alias] is not None and column not in aliases[alias]:
                raise Blocked(f"{node!r}: {alias} holds {aliases[alias]}")
            return
        if node not in scalars:
            raise Blocked(f"{node!r} is no single value of the build: a column is written alias.column")
        used.add(node)
        return
    if not isinstance(node, dict) or len(node) != 1:
        raise Blocked(f"An expression is a column, a value, or one operation: {node!r}")
    (op, arg), = node.items()
    if op == "decimal":
        if not isinstance(arg, str) or not _exact(arg):
            raise Blocked(f"decimal is a finite number written as text, {{decimal: '0.02'}}: {arg!r}")
    elif op == "text":
        if not isinstance(arg, str):
            raise Blocked("text is written as text")
    elif op in ARITHMETIC or op in ("and", "or", "coalesce"):
        if not isinstance(arg, list) or len(arg) < 2:
            raise Blocked(f"{op} takes two or more expressions")
        each(arg)
    elif op == "add_days":
        if not isinstance(arg, list) or len(arg) != 2:
            raise Blocked("add_days takes a date and a number of days")
        each(arg)
    elif op == "between":
        if not isinstance(arg, list) or len(arg) != 3:
            raise Blocked("between takes a value, a low and a high")
        each(arg)
    elif op in COMPARE or op == "round":
        if not isinstance(arg, list) or len(arg) != 2:
            raise Blocked(f"{op} takes two expressions")
        each(arg)
    elif op in UNARY or op in AGGREGATES:
        if not (op == "count" and arg == "*"):
            _expression(arg, aliases, scalars, tables, used)
    elif op == "cast":
        if not isinstance(arg, list) or len(arg) != 2 or not isinstance(arg[1], str):
            raise Blocked("cast takes an expression and a logical type")
        specs.postgres_type(arg[1])  # refuses an unknown logical type
        _expression(arg[0], aliases, scalars, tables, used)
    elif op == "case":
        if not isinstance(arg, dict) or set(arg) - {"when", "else"} or not arg.get("when") \
                or not all(isinstance(w, list) and len(w) == 2 for w in arg["when"]):
            raise Blocked("case holds when (a list of [condition, value]) and optionally else")
        each([part for pair in arg["when"] for part in pair])
        _expression(arg.get("else"), aliases, scalars, tables, used)
    elif op == "window":
        if not isinstance(arg, dict) or arg.get("function") not in WINDOWS \
                or set(arg) - {"function", "args", "partition_by", "order_by"}:
            raise Blocked(f"window holds function (one of {WINDOWS}), args, partition_by and order_by")
        each(arg.get("args") or [])
        each(arg.get("partition_by") or [])
        for order in arg.get("order_by") or []:
            if not isinstance(order, dict) or len(order) != 1 or next(iter(order)) not in ("asc", "desc"):
                raise Blocked("An order is {asc: expression} or {desc: expression}")
            _expression(next(iter(order.values())), aliases, scalars, tables, used)
    elif op == "exists":
        _query(arg, tables, scalars, aliases, used)
    elif op == "in":
        if not isinstance(arg, list) or len(arg) != 2 or len(_query(arg[1], tables, scalars, aliases, used)) != 1:
            raise Blocked("in takes an expression and a query of one column")
        _expression(arg[0], aliases, scalars, tables, used)
    else:
        raise Blocked(f"{op!r} is no operation a build knows")


def _value(name: str, value) -> bool:
    """Check a declared value; True when it is a table."""
    if not isinstance(value, dict):
        raise Blocked(f"Value {name} holds its type and value, or its columns and rows")
    if "from" in value:
        raise Blocked(f"Value {name} is read from its file when the spec file is read: register the spec from its file")
    if set(value) == {"type", "value"}:
        specs.postgres_type(value["type"])
        _cell(value["value"], name)
        return False
    if set(value) != {"columns", "rows"} or not isinstance(value["columns"], list) or not value["columns"] \
            or not isinstance(value["rows"], list):
        raise Blocked(f"Value {name} holds type and value, or columns and rows")
    for column in value["columns"]:
        if not isinstance(column, dict) or set(column) != {"name", "type"} or not _name(column["name"]):
            raise Blocked(f"Value {name}: a column holds its name and type")
        specs.postgres_type(column["type"])
    for row in value["rows"]:
        if not isinstance(row, list) or len(row) != len(value["columns"]):
            raise Blocked(f"Value {name}: a row holds one cell a column")
        for cell in row:
            _cell(cell, name)
    return True


def _exact(text) -> bool:
    """Whether text is a finite decimal number (never NaN or an infinity)."""
    from decimal import InvalidOperation

    try:
        return Decimal(text).is_finite()
    except (InvalidOperation, TypeError, ValueError):
        return False


def _cell(cell, name: str) -> None:
    """A cell is exact: a binary float or a non-finite decimal is refused (write a decimal as text, `'0.02'`)."""
    if not (cell is None or isinstance(cell, (str, int, bool)) or (isinstance(cell, Decimal) and cell.is_finite())):
        raise Blocked(f"Value {name}: a cell is text, a whole number, an exact decimal, true or false, or empty")


def _lookup(name: str, lookup, reads: list) -> None:
    if not isinstance(lookup, dict) or set(lookup) != LOOKUP:
        raise Blocked(f"A lookup holds {sorted(LOOKUP)}: {name!r}")
    if not isinstance(lookup["source_code"], str) or not lookup["source_code"]:
        raise Blocked(f"Lookup {name}: source_code names the Dataset Contract whose record key the column holds")
    fields = lookup["fields"]
    if not isinstance(fields, list) or not fields or not all(_name(f) for f in fields) or "key" in fields:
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


# --- compiling it for a store ---------------------------------------------------------------------------------------

def statement(spec: dict, reads: dict[str, dict], dialect: str, found: dict[str, dict[str, dict]] | None = None):
    """The build as one SQLAlchemy statement for `dialect`. `reads` holds each read table's registered spec; `found`
    each lookup's rows (key -> {field: value})."""
    from sqlalchemy import (String, Text, and_, case, cast, exists, false, func, literal, not_, null, or_, select, true,
                            union_all)

    from .tables import data_table, logical_type

    build, found = spec["build"], found or {}
    tables, scalars = {}, {}
    for name in build["reads"]:
        tables[name] = data_table(reads[name], dialect)

    def cast_type(logical):
        """The type a cast names: a text cast is a plain string, since a store refuses a column's collation in a cast."""
        kind = logical_type(logical, dialect)
        return String() if isinstance(kind, Text) else kind

    def typed(cell, logical):
        kind = cast_type(logical)
        if cell is None:
            return cast(null(), kind)
        return cast(literal(cell if isinstance(cell, (bool, int)) else str(cell)), kind)

    def rows_of(name, columns, rows):
        if not rows:
            return select(*[typed(None, c["type"]).label(c["name"]) for c in columns]).where(false()).subquery(name)
        selects = [select(*[typed(cell, c["type"]).label(c["name"]) for cell, c in zip(row, columns)]) for row in rows]
        return (selects[0] if len(selects) == 1 else union_all(*selects)).subquery(name)

    for name, value in (build.get("values") or {}).items():
        if "type" in value:
            scalars[name] = typed(value["value"], value["type"])
        else:
            tables[name] = rows_of(name, value["columns"], value["rows"])
    for name, lookup in (build.get("lookups") or {}).items():
        columns = [{"name": "key", "type": "VARCHAR"}] + [{"name": f, "type": "VARCHAR"} for f in lookup["fields"]]
        rows = [[key, *[None if body.get(f) is None else str(body[f]) for f in lookup["fields"]]]
                for key, body in sorted(found.get(name, {}).items())]
        tables[name] = rows_of(name, columns, rows)

    named = iter(range(1, 1 << 62))

    def aliased(item):
        """A use of a source under its declared alias; its SQL name is made unique, since one step read twice (its
        recursive part and a later query) must not share a name."""
        return tables[item["source"]].alias(f"{item['as']}_{next(named)}")

    def query(q, outer):
        aliases = dict(outer)
        first = q["from"]
        joined = aliases[first["as"]] = aliased(first)
        for item in q.get("join") or []:
            aliases[item["as"]] = aliased(item)
        for item in q.get("join") or []:
            joined = joined.join(aliases[item["as"]], expression(item["on"], aliases), isouter=bool(item.get("left")))
        sel = select(*[expression(e, aliases).label(name) for name, e in _columns(q).items()]).select_from(joined)
        if "where" in q:
            sel = sel.where(expression(q["where"], aliases))
        if q.get("group_by"):
            sel = sel.group_by(*[expression(e, aliases) for e in q["group_by"]])
        if "having" in q:
            sel = sel.having(expression(q["having"], aliases))
        return sel.distinct() if q.get("distinct") else sel

    def expression(node, aliases):
        if node is None:
            return null()
        if isinstance(node, bool):
            return true() if node else false()
        if type(node) is int:
            return literal(node)
        if isinstance(node, str):
            if "." in node:
                alias, column = node.split(".", 1)
                if column not in aliases[alias].c:  # a read's columns are its registered spec's, known only here
                    raise Blocked(f"{node!r}: {alias} holds {list(aliases[alias].c.keys())}")
                return aliases[alias].c[column]
            return scalars[node]
        (op, arg), = node.items()
        if op == "decimal":
            return literal(Decimal(arg))
        if op == "text":
            return literal(arg)
        if op in ARITHMETIC:
            values = [expression(a, aliases) for a in arg]
            out = values[0]
            for v in values[1:]:
                out = {"add": out + v, "sub": out - v, "mul": out * v, "div": out / v}[op]
            return out
        if op in COMPARE:
            a, b = (expression(x, aliases) for x in arg)
            return {"eq": a == b, "ne": a != b, "lt": a < b, "le": a <= b, "gt": a > b, "ge": a >= b}[op]
        if op in ("and", "or"):
            return (and_ if op == "and" else or_)(*[expression(a, aliases) for a in arg])
        if op == "not":
            return not_(expression(arg, aliases))
        if op == "is_null":
            return expression(arg, aliases).is_(None)
        if op in ("abs", "ln", "exp"):
            return getattr(func, op)(expression(arg, aliases))
        if op == "round":
            return func.round(expression(arg[0], aliases), expression(arg[1], aliases))
        if op == "add_days":
            return _AddDays(expression(arg[0], aliases), expression(arg[1], aliases))
        if op == "between":
            return expression(arg[0], aliases).between(expression(arg[1], aliases), expression(arg[2], aliases))
        if op == "coalesce":
            return func.coalesce(*[expression(a, aliases) for a in arg])
        if op == "cast":
            return cast(expression(arg[0], aliases), cast_type(arg[1]))
        if op == "case":
            whens = [(expression(c, aliases), expression(v, aliases)) for c, v in arg["when"]]
            return case(*whens, else_=expression(arg.get("else"), aliases))
        if op == "count" and arg == "*":
            return func.count()
        if op == "count_distinct":
            return func.count(expression(arg, aliases).distinct())
        if op in AGGREGATES:
            return getattr(func, op)(expression(arg, aliases))
        if op == "window":
            call = getattr(func, arg["function"])(*[expression(a, aliases) for a in arg.get("args") or []])
            order = [expression(o["desc"], aliases).desc() if "desc" in o else expression(o["asc"], aliases)
                     for o in arg.get("order_by") or []]
            return call.over(partition_by=[expression(p, aliases) for p in arg.get("partition_by") or []] or None,
                             order_by=order or None)
        if op == "exists":
            return exists(query(arg, aliases))
        if op == "in":
            return expression(arg[0], aliases).in_(query(arg[1], aliases))
        raise Blocked(f"{op!r} is no operation a build knows")

    for step in build["steps"]:
        if "query" in step:
            tables[step["name"]] = query(step["query"], {}).cte(step["name"])
            continue
        start = query(step["recursive"]["start"], {}).cte(step["name"], recursive=True)
        tables[step["name"]] = start  # `then` reads the step itself
        tables[step["name"]] = start.union_all(query(step["recursive"]["then"], {}))
    return query(build["select"], {})


def _add_days_construct():
    """`add_days` as SQLAlchemy builds it: each store spells a date plus a number of days its own way (standard SQL
    multiplies a day's interval; a MySQL date plus a number is a number, not a date)."""
    from sqlalchemy import Date
    from sqlalchemy.ext.compiler import compiles
    from sqlalchemy.sql.expression import FunctionElement

    class AddDays(FunctionElement):
        type = Date()
        inherit_cache = True

    @compiles(AddDays)
    def _standard(element, compiler, **kw):
        day, days = list(element.clauses)
        return f"CAST({compiler.process(day, **kw)} + {compiler.process(days, **kw)} * INTERVAL '1' DAY AS DATE)"

    @compiles(AddDays, "mysql")
    def _mysql(element, compiler, **kw):
        day, days = list(element.clauses)
        return f"DATE_ADD({compiler.process(day, **kw)}, INTERVAL {compiler.process(days, **kw)} DAY)"

    return AddDays


_AddDays = _add_days_construct()


# --- running it ------------------------------------------------------------------------------------------------------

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


PARTITIONS = 500  # the partitions read in one round trip a read


_EXACT = {"UBIGINT", "HUGEINT", "UHUGEINT"}  # whole numbers wider than 64 bits, read as exact decimals
_DATED = {"DATE", "TIME", "TIMESTAMP", "TIMESTAMP WITH TIME ZONE"}


def _sending(logical: str):
    """How a cell of a logical type is sent to the engine: an exact number or a date as text, never a binary float;
    None where the cell is sent as read."""
    from datetime import date, time

    compact = " ".join(logical.split())
    if compact in _EXACT or compact.replace(" ", "").startswith("DECIMAL("):
        return lambda v: format(v, "f") if isinstance(v, Decimal) else v
    if compact in _DATED:
        return lambda v: v.isoformat() if isinstance(v, (date, time)) else v
    if compact == "BLOB":
        return lambda v: None if v is None else bytes(v).hex()
    return None


def plan(spec: dict, reads: dict[str, dict], found: dict[str, dict[str, dict]]) -> dict:
    """What the engine evaluates: the build (values read in), each read's columns, each lookup's rows and the table's
    columns and key."""
    columns = lambda s: [{"name": c["name"], "type": c["type"]} for c in s["columns"]]
    lookups = {name: [[key, *[None if body.get(f) is None else str(body[f]) for f in lookup["fields"]]]
                      for key, body in sorted(found.get(name, {}).items())]
               for name, lookup in (spec["build"].get("lookups") or {}).items()}
    return {"build": spec["build"], "reads": {name: columns(r) for name, r in reads.items()}, "lookups": lookups,
            "columns": columns(spec), "key": spec["key"]}


def evaluate(silver_engine, spec: dict, reads: dict[str, dict], found: dict[str, dict[str, dict]] | None = None):
    """The table's rows, partition by partition: each read is read for a batch of partitions, in its key's order."""
    from sqlalchemy import select

    from edgar_warehouse.rules.source_engine import DerivationEngine

    from .tables import data_table

    engine = DerivationEngine(plan(spec, reads, found or {}))
    partition, dialect = engine.partition, silver_engine.dialect.name
    tables = {name: data_table(r, dialect) for name, r in reads.items()}
    sent = dict(engine.read_columns)  # the columns the build names, and the partition
    types = {name: {c["name"]: c["type"] for c in r["columns"]} for name, r in reads.items()}
    senders = {name: [_sending(types[name][c]) for c in sent[name]] for name in tables}
    names = [c["name"] for c in spec["columns"]]
    with silver_engine.connect() as conn:
        found = {k for t in tables.values() for k in conn.scalars(select(t.c[partition]).distinct())}
    keys = sorted(found - {None})
    batches = [keys[start:start + PARTITIONS] for start in range(0, len(keys), PARTITIONS)]
    if None in found:
        batches.append([None])  # the rows with no partition value are one partition, as SQL reads them
    for batch in batches:
        held: dict = {key: {name: [] for name in tables} for key in batch}
        with silver_engine.connect() as conn:
            for name, t in tables.items():
                order = [t.c[k] for k in reads[name]["key"]]
                at = sent[name].index(partition)
                send = senders[name]
                within = t.c[partition].is_(None) if batch == [None] else t.c[partition].in_(batch)
                query = select(*[t.c[c] for c in sent[name]]).where(within).order_by(t.c[partition], *order)
                for row in conn.execute(query):
                    held[row[at]][name].append([v if f is None else f(v) for f, v in zip(send, row)])
        for key in batch:
            for row in engine.evaluate(held[key]):
                yield dict(zip(names, row))


def run(silver_engine, mdm_engine, sink, table: str) -> dict:
    """Build `table` from its registered spec's `build`, evaluated by the engine, and land its rows through the writer."""
    from sqlalchemy import select

    from .tables import data_table
    from .writer import land

    spec = sink.spec(table)
    if not spec.get("build"):
        raise Blocked(f"silver.{table} declares no build")
    dialect = silver_engine.dialect.name
    reads = {name: sink.spec(name) for name in spec["build"]["reads"]}
    found = {}
    for name, lookup in (spec["build"].get("lookups") or {}).items():
        if mdm_engine is None:
            raise Blocked(f"silver.{table} reads its keys' masters ({name}): source the loader file, which names MDM")
        column = data_table(reads[lookup["keys"]["table"]], dialect).c[lookup["keys"]["column"]]
        with silver_engine.connect() as conn:
            held = set(conn.scalars(select(column).distinct()))
        found[name] = masters(mdm_engine, lookup["source_code"], held, lookup["fields"])
    return land(sink, table, evaluate(silver_engine, spec, reads, found))
