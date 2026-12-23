"""silver.derive: a silver table built from other silver tables (ticket 169).

The unit's input names the table it writes (`silver`) and the table it reads (`reads`), and the table is built from the
`build` its spec declares (`silver_writer.derived`).
A build in a store that holds the change list (`pending_recalculation`) rebuilds only the partitions it names
and lands them within those partitions; a new or changed build names every partition when it is registered. `rebuild`
builds a declared table with the tables taking its steps (`steps_of`), from one evaluation. The step
runs only when the Change Journal names a changed file.
A load that is one of several defers its builds (`deferred` in the unit's keys): the worker builds nothing, its receipt
says so, and `rebuild` builds every derived table once after the loads (`silver derive`).
The loader file's data database: its silver schema lands the rows and its MDM schema finds the master fields
a build with lookups reads. The output is a receipt naming
the table's rows and a digest of its keys; the check reads the table back and compares.
It does not recompute the query: the builds' own tests prove the arithmetic.
"""
from __future__ import annotations

import hashlib
import json

from bezalel.workers.lanes import in_lanes


def engines():
    """The silver engine and the MDM engine (None when the duty file names no MDM store): a build may read each key's
    master."""
    from bezalel.database_connections import configured, store_engine

    return store_engine("silver"), store_engine("mdm") if configured("mdm") else None

CHECK = "silver.derived"


def _unit(envelope: dict) -> tuple[str, str]:
    """The table the unit writes and the table it reads; its leases hold both."""
    keys = envelope["keys"]
    if not keys.get("silver") or not keys.get("reads") or "build" in keys:
        raise ValueError("silver.derive names the table it writes (silver) and the table it reads (reads), and no build")
    return keys["silver"], keys["reads"]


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

    from bezalel.silver_writer.tables import silver_schema

    return table(name, *[column(c) for c in columns], schema=silver_schema(dialect))


def _floor(silver, sink, table: str, source: str, rows: int, *, keyed: bool) -> None:
    """A build over a source that holds rows gives rows, unless its table may be empty; and when both tables hold
    companies (`keyed`), only for companies the source holds."""
    from sqlalchemy import exists, func, select

    dialect = silver.dialect.name
    held, read = _silver(dialect, table, "company_key"), _silver(dialect, source, "company_key")
    with silver.connect() as conn:
        holds = conn.execute(select(1).select_from(read).limit(1)).first() is not None  # a count would read every row
        strangers = conn.execute(  # not exists: `not in` scans the whole source once for every row
            select(func.count(held.c.company_key.distinct())).where(
                ~exists().where(read.c.company_key == held.c.company_key))).scalar() if keyed else 0
    if holds and not rows and not sink.spec(table).get("may_be_empty"):
        raise ValueError(f"silver.{table} is empty although silver.{source} holds rows")
    if strangers:
        raise ValueError(f"silver.{table} holds {strangers} companies that silver.{source} does not")


def _keyed(sink, table: str, source: str) -> bool:
    """Whether a table and the table it reads both hold companies (`company_key`)."""
    return all("company_key" in [c["name"] for c in sink.spec(name)["columns"]] for name in (table, source))


def _receipt(silver, sink, table: str) -> bytes:
    """The table as it stands: its rows and a digest of its keys (each as text)."""
    from sqlalchemy import select

    spec = sink.spec(table)
    held = _silver(silver.dialect.name, spec["table"], *spec["key"])
    with silver.connect() as conn:
        keys = sorted(tuple(None if v is None else str(v) for v in row)
                      for row in conn.execute(select(*[held.c[k] for k in spec["key"]])))
    digest = hashlib.sha256(json.dumps(keys, separators=(",", ":")).encode()).hexdigest()
    return json.dumps({"version": 1, "build": table, "table": spec["table"], "rows": len(keys),
                       "keys_sha256": digest}, sort_keys=True, separators=(",", ":")).encode()


def _deferred(table: str) -> bytes:
    """The receipt of a build left for after the loads."""
    return json.dumps({"version": 1, "build": table, "table": table, "deferred": True},
                      sort_keys=True, separators=(",", ":")).encode()


def _make(silver, mdm, sink, table: str, reads: str, every: bool = False, together: bool = False) -> bytes:
    """One build, checked against what it read: the receipt of the table as it stands. `together`, the build also lands
    the tables taking its steps (each checked by `_checked` after it)."""
    from bezalel.silver_writer import derived

    _declared(sink, table, reads)
    derived.run(silver, mdm, sink, table, together=together, every=every)
    return _checked(silver, sink, table, reads)


def _checked(silver, sink, table: str, reads: str) -> bytes:
    """The receipt of a table as it stands, refused when its build gave no rows from a source that holds rows."""
    receipt = _receipt(silver, sink, table)
    _floor(silver, sink, table, reads, json.loads(receipt)["rows"], keyed=_keyed(sink, table, reads))
    return receipt


def builds(sink) -> list[tuple[str, list[str]]]:
    """Every derived table the store registered, as (the table, the tables it reads), each after every derived table it
    reads, in the order found otherwise."""
    from bezalel.silver_writer.storage import registered

    held = {row["spec"]["table"]: row["spec"] for row in registered(sink.engine)}
    pending = [(table, spec["build"]["reads"]) for table, spec in held.items() if spec.get("build")]
    pending = [item for item in pending if {item[0], *item[1]} <= set(held)]  # a store builds only the tables it registered
    ordered = []
    while pending:
        waiting = {table for table, _ in pending}
        ready = [item for item in pending if not set(item[1]) & (waiting - {item[0]})]
        if not ready:
            raise ValueError(f"Derived tables read each other in a cycle: {sorted(waiting)}")
        ordered += ready
        pending = [item for item in pending if item not in ready]
    return ordered


