"""A silver table built from other silver tables by the query its spec declares (`build`), as data.

The declaration names no database and holds no SQL text, so a build reads only what it declares. The engine evaluates
it (`source_contract.Derivation`), one partition at a time: this module reads each declared table for a batch of
partitions through the store's own code, sends the engine each partition's rows, and lands the rows it returns.
`build` holds:

- `reads`: the silver tables it reads;
- `partition`: a column every read holds in its key, never empty, whose values the engine evaluates one at a time (a
  build that would compare two partitions is refused when it is checked); a delivery to a read records the partitions
  it changed by it (`pending_recalculation`);
- `values`: named single values (`type`, `value`) and small tables (`columns`, `rows`), each typed by a logical type; a
  spec file may take one from a rules file beside it (`from: {file, at}`), or a table from a published RDM code set
  version and its pin (`from: {code_set, version, sha256}`, each column's `field` a code's own field, `properties.<name>`,
  `crosswalk.<set>` or `crosswalk.<set>.match`), read when the spec file is, so the registered spec holds the values
  themselves;
- `lookups`: named fields of each key's master, read from MDM by the key's Dataset Contract (`source_code`), for the
  keys a column of a read table holds (`keys: {table, column}`); its rows are `key` and each field, as text;
- `steps`: named queries, each reading the reads, values, lookups and earlier steps; a step that builds on its own rows
  is `recursive: {start, then}`, `then` reading the step itself; `union: [query, ...]` keeps every row of each query
  (each gives the same columns);
- `select`: the query that gives the table's rows, one output column for each of the table's columns, in order.
- `refusals`: rules the values hold, each `{refuse, query}`: the words it refuses with and a query over the values and
  the steps that read only them; a row it gives refuses the build, naming the row, whenever the build is made (on
  registration, by `rules check` and before a run). A rules file's row naming a column its value does not declare is refused too.

A spec file's build may instead be `steps_of: <table>` and its own `select`: reading the spec file takes that table's
build from its spec file beside it, so two tables made from the same steps write them once; the build keeps
`steps_of: {table, select}`, that table's select, checked with the rest, so what only it reads is no leftover.

A query is `from` (`{source, as}`), `join` (a list of `{source, as, on, left}`), `where`, `group_by`, `having`,
`distinct` and `columns`: a list of one-entry mappings, each output column's name and its expression, in order (a list,
since a store's registry may keep a mapping's keys in any order). An expression is:

- `alias.column`; a bare name is a single value; a whole number, true, false or null as written; `{decimal: "0.02"}`
  and `{text: "x"}` (a binary float is refused: numbers are exact);
- `{add|sub|mul|div: [a, b, ...]}`, `{eq|ne|lt|le|gt|ge: [a, b]}`, `{and|or: [...]}`, `{not: a}`, `{is_null: a}`;
- `{case: {when: [[condition, value], ...], else: value}}`, `{cast: [a, logical type]}`; a choice (`case`,
  `coalesce`, `lag`, `lead`) has its branches' common type, so a whole number beside a decimal is a decimal;
- `{abs: a}`, `{round: [a, places]}`, `{coalesce: [...]}`, `{ln: a}` and `{exp: a}` (computed to 60 digits);
- `{add_days: [date, days]}`, the date that many days later, and `{between: [a, low, high]}`, both ends included;
  `{days_between: [start, end]}`, the days from start to end; `{month: date}` and `{year: date}`;
- `{like: [text, pattern]}` (`%` any run of characters, `_` one, a backslash makes the next character itself),
  `{matches: [text, {text: pattern}]}`, true when the pattern (the Rust `regex` crate's syntax, written in the build)
  matches the whole text, and
  `{concat: [...]}`, the texts joined (an empty value adds nothing, as SQL's `concat()`);
- aggregates `{sum|min|max|count|count_distinct: a}` (`count: "*"` counts rows);
- `{window: {function, args, partition_by, order_by}}`, `function` one of `row_number`, `rank`, `lag`, `lead`, `sum`,
  `min`, `max` and `count`, `order_by` a list of `{asc: a}` or `{desc: a}`;
- `{exists: query}` and `{in: [a, query]}`, a query that may read the outer query's aliases.
"""

