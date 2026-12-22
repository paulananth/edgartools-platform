"""A silver table spec (docs/specs/profiling/findings.md section 6), checked before
any table is made from it.

The spec does not depend on the store: types are the logical types profiling
reports, each a store-neutral silver type (`SILVER_TYPES` here) that each store maps to its own.
"""

from __future__ import annotations

import re

from bezalel.control_contract import Blocked

from .checks import check as check_quality

KEYS = {"table", "grain", "columns", "key", "links", "time", "partition", "load_mode", "why"}
OPTIONAL = {"definition", "dq_checks", "dq_review", "may_be_empty", "master_columns", "master_through", "holds_no_master", "build",
            "indexes"}
COLUMN_KEYS = {"name", "type", "nullable", "definition", "source", "sensitivity"}
REVIEW_KEYS = {"profiled", "rows", "findings"}
LINK_KEYS = {"columns", "kinds", "source_code", "identifier", "venue", "to_part", "source_key", "inclusion"}
# What builds the table: a spec that differs from the registered one only outside these (its links, its words) is
# the same table (operator, 2026-11-28: "Compare table shape (Recommended)").
COLUMN_SHAPE = ("name", "type", "nullable")
LOAD_MODES = ("append", "upsert", "snapshot")
LOADED_AT = "loaded_at"  # the as-at column the writer adds when no source column holds it
NAME_BYTES = 63  # PostgreSQL cuts longer names silently; two long names could become one

# Profiling's logical types (DuckDB's names) and the store-neutral silver type each lands
# as. Integers are never narrower than BIGINT (CLAUDE.md, schema conventions);
# an integer wider than BIGINT keeps every digit as numeric. Nested values are json.
SILVER_TYPES = {
    "BOOLEAN": "boolean",
    "TINYINT": "bigint", "SMALLINT": "bigint", "INTEGER": "bigint", "BIGINT": "bigint",
    "UTINYINT": "bigint", "USMALLINT": "bigint", "UINTEGER": "bigint",
    "UBIGINT": "numeric(20,0)", "HUGEINT": "numeric(39,0)", "UHUGEINT": "numeric(39,0)",
    "FLOAT": "double", "DOUBLE": "double",
    "VARCHAR": "text", "UUID": "uuid", "BLOB": "binary",
    "DATE": "date", "TIME": "time", "TIMESTAMP": "timestamp",
    "TIMESTAMP WITH TIME ZONE": "timestamp with time zone", "INTERVAL": "interval",
    "JSON": "json",
}
_DECIMAL = re.compile(r"^DECIMAL\((\d+),(\d+)\)$")
_POSITIONAL = re.compile(r"^(value|year|amount|cell|col|column|field|item|attr|attribute|data|text|flag)_?\d+(_[a-z_]+)?$|_(mon|month)_?\d+$")
_NESTED = re.compile(r"^(STRUCT|MAP|UNION)\(|\[\d*\]$")


def silver_type(logical: str) -> str:
    """The store-neutral silver type a logical type lands as; an unknown type is refused, never read as text."""
    found = SILVER_TYPES.get(logical)
    if found:
        return found
    decimal = _DECIMAL.match(logical.replace(" ", ""))
    if decimal:
        return f"numeric({decimal[1]},{decimal[2]})"
    if _NESTED.search(logical):
        return "json"
    raise Blocked(f"No silver type for {logical!r}: name the logical type in the spec")


