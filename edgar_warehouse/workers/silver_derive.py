"""silver.derive: a silver table built from other silver tables (ticket 169).

The unit's input names the table it writes (`silver`) and the table it reads (`reads`). A table whose spec declares its
`build` is built from that declaration (`silver_writer.derived`), and the unit names no `build`. The others name their
build (`input.keys.build`), written in Python:

- `measures`: `company_measure` from `company_line_item` (`financials.measures`),
  each company's statement format read from its Company master;
- `measure_inputs`: `company_measure_input`, the figures each measure read, from the same query.

A Python build (the measures) rebuilds its whole table: a snapshot, and the writer removes any row a delivery lacks.
A declared build in a store that holds the change list (`changed_partition`) rebuilds only the partitions it names
and lands them within those partitions; a new or changed build names every partition when it is registered. `rebuild`
builds a declared table with the tables taking its steps (`steps_of`), from one evaluation. The step
runs only when the Change Journal names a changed file.
A load that is one of several defers its builds (`deferred` in the unit's keys): the worker builds nothing, its receipt
says so, and `rebuild` builds every derived table once after the loads (`silver derive`).
The loader file's data database: its silver schema lands the rows and its MDM schema finds the master ids
a build reads (the Python builds always read it; a declared build when it has lookups). The output is a receipt naming
the table's rows and a digest of its keys; the check reads the table back and compares.
It does not recompute the query: the builds' own tests prove the arithmetic.
"""
from __future__ import annotations

import hashlib
import json


def engines():
    """The silver engine and the MDM engine (None when the duty file names no MDM store): a build may read each key's
    master."""
    from edgar_warehouse.database_connections import configured, store_engine

    return store_engine("silver"), store_engine("mdm") if configured("mdm") else None

CHECK = "silver.derived"
# build -> the table it writes; each build runs its query once and lands that one table
BUILDS = {"measures": "company_measure", "measure_inputs": "company_measure_input"}
# build -> the tables it reads; the first is the one its unit names (`reads`)
SOURCES = {"measures": ("company_line_item",), "measure_inputs": ("company_line_item",)}


def _unit(envelope: dict) -> tuple[str | None, str, str]:
    """The unit's build (None: declared in the table's spec), the table it writes and the table it reads. Its keys
    also name the tables it writes (`silver`) and reads (`reads`), which its leases hold, so they must be the build's own."""
    keys = envelope["keys"]
    build = keys.get("build")
    if build is None:
        if not keys.get("silver") or not keys.get("reads"):
            raise ValueError("silver.derive names the table it writes (silver) and the table it reads (reads)")
        return None, keys["silver"], keys["reads"]
    if build not in BUILDS:
        raise ValueError(f"silver.derive builds one of {sorted(BUILDS)}")
    if (keys.get("silver"), keys.get("reads")) != (BUILDS[build], SOURCES[build][0]):
        raise ValueError(f"silver.derive {build} writes {BUILDS[build]} and reads {SOURCES[build][0]}")
    return build, BUILDS[build], SOURCES[build][0]


def _declared(sink, table: str, reads: str) -> dict:
    """The registered spec of a table built from its declaration, which reads the unit's table."""
    spec = sink.spec(table)
    if not spec.get("build"):
        raise ValueError(f"silver.{table}'s registered spec declares no build: register its spec again (deploy-silver.sh)")
    if reads not in spec["build"]["reads"]:
        raise ValueError(f"silver.{table} reads {spec['build']['reads']}, not {reads}")
    return spec


def _silver(dialect: str, name: str, *columns: str):
    """A silver table by name, for a statement any store compiles: in the `silver` schema, or the silver database."""
    from sqlalchemy import column, table

    from edgar_warehouse.silver_writer.tables import silver_schema

    return table(name, *[column(c) for c in columns], schema=silver_schema(dialect))


def _floor(silver, sink, table: str, source: str, rows: int, *, keyed: bool) -> None:
    """A build over a source that holds rows gives rows, unless its table may be empty; and when both tables hold
    companies (`keyed`), only for companies the source holds."""
    from sqlalchemy import exists, func, select

    dialect = silver.dialect.name
    held, read = _silver(dialect, table, "company_key"), _silver(dialect, source, "company_key")
    with silver.connect() as conn:
        count = conn.execute(select(func.count()).select_from(read)).scalar()
        strangers = conn.execute(  # not exists: `not in` scans the whole source once for every row
            select(func.count(held.c.company_key.distinct())).where(
                ~exists().where(read.c.company_key == held.c.company_key))).scalar() if keyed else 0
    if count and not rows and not sink.spec(table).get("may_be_empty"):
        raise ValueError(f"silver.{table} is empty although silver.{source} holds {count} rows")
    if strangers:
        raise ValueError(f"silver.{table} holds {strangers} companies that silver.{source} does not")


def _keyed(sink, build: str | None, table: str, source: str) -> bool:
    """Whether a table and the table it reads both hold companies (`company_key`): every Python build's tables do."""
    return build is not None or all("company_key" in [c["name"] for c in sink.spec(name)["columns"]] for name in (table, source))


def _receipt(silver, sink, build: str | None, table: str) -> bytes:
    """The table as it stands: its rows and a digest of its keys (each as text)."""
    from sqlalchemy import select

    spec = sink.spec(table)
    held = _silver(silver.dialect.name, spec["table"], *spec["key"])
    with silver.connect() as conn:
        keys = sorted(tuple(None if v is None else str(v) for v in row)
                      for row in conn.execute(select(*[held.c[k] for k in spec["key"]])))
    digest = hashlib.sha256(json.dumps(keys, separators=(",", ":")).encode()).hexdigest()
    return json.dumps({"version": 1, "build": build or table, "table": spec["table"], "rows": len(keys),
                       "keys_sha256": digest}, sort_keys=True, separators=(",", ":")).encode()