from __future__ import annotations

import os
from decimal import Decimal
from pathlib import Path

from bezalel.control_contract import Blocked

from . import checks, results


def check(spec: dict, read) -> str:
    """The build checked by the engine against the spec of each table it reads (`read(name)`, None when there is
    none): it refuses a build that reads anything it does not declare, names a column a read does not hold, is not the
    grammar above, or would compare two partitions. Returns the partition."""
    from bezalel.rules.source_engine import check_build

    build = spec["build"]
    if not isinstance(build, dict):
        raise Blocked("A build is a mapping: reads, partition, steps and select (and optionally values and lookups)")
    reads = {name: read(name) for name in build.get("reads") or [] if isinstance(name, str)}
    missing = [name for name, held in reads.items() if held is None]
    if missing:
        raise Blocked(f"The build reads {', '.join(missing)}, which is not registered: register what it reads first")
    # A delivery records the partitions it changes by this column (the change list): a row outside the key could move
    # between partitions, and an empty one is in none.
    partition = build.get("partition")
    for name, held in reads.items():
        column = next((c for c in held["columns"] if c["name"] == partition), None)
        if column is not None and (partition not in held["key"] or column.get("nullable", True)):
            raise Blocked(f"The build's partition {partition} is part of its key, never empty, in each table it reads: "
                          f"not in {name}")
    return check_build(plan(spec, reads, {}))


def resolve(spec: dict, folder: Path) -> dict:
    """The spec with what it takes from beside it read in: another spec's build (`steps_of`) and each value from a
    rules file (`from: {file, at}`) or a pinned RDM code set version (`from: {code_set, version, sha256}`)."""
    _take_steps(spec, folder)
    for name, value in ((spec.get("build") or {}).get("values") or {}).items():
        if not isinstance(value, dict) or "from" not in value:
            continue
        source = value.pop("from")
        if isinstance(source, dict) and set(source) == {"code_set", "version", "sha256"}:
            _from_code_set(name, value, source)
        elif isinstance(source, dict) and set(source) == {"file", "at"}:
            _from_file(name, value, source, folder)
        else:
            raise Blocked(f"Value {name}: from names the rules file beside the spec and the key it reads (file, at), "
                          "or a published code set version and its pin (code_set, version, sha256)")
    return spec


def _from_file(name: str, value: dict, source: dict, folder: Path) -> None:
    from bezalel.rules import files

    path = (folder / source["file"]).resolve()
    if path.parent != folder.resolve():
        raise Blocked(f"Value {name}: its file is beside the spec")
    body = files.load(path)
    if source["at"] not in body:
        raise Blocked(f"Value {name}: {source['file']} holds no {source['at']}")
    found = body[source["at"]]
    if "columns" not in value:
        value["value"] = found
        return
    names = [c["name"] for c in value["columns"]] if isinstance(value["columns"], list) else []
    for row in found:
        # A misspelled key would reach the build as an empty value.
        if isinstance(row, dict) and set(row) - set(names):
            raise Blocked(f"Value {name}: a row of {source['file']}'s {source['at']} names only "
                          f"{', '.join(names)}: it names {', '.join(sorted(set(row) - set(names)))}")
    rows = []
    for row in found:
        if isinstance(row, dict):
            rows.append([row.get(n) for n in names])
        elif isinstance(row, list):
            rows.append(row)
        elif len(names) == 1:  # a list of plain values is a table of one column
            rows.append([row])
        else:
            raise Blocked(f"Value {name}: a row of {source['file']}'s {source['at']} is a mapping of "
                          f"{', '.join(names)}: {row!r}")
    value["rows"] = rows