def review_problems(review) -> list[str]:
    """Why a `dq_review` is not whole; none when it is. A review stands in for a check on a table whose profile found no defect."""
    if not isinstance(review, dict) or set(review) != REVIEW_KEYS:
        return [f"dq_review holds {sorted(REVIEW_KEYS)} and nothing else"]
    found = []
    if not isinstance(review["profiled"], str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", review["profiled"]):
        found.append("dq_review profiled is the day the profile was read, YYYY-MM-DD")
    if type(review["rows"]) is not int or review["rows"] < 0:
        found.append("dq_review rows is the whole number of rows profiled")
    if review["findings"] != 0 or type(review["findings"]) is not int:
        found.append("dq_review findings is 0: a defect the profile measured is carried by a check")
    return found


def check(spec: dict) -> dict:
    """The spec, checked: every key the format names, real types, names a store
    keeps apart, links that name their master, and a load mode. Refuses with Blocked."""
    if not isinstance(spec, dict) or not KEYS <= set(spec) or set(spec) - KEYS - OPTIONAL:
        raise Blocked(f"A silver table spec holds {sorted(KEYS)} (and optionally {sorted(OPTIONAL)})")
    _name(spec["table"], "table")
    if "dq_review" in spec and review_problems(spec["dq_review"]):
        raise Blocked(review_problems(spec["dq_review"])[0])
    for field in ("grain", "why"):
        _words(spec[field], field, required=True)
    _words(spec.get("definition"), "definition")
    columns = spec["columns"]
    if not isinstance(columns, list) or not columns:
        raise Blocked("A silver table spec names at least one column")
    names = []
    for column in columns:
        if not isinstance(column, dict) or not {"name", "type", "nullable"} <= set(column) or set(column) - COLUMN_KEYS:
            raise Blocked(f"A column holds name, type and nullable, and only {sorted(COLUMN_KEYS)}: {column!r}")
        names.append(_name(column["name"], "column"))
        if _POSITIONAL.search(column["name"]):
            raise Blocked(f"Column {column['name']} is named by its position: name it for its meaning "
                          "(a number cell of a row becomes a row with its own year and amount)")
        if not isinstance(column["type"], str):
            raise Blocked(f"Column {column['name']}: type is a logical type name")
        silver_type(column["type"])
        for field in ("definition", "source"):
            _words(column.get(field), f"column {column['name']} {field}")
        if column.get("sensitivity") not in (None, "none", "personal", "sensitive_personal"):
            raise Blocked(f"Column {column['name']}: sensitivity is none, personal or sensitive_personal")
        if not isinstance(column["nullable"], bool):
            raise Blocked(f"Column {column['name']}: nullable is true or false")
    key = spec["key"]
    if not isinstance(key, list) or not key or not set(key) <= set(names) or len(set(key)) != len(key):
        raise Blocked(f"The key names one or more of the spec's columns, each once: {key!r}")
    if any(_column(spec, k)["nullable"] for k in key):
        raise Blocked("A key column is never empty: mark it nullable false")
    if spec["load_mode"] not in LOAD_MODES:
        raise Blocked(f"load_mode is one of {LOAD_MODES}")
    if "may_be_empty" in spec and (spec["may_be_empty"] is not True or spec["load_mode"] != "snapshot"):
        raise Blocked("may_be_empty is true, and only on a snapshot: a snapshot of a list its parent owns "
                      "is empty when the parent has none")
    added = []
    for link in spec["links"] or []:
        if not isinstance(link, dict) or not {"columns", "kinds", "source_key"} <= set(link) \
                or set(link) - LINK_KEYS:
            raise Blocked(f"A link holds columns, kinds, source_code or identifier, and source_key: {link!r}")
        finds = [link.get(by) for by in ("source_code", "identifier") if link.get(by) is not None]
        kinds = link["kinds"]
        if not isinstance(kinds, list) or not kinds or not all(isinstance(k, str) and k for k in kinds) \
                or len(set(kinds)) != len(kinds) or len(finds) != 1 or not isinstance(finds[0], str) or not finds[0]:
            raise Blocked(f"Link on {link['source_key']}: name the master's kinds and either the Dataset Contract whose "
                          "record key the column holds (source_code) or the identifier the master holds (identifier)")
        if "venue" in link and (not link.get("identifier") or link["venue"] not in names):
            raise Blocked(f"Link on {link['source_key']}: venue names the column holding the row's exchange, "
                          "for a link found by an identifier")
        if link["columns"] != [link["source_key"]] or link["source_key"] not in names:
            raise Blocked(f"A link points from one column of the spec, its source key: {link!r}")
        if link.get("inclusion") is not None and not (isinstance(link["inclusion"], (int, float))
                                                      and not isinstance(link["inclusion"], bool)
                                                      and 0 <= link["inclusion"] <= 1):
            raise Blocked(f"Link on {link['source_key']}: inclusion is a share from 0 to 1")
    ways = [bool(spec["links"]), bool(spec.get("master_columns")), bool(spec.get("master_through")),
            spec.get("holds_no_master") is True]
    if sum(ways) != 1:
        raise Blocked("A table finds its master exactly one way: links (a key found in master_binding), master_columns "
                      "(columns that hold master ids) or master_through (the table whose key it carries), or says it "
                      "holds_no_master (a table of records no master holds, or a control table such as the change list)")
    for column in spec.get("master_columns") or []:
        if column not in names:
            raise Blocked(f"master_columns names a column of the spec: {column!r}")
    if "master_through" in spec and not (isinstance(spec["master_through"], str) and spec["master_through"]):
        raise Blocked("master_through names the table whose key this table carries")
    check_quality(spec, names)
    time = spec["time"]
    if not isinstance(time, dict) or set(time) != {"as_of", "as_at", "event_time"} or not time["as_at"]:
        raise Blocked("time holds as_of, as_at and event_time; as_at is always named")
    for role in ("as_of", "event_time"):
        if time[role] is not None and time[role] not in names:
            raise Blocked(f"time.{role} names a column of the spec: {time[role]!r}")
    if time["as_at"] not in names:
        if time["as_at"] != LOADED_AT:
            raise Blocked(f"time.as_at names a column of the spec, or {LOADED_AT!r}, which the writer adds")
        added.append(LOADED_AT)
    every = names + added
    if len(set(every)) != len(every):
        raise Blocked(f"Two columns of the table share a name: {sorted(n for n in every if every.count(n) > 1)}")
    if not isinstance(spec["partition"], list) or not set(spec["partition"]) <= set(names):
        raise Blocked("partition names columns of the spec")
    if "indexes" in spec:
        _indexes(spec, names)
    return spec


def _indexes(spec: dict, names: list[str]) -> None:
    """Each index lists columns of the spec. One the key, the partition or another index already leads with is refused on
    every store, so a spec means the same on each."""
    declared = spec["indexes"]
    if not isinstance(declared, list) or not all(isinstance(index, list) and index for index in declared):
        raise Blocked("indexes is a list, each index a list of column names")
    for position, index in enumerate(declared):
        if not all(isinstance(name, str) and name in names for name in index) or len(set(index)) != len(index):
            raise Blocked(f"An index names columns of the spec, each once: {index!r}")
        if any(other[:len(index)] == index for other in (spec["key"], spec["partition"], *declared[:position], *declared[position + 1:])):
            raise Blocked(f"The key, the partition or another index already leads with the index {index!r}")


def columns(spec: dict) -> list[str]:
    """Every column of the table: the spec's columns, and loaded_at when added. A linked master is found by a join on master_binding, so no column is added for its id."""
    return [c["name"] for c in spec["columns"]] + added_time(spec)


def shape(spec: dict) -> dict:
    """What builds the spec's table: its columns' names, types and nullability, key, partition and as-at column. Links,
    words, DQ checks and the load mode build no table: two specs of one shape are one table."""
    return {"table": spec["table"], "columns": [{k: c[k] for k in COLUMN_SHAPE} for c in spec["columns"]],
            "key": spec["key"], "partition": spec["partition"],
            "as_at": spec["time"]["as_at"]}


def without_indexes(spec: dict) -> dict:
    """What decides the table's rows: an index only finds them, so adding one rebuilds nothing and processes no file again."""
    return {name: value for name, value in spec.items() if name != "indexes"}


# What a landing never reads of a spec: its words, its review, its indexes, and how a query finds a row's master.
NOT_LANDED = frozenset({"why", "definition", "grain", "dq_review", "indexes", "links", "master_columns", "master_through",
                        "holds_no_master"})


def landed(spec: dict) -> dict:
    """What a landing writes the table by: its columns' shape, key, load mode and checks, without a word about them."""
    return {**{name: value for name, value in spec.items() if name not in NOT_LANDED},
            "columns": [{name: column[name] for name in COLUMN_SHAPE} for column in spec["columns"]],
            "dq_checks": [{name: value for name, value in check.items() if name != "why"}
                          for check in spec.get("dq_checks") or []]}


def describe_link(link: dict) -> str:
    """How a link finds its master, in words: the record key of a Dataset Contract, or an identifier."""
    kinds = " or ".join(link["kinds"])
    if link.get("identifier"):
        venue = f", by the venue in `{link['venue']}` when several hold it" if link.get("venue") else ""
        return f"the {kinds} that alone holds `{link['source_key']}` as its {link['identifier']} identifier{venue}"
    return f"the {kinds} whose `{link['source_code']}` record key is `{link['source_key']}`"



def added_time(spec: dict) -> list[str]:
    return [LOADED_AT] if spec["time"]["as_at"] == LOADED_AT and LOADED_AT not in [c["name"] for c in spec["columns"]] else []


def _column(spec: dict, name: str) -> dict:
    return next(c for c in spec["columns"] if c["name"] == name)


def quote(name: str) -> str:
    """A PostgreSQL identifier, written by hand: SQLAlchemy's quoting doubles `%`
    for its own parameter formatting, which statements sent as written must not."""
    return '"' + name.replace('"', '""') + '"'


def _words(value, what: str, required: bool = False) -> None:
    if (value is None and not required) or (isinstance(value, str) and value.strip()):
        return
    raise Blocked(f"{what} is plain words" + ("" if required else ", or empty"))


def _name(value, what: str) -> str:
    if not isinstance(value, str) or not value or len(value.encode()) > NAME_BYTES or "\x00" in value:
        raise Blocked(f"A {what} name is text of 1 to {NAME_BYTES} bytes: {value!r}")
    return value