def _deferred(build: str | None, table: str) -> bytes:
    """The receipt of a build left for after the loads."""
    return json.dumps({"version": 1, "build": build or table, "table": table, "deferred": True},
                      sort_keys=True, separators=(",", ":")).encode()


def _make(silver, mdm, sink, build: str | None, table: str, reads: str, every: bool = False,
          together: bool = False) -> bytes:
    """One build, checked against what it read: the receipt of the table as it stands. `together`, a declared build
    also lands the tables taking its steps (each checked by `_checked` after it)."""
    from edgar_warehouse.financials import measures
    from edgar_warehouse.silver_writer import derived

    if build is None:
        _declared(sink, table, reads)
        derived.run(silver, mdm, sink, table, together=together, every=every)
    elif mdm is None:  # a measure reads each company's statement format from its Company master
        raise ValueError("silver.derive reads each company's master: source the loader file")
    else:
        measures.build(silver, sink, lambda keys: measures.from_company(mdm, keys), table=table)
    return _checked(silver, sink, build, table, reads)


def _checked(silver, sink, build: str | None, table: str, reads: str) -> bytes:
    """The receipt of a table as it stands, refused when its build gave no rows from a source that holds rows."""
    receipt = _receipt(silver, sink, build, table)
    _floor(silver, sink, table, reads, json.loads(receipt)["rows"], keyed=_keyed(sink, build, table, reads))
    return receipt


def builds(sink) -> list[tuple[str | None, str, list[str]]]:
    """Every derived table the store registered, as (its Python build, or None when its spec declares it; the table;
    the tables it reads), each after every derived table it reads, in the order found otherwise."""
    from edgar_warehouse.silver_writer.storage import registered

    held = {row["spec"]["table"]: row["spec"] for row in registered(sink.engine)}
    pending = [(build, table, list(SOURCES[build])) for build, table in BUILDS.items()]
    pending += [(None, table, spec["build"]["reads"]) for table, spec in held.items()
                if spec.get("build") and table not in BUILDS.values()]
    pending = [item for item in pending if {item[1], *item[2]} <= set(held)]  # a store builds only the tables it registered
    ordered = []
    while pending:
        waiting = {table for _, table, _ in pending}
        ready = [item for item in pending if not set(item[2]) & (waiting - {item[1]})]
        if not ready:
            raise ValueError(f"Derived tables read each other in a cycle: {sorted(waiting)}")
        ordered += ready
        pending = [item for item in pending if item not in ready]
    return ordered


def rebuild(silver, mdm, every: bool = False) -> dict:
    """Build once each derived table that reads a table holding rows, each after the derived tables it reads: a
    declared build only the partitions its change rows name, or with `every` all of them (a damaged table rebuilt).
    Returns each built table's row count by name."""
    from sqlalchemy import select

    from edgar_warehouse.silver_writer.relational import DatabaseSink

    sink, built = DatabaseSink(silver), {}
    plan = builds(sink)
    first_read = {table: reads[0] for _, table, reads in plan}
    owner_of = {table: steps["table"] for _, table, _ in plan
                if isinstance(steps := (sink.spec(table).get("build") or {}).get("steps_of"), dict)}
    planned = {table for _, table, _ in plan}
    for build, table, reads in plan:
        if owner_of.get(table) in planned:
            continue  # built with the table whose steps it takes
        with silver.connect() as conn:
            if all(conn.execute(select(1).select_from(_silver(silver.dialect.name, read)).limit(1)).first() is None
                   for read in reads):
                continue
        takers = [taker for taker, owner in owner_of.items() if owner == table and taker in planned]
        built[table] = json.loads(_make(silver, mdm, sink, build, table, reads[0], every=every,
                                        together=bool(takers)))["rows"]
        for taker in takers:
            built[taker] = json.loads(_checked(silver, sink, None, taker, first_read[taker]))["rows"]
    return built


def execute(envelope: dict, artifacts) -> dict:
    from edgar_warehouse.silver_writer.relational import DatabaseSink

    if set(envelope["checks"]) != {CHECK}:
        raise ValueError(f"silver.derive verifies {CHECK} only")
    build, table, reads = _unit(envelope)
    if envelope["keys"].get("deferred"):
        return artifacts.put_bytes(envelope["output"], _deferred(build, table))
    silver, mdm = engines()
    try:
        return artifacts.put_bytes(envelope["output"], _make(silver, mdm, DatabaseSink(silver), build, table, reads))
    finally:
        silver.dispose()
        if mdm is not None:
            mdm.dispose()


def check(envelope: dict, artifacts) -> tuple[dict, list]:
    from edgar_warehouse.silver_writer.relational import DatabaseSink

    if envelope["candidate"]["uri"] != envelope["output"]:
        raise ValueError("Candidate URI differs from the intended output")
    build, table, reads = _unit(envelope)
    if envelope["keys"].get("deferred"):
        if artifacts.verified(envelope["candidate"]) != _deferred(build, table):
            raise ValueError("The receipt differs from a deferred build's")
        return {CHECK: True}, []
    silver, _ = engines()
    try:
        sink = DatabaseSink(silver)
        held = _receipt(silver, sink, build, table)
        if artifacts.verified(envelope["candidate"]) != held:
            raise ValueError("The receipt differs from the table silver holds")
        _floor(silver, sink, table, reads, json.loads(held)["rows"], keyed=_keyed(sink, build, table, reads))
    finally:
        silver.dispose()
    return {CHECK: True}, []