def _from_code_set(name: str, value: dict, pin: dict) -> None:
    """A table of one row for each code of the version: each column a code's own field (its `field`, else its name),
    one of its `properties.<name>`, or `crosswalk.<set>` (the code it maps to in that set) and `crosswalk.<set>.match`,
    which make a row for each of the code's crosswalks into the set, or one row with them empty when it has none. The
    code set is the one the rules folder publishes."""
    from bezalel.rules import files

    columns = value.get("columns")
    if not isinstance(columns, list) or not all(isinstance(c, dict) and isinstance(c.get("name"), str) for c in columns):
        raise Blocked(f"Value {name}: a code set is read as a table, each column named")
    fields = [column.pop("field", column["name"]) for column in columns]
    try:
        codes = files.published_reference(pin)
    except files.RulesFileError as error:
        raise Blocked(f"Value {name}: {error}") from None
    except FileNotFoundError:
        raise Blocked(f"Value {name}: no code set {pin['code_set']} {pin['version']} is published") from None
    parts = [str(field).split(".") for field in fields]
    sets = {part[1] for part in parts if part[0] == "crosswalk" and len(part) in (2, 3)}
    if len(sets) > 1:
        raise Blocked(f"Value {name}: a value reads crosswalks into one code set: {', '.join(sorted(sets))}")
    for field, part in zip(fields, parts):
        known = ((len(part) == 1 and part[0] not in ("properties", "crosswalk"))
                 or (len(part) == 2 and part[0] in ("properties", "crosswalk"))
                 or (len(part) == 3 and part[0] == "crosswalk" and part[2] == "match"))
        if not known:
            raise Blocked(f"Value {name}: {field}: a field is a code's own, properties.<name>, crosswalk.<set> or "
                          "crosswalk.<set>.match")
        # A misspelled field would reach the build as an empty column.
        if not any(_holds(code, part) for code in codes):
            raise Blocked(f"Value {name}: no code of {pin['code_set']} {pin['version']} holds {field}")
    rows = []
    for code in codes:
        mapped = [x for x in code.get("crosswalk") or [] if x[0] in sets] or [None]
        for crosswalk in mapped:
            rows.append([_field(code, part, crosswalk) for part in parts])
    value["rows"] = rows


def _holds(code: dict, part: list[str]) -> bool:
    if part[0] == "properties":
        return part[1] in (code.get("properties") or {})
    if part[0] == "crosswalk":
        return any(x[0] == part[1] for x in code.get("crosswalk") or [])
    return part[0] in code


def _field(code: dict, part: list[str], crosswalk: list | None):
    if part[0] == "properties":
        return (code.get("properties") or {}).get(part[1])
    if part[0] == "crosswalk":  # RDM publishes a crosswalk as [to_set, to_version, to_code, match]
        return None if crosswalk is None else crosswalk[_MATCH if len(part) == 3 else _TO_CODE]
    return code.get(part[0])


_TO_CODE, _MATCH = 2, 3


def build_order(specs: dict) -> list:
    """The specs' names (each spec's own) in the order to register them: the change list first, then a spec after every
    spec among them whose table its build reads, else in the order given. A read no spec among them holds is the store's
    already."""
    from .relational import CHANGES

    tables = {spec["table"]: name for name, spec in specs.items()}
    waits = {name: {tables[r] for r in (spec.get("build") or {}).get("reads") or [] if r in tables}
             for name, spec in specs.items()}
    # The change list first: a build registered after it names its partitions there.
    done: list = [name for name, spec in specs.items() if spec["table"] == CHANGES]
    while len(done) < len(specs):
        ready = next((name for name in specs if name not in done and waits[name] <= set(done)), None)
        if ready is None:
            raise Blocked(f"The builds of {sorted(set(specs) - set(done))} read each other: none can be registered first")
        done.append(ready)
    return done