def rebuild(silver, mdm, every: bool = False, workers: int = 1, progress=None) -> dict:
    """Build once each derived table that reads a table holding rows, each after the derived tables it reads: a
    declared build only the partitions its change rows name, or with `every` all of them (a damaged table rebuilt).
    Builds that share one partition are built together a batch of partitions at a time (`derived.build`), the
    partitions dealt out to `workers` processes (each with engines of its own); other builds one after another.
    `progress` (a module-level function, so a process can take it) hears one line a batch. Returns each built table's
    row count by name, each checked against the table it reads."""
    from sqlalchemy import func, select

    from bezalel.silver_writer import derived
    from bezalel.silver_writer.relational import DatabaseSink

    sink = DatabaseSink(silver)
    plan = builds(sink)
    first_read = {table: reads[0] for table, reads in plan}
    owner_of = {table: steps["table"] for table, _ in plan
                if isinstance(steps := (sink.spec(table).get("build") or {}).get("steps_of"), dict)}
    planned = {table for table, _ in plan}
    tables, coming = [], set()  # a table built here holds rows by the time a build after it reads it
    for table, reads in plan:
        if owner_of.get(table) in planned:
            continue  # built with the table whose steps it takes
        with silver.connect() as conn:
            if not coming & set(reads) and all(
                    conn.execute(select(1).select_from(_silver(silver.dialect.name, read)).limit(1)).first() is None
                    for read in reads):
                continue
        tables.append(table)
        coming |= {table, *(taker for taker, owner in owner_of.items() if owner == table)}
    if not tables:
        return {}
    steps = derived.chain(sink, tables)
    derived.reachable(steps, mdm)
    if derived.batched(steps) is None:
        for table in tables:
            derived.run(silver, mdm, sink, table, together=True, every=every)
    elif (work := derived.todo(silver, sink, steps, every)) is not None:
        keys, pending, every_partition = work
        if min(workers, len(keys)) > 1:  # processes of their own; else this process, with the engines given
            shares = in_lanes(_share, ((silver.url, None if mdm is None else mdm.url), tables), keys, workers,
                              (pending, progress or _quiet))
        else:
            shares = [derived.build(silver, mdm, sink, steps, keys, pending, progress or _quiet)]
        if every_partition:
            shares.append(derived.clear(silver, sink, steps, keys, pending))
        landed: dict = {}
        for share in shares:
            derived.add(landed, share)
        derived.report_checks(landed, progress or _quiet)
    built = {}
    for one in derived.built(steps):
        with silver.connect() as conn:
            built[one["table"]] = conn.execute(select(func.count()).select_from(_silver(silver.dialect.name, one["table"]))).scalar()
        reads = first_read[one["table"]]
        _floor(silver, sink, one["table"], reads, built[one["table"]], keyed=_keyed(sink, one["table"], reads))
    return built


def _share(stores: tuple, tables: list[str], keys: list[str], pending: list, progress) -> dict:
    """Build the tables for a share of the partitions, with engines of its own on the caller's stores (`stores`: the
    silver and MDM engines' URLs, MDM's None when there is none), a process of its own when the work is dealt out: the
    change rows it answers are those naming its partitions. Returns each table's writer result by name."""
    from bezalel.database_connections import connect
    from bezalel.silver_writer import derived
    from bezalel.silver_writer.relational import DatabaseSink

    silver, mdm = (None if url is None else connect(url, url.get_backend_name()) for url in stores)
    try:
        sink, held = DatabaseSink(silver), set(keys)
        return derived.build(silver, mdm, sink, derived.chain(sink, tables), keys,
                             [row for row in pending if row[1] in held], progress)
    finally:
        silver.dispose()
        if mdm is not None:
            mdm.dispose()


def _quiet(text: str) -> None:
    """No progress lines."""


def say(text: str) -> None:
    """A progress line on standard error, which a load's log keeps."""
    import sys

    print(text, file=sys.stderr, flush=True)


def execute(envelope: dict, artifacts) -> dict:
    from bezalel.silver_writer.relational import DatabaseSink

    if set(envelope["checks"]) != {CHECK}:
        raise ValueError(f"silver.derive verifies {CHECK} only")
    table, reads = _unit(envelope)
    if envelope["keys"].get("deferred"):
        return artifacts.put_bytes(envelope["output"], _deferred(table))
    silver, mdm = engines()
    try:
        return artifacts.put_bytes(envelope["output"], _make(silver, mdm, DatabaseSink(silver), table, reads))
    finally:
        silver.dispose()
        if mdm is not None:
            mdm.dispose()


def check(envelope: dict, artifacts) -> tuple[dict, list]:
    from bezalel.silver_writer.relational import DatabaseSink

    if envelope["candidate"]["uri"] != envelope["output"]:
        raise ValueError("Candidate URI differs from the intended output")
    table, reads = _unit(envelope)
    if envelope["keys"].get("deferred"):
        if artifacts.verified(envelope["candidate"]) != _deferred(table):
            raise ValueError("The receipt differs from a deferred build's")
        return {CHECK: True}, []
    silver, _ = engines()
    try:
        sink = DatabaseSink(silver)
        held = _receipt(silver, sink, table)
        if artifacts.verified(envelope["candidate"]) != held:
            raise ValueError("The receipt differs from the table silver holds")
        _floor(silver, sink, table, reads, json.loads(held)["rows"], keyed=_keyed(sink, table, reads))
    finally:
        silver.dispose()
    return {CHECK: True}, []