def _take_steps(spec: dict, folder: Path) -> None:
    """A build naming `steps_of: <table>` takes that table's build from its spec file beside this one (its reads,
    partition, values, lookups and steps) and keeps its own select: the steps are written once."""
    from bezalel.rules import files

    build = spec.get("build")
    if not isinstance(build, dict) or not isinstance(build.get("steps_of"), str):
        return  # no steps taken, or taken already
    if set(build) != {"steps_of", "select"}:
        raise Blocked(f"silver.{spec.get('table')}: a build that takes another's steps holds only steps_of and select")
    named = build["steps_of"]
    found = [body for path in sorted(folder.glob("silver-*.yaml"))
             if (body := files.load(path)).get("table") == named]
    if not found:
        raise Blocked(f"silver.{spec.get('table')} takes the steps of {named}, but no spec file beside it holds {named}")
    if len(found) > 1:
        raise Blocked(f"silver.{spec.get('table')} takes the steps of {named}, but {len(found)} spec files beside it hold {named}")
    other = found[0].get("build")
    if not isinstance(other, dict):
        raise Blocked(f"silver.{spec.get('table')} takes the steps of {named}, but {named} has no build")
    if "steps_of" in other:
        raise Blocked(f"silver.{spec.get('table')}: {named} takes its steps from another; name the build that writes them")
    # steps_of carries the other table's select: what only it reads is no leftover of this build.
    spec["build"] = {**{k: v for k, v in other.items() if k != "select"},
                     "steps_of": {"table": named, "select": other.get("select")}, "select": build["select"]}


# --- running it ------------------------------------------------------------------------------------------------------

def masters(mdm, source_code: str, keys: set[str], fields: list[str]) -> dict[str, dict]:
    """Each key's master's `fields`, read from MDM by the key's Dataset Contract; a key with no master is left out."""
    from bezalel.mastering import reads
    from bezalel.mastering.store import open_store

    store = open_store(mdm)
    try:
        bound = reads.master_ids(store, source_code, keys)
        bodies = store.master_bodies(set(bound.values()))
    finally:
        store.rollback()
        store.close()
    return {key: {f: (bodies[master]["fields"].get(f) or {}).get("value") or None for f in fields}  # empty: no value
            for key, master in bound.items()}


PARTITIONS = 50  # the partitions read in one round trip a read: a company's facts weigh about 13 MB, so the rows held stay under 1 GB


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


def plan(spec: dict, reads: dict[str, dict], found: dict[str, dict[str, dict]], takers: list[dict] = ()) -> dict:
    """What the engine evaluates: the build (values read in), each read's columns, each lookup's rows, the table's
    columns and key, and each table that takes its steps (`also`): its select, columns and key."""
    columns = lambda s: [{"name": c["name"], "type": c["type"]} for c in s["columns"]]
    lookups = {name: [[key, *[None if body.get(f) is None else str(body[f]) for f in lookup["fields"]]]
                      for key, body in sorted(found.get(name, {}).items())]
               for name, lookup in (spec["build"].get("lookups") or {}).items()}
    also = [{"table": t["table"], "select": t["build"]["select"], "columns": columns(t), "key": t["key"]} for t in takers]
    return {"build": spec["build"], "reads": {name: columns(r) for name, r in reads.items()}, "lookups": lookups,
            "columns": columns(spec), "key": spec["key"], "also": also}


def held_partitions(silver_engine, reads: dict[str, dict], partition: str) -> set[str]:
    """Every partition (as text) the reads hold: a key column, never empty (check)."""
    from sqlalchemy import select

    from .tables import data_table

    dialect = silver_engine.dialect.name
    with silver_engine.connect() as conn:
        return {str(k) for r in reads.values() for k in conn.scalars(select(data_table(r, dialect).c[partition]).distinct())}


def evaluate(silver_engine, spec: dict, reads: dict[str, dict], found: dict[str, dict[str, dict]] | None = None,
             takers: list[dict] = (), only: list[str] | None = None):
    """Each partition's rows of the table and of each table taking its steps (`takers`), one row list a table, from one
    evaluation of the steps: each read is read for a batch of partitions, in its key's order. `only` names the
    partitions to evaluate (as text); else every partition the reads hold."""
    from sqlalchemy import select

    from bezalel.rules.source_engine import DerivationEngine

    from .tables import data_table

    engine = DerivationEngine(plan(spec, reads, found or {}, takers))
    partition, dialect = engine.partition, silver_engine.dialect.name
    tables = {name: data_table(r, dialect) for name, r in reads.items()}
    sent = dict(engine.read_columns)  # the columns the build names, and the partition
    types = {name: {c["name"]: c["type"] for c in r["columns"]} for name, r in reads.items()}
    senders = {name: [_sending(types[name][c]) for c in sent[name]] for name in tables}
    names = [[c["name"] for c in s["columns"]] for s in (spec, *takers)]
    keys = sorted(only if only is not None else held_partitions(silver_engine, reads, partition))
    batches = [keys[start:start + PARTITIONS] for start in range(0, len(keys), PARTITIONS)]
    for batch in batches:
        held: dict = {key: {name: [] for name in tables} for key in batch}
        with silver_engine.connect() as conn:
            for name, t in tables.items():
                order = [t.c[k] for k in reads[name]["key"]]
                at = sent[name].index(partition)
                send = senders[name]
                within = t.c[partition].in_(batch)
                query = select(*[t.c[c] for c in sent[name]]).where(within).order_by(t.c[partition], *order)
                for row in conn.execute(query):
                    held[str(row[at])][name].append([v if f is None else f(v) for f, v in zip(send, row)])
        for key in batch:
            yield [[dict(zip(columns, row)) for row in rows] for columns, rows in zip(names, engine.evaluate(held[key]))]


def chain(sink, tables: list[str], together: bool = True) -> list[dict]:
    """Each table's registered build, in the order given (each after the builds whose tables it reads): its spec, the
    tables taking its steps when `together` (`steps_of`), and the specs of the tables it reads."""
    steps = []
    for table in tables:
        spec = sink.spec(table)
        if not spec.get("build"):
            raise Blocked(f"silver.{table} declares no build")
        steps.append({"spec": spec, "takers": _takers(sink, spec) if together else [],
                      "reads": {name: sink.spec(name) for name in spec["build"]["reads"]}})
    return steps


def built(steps: list[dict]) -> list[dict]:
    """The specs of the tables the steps land, each build's own table before the tables taking its steps."""
    return [one for step in steps for one in (step["spec"], *step["takers"])]


def batched(steps: list[dict]) -> str | None:
    """The partition every build of the steps evaluates by, when each table they land is a snapshot keeping it in its
    key, so they are built a batch of partitions at a time (only a snapshot is delivered within partitions); None
    otherwise, and each table is landed whole."""
    partitions = {step["spec"]["build"]["partition"] for step in steps}
    partition = next(iter(partitions)) if len(partitions) == 1 else None
    return partition if partition is not None and all(
        partition in one["key"] and one["load_mode"] == "snapshot" for one in built(steps)) else None


def _outside(steps: list[dict]) -> dict[str, dict]:
    """The tables the steps read and none of them lands."""
    landed = {one["table"] for one in built(steps)}
    return {name: spec for step in steps for name, spec in step["reads"].items() if name not in landed}


def reachable(steps: list[dict], mdm_engine) -> None:
    """A build that reads its keys' masters needs MDM: refused before anything is read."""
    for step in steps:
        for name in step["spec"]["build"].get("lookups") or {}:
            if mdm_engine is None:
                raise Blocked(f"silver.{step['spec']['table']} reads its keys' masters ({name}): source the loader file, "
                              "which names MDM")


def todo(silver_engine, sink, steps: list[dict], every: bool = False) -> tuple[list[str], list, bool] | None:
    """The partitions to build (as text), the change rows they answer, and whether they are every partition the reads
    hold (so a partition the reads no longer hold is cleared): those the change list names for the steps' tables, or,
    with `every` or in a store without the change list, every partition. None when the change list names none."""
    changes = _change_list(sink)
    pending = _pending(silver_engine, changes, [one["table"] for one in built(steps)]) if changes is not None else []
    if changes is not None and not pending and not every:
        return None
    if pending and not every:
        return sorted({value for _, value, _ in pending}), pending, False
    return sorted(held_partitions(silver_engine, _outside(steps), batched(steps))), pending, True


def _keyed(step: dict) -> list[str]:
    """The step's lookups whose keys are its build's partition, read for each batch's keys."""
    build = step["spec"]["build"]
    return [name for name, lookup in (build.get("lookups") or {}).items() if lookup["keys"]["column"] == build["partition"]]


def _found(silver_engine, mdm_engine, step: dict, keys: list[str] | None = None) -> dict:
    """Each lookup's masters: for `keys` when the lookup's keys are the build's partition and `keys` are given, else for
    every key its column holds."""
    from sqlalchemy import select

    from .tables import data_table

    spec = step["spec"]
    found = {}
    for name, lookup in (spec["build"].get("lookups") or {}).items():
        if keys is not None and name in _keyed(step):
            held = set(keys)
        else:
            column = data_table(step["reads"][lookup["keys"]["table"]], silver_engine.dialect.name).c[lookup["keys"]["column"]]
            with silver_engine.connect() as conn:
                held = set(conn.scalars(select(column).distinct()))
        found[name] = masters(mdm_engine, lookup["source_code"], held, lookup["fields"])
    return found


def _read(silver_engine, specs: dict[str, dict], columns: dict[str, list[str]], partition: str,
          batch: list[str]) -> dict[str, dict[str, list]]:
    """Each table's rows of the batch's partitions, {table: {partition: [row, ...]}}, each row its `columns` in order,
    in its key's order: one query a table."""
    from sqlalchemy import select

    from .tables import data_table

    held = {name: {key: [] for key in batch} for name in specs}
    with silver_engine.connect() as conn:
        for name, spec in specs.items():
            table = data_table(spec, silver_engine.dialect.name)
            at = columns[name].index(partition)
            query = (select(*[table.c[c] for c in columns[name]]).where(table.c[partition].in_(batch))
                     .order_by(table.c[partition], *[table.c[k] for k in spec["key"]]))
            for row in conn.execute(query):
                held[name][str(row[at])].append(row)
    return held


def build(silver_engine, mdm_engine, sink, steps: list[dict], keys: list[str], pending: list,
          progress=lambda text: None) -> dict:
    """Build the steps' tables for these partitions, PARTITIONS at a time, the steps in order within each batch: a table
    no step lands is read once a batch, with every column a step sends; a read an earlier step lands is read back after
    it landed, so a build reads what the store holds; a lookup is read each batch, one keyed by the partition for the
    batch's keys. Each table
    lands within the batch in its own transaction, and then the batch's change rows go: the pending ones it answers and
    those its own landings recorded for the steps' tables. Returns each table's writer result by name."""
    import time

    from bezalel.rules.source_engine import DerivationEngine

    from .writer import land

    reachable(steps, mdm_engine)
    partition = batched(steps)
    names = [one["table"] for one in built(steps)]
    outside = _outside(steps)
    engines = [DerivationEngine(plan(step["spec"], step["reads"], {}, step["takers"])) for step in steps]
    sent = [dict(engine.read_columns) for engine in engines]
    columns = {name: list(dict.fromkeys(c for each in sent for c in each.get(name, []))) for name in outside}
    types = {name: {c["name"]: c["type"] for c in spec["columns"]} for step in steps for name, spec in step["reads"].items()}
    landing = [[(one["table"], [c["name"] for c in one["columns"]]) for one in (step["spec"], *step["takers"])] for step in steps]
    picks = [{name: ([columns[name].index(c) for c in wanted[name]] if name in outside else list(range(len(wanted[name]))),
                     [_sending(types[name][c]) for c in wanted[name]]) for name in step["reads"]}
             for step, wanted in zip(steps, sent)]
    changes = _change_list(sink)
    answers: dict[str, list] = {}  # the pending change rows by the partition they name
    for row in pending:
        answers.setdefault(row[1], []).append(row)
    landed: dict = {}
    for start in range(0, len(keys), PARTITIONS):
        began, batch, rows, recorded = time.monotonic(), keys[start:start + PARTITIONS], 0, []
        read = _read(silver_engine, outside, columns, partition, batch)
        for step, engine, wanted, pick, tables in zip(steps, engines, sent, picks, landing):
            if step["spec"]["build"].get("lookups"):  # read after the steps before it landed, the keys they hold now
                engine = DerivationEngine(plan(step["spec"], step["reads"], _found(silver_engine, mdm_engine, step, batch),
                                               step["takers"]))
            inside = {name: spec for name, spec in step["reads"].items() if name not in outside}
            held = {**read, **(_read(silver_engine, inside, {name: wanted[name] for name in inside}, partition, batch)
                                if inside else {})}
            kept = [[] for _ in tables]
            for key in batch:
                sending = {name: [[row[i] if f is None else f(row[i]) for i, f in zip(*pick[name])] for row in held[name][key]]
                           for name in step["reads"]}
                for out, (_, names_), values in zip(kept, tables, engine.evaluate(sending)):
                    out.extend(dict(zip(names_, value)) for value in values)
            for (table, _), out in zip(tables, kept):
                result = land(sink, table, out, record_quality_results=False, within={partition: batch})
                _add(landed, table, result)
                recorded += [result["change"]] if result.get("change") else []
                rows += len(out)
        read = held = kept = out = sending = None  # the batch's rows go before the next batch is read
        if changes is not None:
            _settle(silver_engine, changes, names, batch, recorded, [row for key in batch for row in answers.get(key, [])])
        progress(f"derive: {min(start + PARTITIONS, len(keys))} of {len(keys)} {partition}s, "
                 f"{time.monotonic() - began:.0f} s, {rows} rows")
    return landed


def clear(silver_engine, sink, steps: list[dict], keys: list[str], pending: list) -> dict:
    """After building every partition the reads hold (`keys`): the rows of a partition they no longer hold go from each
    table the steps land, and the change rows naming such a partition go. Returns each table's writer result by name."""
    from .writer import land

    partition, held, landed = batched(steps), set(keys), {}
    for one in built(steps):
        gone = sorted(set(_held(silver_engine, sink, one, partition)) - held)
        for start in range(0, len(gone), PARTITIONS):
            _add(landed, one["table"], land(sink, one["table"], [], record_quality_results=False,
                                             within={partition: gone[start:start + PARTITIONS]}))
    changes = _change_list(sink)
    left = [row for row in pending if row[1] not in held]
    if changes is not None and left:
        with silver_engine.begin() as conn:
            _consume(conn, changes, left)
    return landed


def run(silver_engine, mdm_engine, sink, table: str, together: bool = False, every: bool = False) -> dict:
    """Build `table` from its registered spec's `build`, evaluated by the engine, and land its rows through the writer;
    `together`, also each registered table taking its steps (`steps_of`), from the same evaluation. A store that holds
    the change list (`pending_recalculation`) rebuilds only the partitions it names for these tables, lands them within
    those partitions, and then removes the change rows it read; a store without it, or `every`, rebuilds every
    partition. Returns each landed table's writer result by name."""
    from .writer import land

    steps = chain(sink, [table], together)
    reachable(steps, mdm_engine)
    tables = [one["table"] for one in built(steps)]
    if batched(steps) is None:  # a table not kept by partition is landed whole
        step = steps[0]
        kept = [[] for _ in tables]
        found = _found(silver_engine, mdm_engine, step)
        for rows in evaluate(silver_engine, step["spec"], step["reads"], found, step["takers"]):
            for out, more in zip(kept, rows):
                out.extend(more)
        return {name: land(sink, name, rows) for name, rows in zip(tables, kept)}
    work = todo(silver_engine, sink, steps, every)
    if work is None:
        return {name: {"table": name, "rows": 0, "partitions": 0} for name in tables}
    keys, pending, every_partition = work
    if not keys:  # nothing to build from: the writer decides whether an empty table is allowed
        return {name: land(sink, name, []) for name in tables}
    landed = build(silver_engine, mdm_engine, sink, steps, keys, pending)
    if every_partition:
        add(landed, clear(silver_engine, sink, steps, keys, pending))
    report_checks(landed)
    return landed


def add(landed: dict, more: dict) -> None:
    """Each table's writer results of another share of its partitions, added to those landed."""
    for table, result in more.items():
        _add(landed, table, result)


def report_checks(landed: dict, progress=lambda text: None) -> None:
    """Each table's checks over all its batches: one line, and its entries in the results file when one is named."""
    for table, result in landed.items():
        if quality := result.get("quality"):
            failed = ", ".join(f"{name} {found['rows_failed']}" for name, found in quality["checks"].items())
            progress(f"checks: {table}: {quality['rows_flagged']} of {quality['rows_checked']} rows flagged, "
                     f"{quality['rows_refused']} refused ({failed})")
            if path := os.environ.get(results.ENVIRONMENT):
                results.record(Path(path), table, quality)


def _add(landed: dict, table: str, result: dict) -> None:
    """The batches' writer results of a table as one: each count summed, its checks' counts too."""
    held = landed.setdefault(table, {"table": table})
    for name, value in result.items():
        if name == "quality":
            held[name] = checks.together(held[name], value) if name in held else value
        elif isinstance(value, int) and not isinstance(value, bool):
            held[name] = held.get(name, 0) + value
        elif name not in ("table", "change"):  # a batch's change id says nothing of the whole table
            held[name] = value


def _held(silver_engine, sink, spec: dict, partition: str) -> list[str]:
    """The partitions (as text) a built table holds now."""
    from sqlalchemy import select

    from .tables import data_table

    with silver_engine.connect() as conn:
        return [str(v) for v in conn.scalars(select(data_table(sink.spec(spec["table"]), silver_engine.dialect.name).c[partition]).distinct())]


def _change_list(sink):
    """The change list's table, when the store registered it."""
    from .relational import CHANGES
    from .storage import registered
    from .tables import data_table

    held = registered(sink.engine, CHANGES)
    return data_table(held[0]["spec"], sink.engine.dialect.name) if held else None


def _pending(silver_engine, changes, tables: list[str]) -> list[tuple[str, str, str]]:
    """The change rows naming these tables: (table, partition, change id)."""
    from sqlalchemy import select

    with silver_engine.connect() as conn:
        return [tuple(row) for row in conn.execute(
            select(changes.c.build, changes.c.partition_value, changes.c.change_id).where(changes.c.build.in_(tables)))]


def _settle(silver_engine, changes, tables: list[str], batch: list[str], recorded: list[str], pending: list) -> None:
    """Remove a batch's change rows its builds answered, in one transaction: the pending ones it read, and those its own
    landings recorded (their change ids) for the builds among them in the batch; one another delivery recorded stays."""
    from sqlalchemy import and_, delete

    with silver_engine.begin() as conn:
        if recorded:
            conn.execute(delete(changes).where(and_(changes.c.build.in_(tables), changes.c.change_id.in_(recorded),
                                                    changes.c.partition_value.in_(batch))))
        _consume(conn, changes, pending)


def _consume(conn, changes, rows: list[tuple[str, str, str]]) -> None:
    """Remove exactly the change rows a build read, once its rows have landed: one recorded since stays."""
    from sqlalchemy import and_, delete

    by_change: dict = {}
    for table, value, change in rows:
        by_change.setdefault((table, change), []).append(value)
    for (table, change), values in by_change.items():
        for start in range(0, len(values), PARTITIONS):
            conn.execute(delete(changes).where(and_(changes.c.build == table, changes.c.change_id == change,
                                                    changes.c.partition_value.in_(values[start:start + PARTITIONS]))))


def _takers(sink, spec: dict) -> list[dict]:
    """The registered specs whose build takes `spec`'s steps: each table is its select over those steps."""
    from .storage import registered

    found = [row["spec"] for row in registered(sink.engine)
             if ((row["spec"].get("build") or {}).get("steps_of") or {}).get("table") == spec["table"]]
    return sorted(found, key=lambda s: s["table"])
