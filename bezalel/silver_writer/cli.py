"""`bezalel silver`: make the silver schema, register a silver table
spec as a table, land a part's rows into it, and describe a table for an agent.

Connections come from the environment and are never printed:
the owner file (the schema owner, for init and register),
the loader file (the restricted runtime login, for created, land and describe; its MDM schema is read, for the MDM ids of a table that links to masters, and the
statement format and country the measures read from each Company).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def _handle(args):
    from bezalel.database_connections import configured, store_engine

    from . import database
    from .rows import records
    from .relational import DatabaseSink
    from .writer import land

    engines = []

    def engine(variable):
        value = store_engine(variable)
        engines.append(value)
        return value

    def owned(store):
        from bezalel.database_connections import owner_engine

        value = owner_engine(store)
        engines.append(value)
        return value

    try:
        if args.silver_command == "init":
            result = database.init(owned("silver"), runtime_role=args.runtime_role)
        elif args.silver_command == "register":
            result = database.register(owned("silver"), spec_file(args.spec, args.part),
                                       runtime_role=args.runtime_role)
        elif args.silver_command == "drop":
            result = database.drop(owned("silver"), args.table, runtime_role=args.runtime_role)
        elif args.silver_command == "order":
            from .derived import build_order

            print("\n".join(map(str, build_order({path: spec_file(path, None) for path in args.specs}))))
            return 0
        elif args.silver_command == "created":
            store = engine("silver")
            result = [database.created(store, spec_file(path, args.part)) for path in args.specs]
        elif args.silver_command == "derive":
            from bezalel.workers import silver_derive

            result = silver_derive.rebuild(engine("silver"), engine("mdm"), every=args.all, workers=args.workers,
                                           progress=silver_derive.say)
        elif args.silver_command == "links":
            from datetime import datetime, timezone

            from bezalel.control_contract import digest
            from bezalel.mastering import links
            from bezalel.rules import files

            result = links.build(engine("silver"), engine("mdm"), digest(files.policy()),
                                 datetime.now(timezone.utc).isoformat(),
                                 progress=lambda message: print(message, file=sys.stderr, flush=True))
        elif args.silver_command == "land":
            result = land(DatabaseSink(engine("silver")), args.table, records(args.rows))
        else:
            from .context import TableContext

            result = TableContext(engine("silver")).table(args.table)
    finally:
        for value in engines:
            value.dispose()
    print(json.dumps(result, default=str, sort_keys=True, indent=2))
    return 0


def spec_file(path: Path, part: str | None) -> dict:
    """A silver table spec from a JSON or YAML file: the spec itself, or the
    findings.yaml profiling wrote, with --part naming the part whose spec to use."""
    from bezalel.control_contract import Blocked
    from bezalel.rules.files import load

    body = load(Path(path)) if Path(path).suffix in {".yaml", ".yml"} else json.loads(Path(path).read_text())
    if isinstance(body, dict) and "parts" in body:
        if not part:
            raise Blocked("A findings file holds many parts: name one with --part")
        found = [p for p in body["parts"] if p.get("part") == part]
        if not found or not found[0].get("silver"):
            raise Blocked(f"Part {part} has no silver spec in {Path(path).name}")
        return found[0]["silver"]
    if part:
        raise Blocked("--part reads a findings file; this file is one spec")
    from .derived import resolve

    return resolve(body, Path(path).parent)


def _commands(parser):
    commands = parser.add_subparsers(dest="silver_command", required=True)
    for name in ("init",):
        command = commands.add_parser(name)
        command.add_argument("--runtime-role", required=True)
        command.set_defaults(handler=_handle)
    registered = commands.add_parser("register", help="Create a silver table from an approved silver table spec")
    registered.add_argument("spec", type=Path, help="A spec file (JSON or YAML), or a findings.yaml with --part")
    registered.add_argument("--part", help="The part whose silver spec to use, when the file is a findings.yaml")
    registered.add_argument("--runtime-role", required=True)
    registered.set_defaults(handler=_handle)
    dropped = commands.add_parser("drop", help="Drop a silver table and its registered spec, to rebuild it from its captures")
    dropped.add_argument("table")
    dropped.add_argument("--runtime-role", required=True)
    dropped.set_defaults(handler=_handle)
    ordered = commands.add_parser("order", help="The spec files in the order to register them: each after those its build reads")
    ordered.add_argument("specs", type=Path, nargs="+", help="Spec files (JSON or YAML)")
    ordered.set_defaults(handler=_handle)
    created = commands.add_parser("created", help="Whether each spec's silver table is in the store, with that spec (one answer each)")
    created.add_argument("specs", type=Path, nargs="+", help="Spec files (JSON or YAML), or findings.yaml files with --part")
    created.add_argument("--part", help="The part whose silver spec to use, when the file is a findings.yaml")
    created.set_defaults(handler=_handle)
    landed = commands.add_parser("land", help="Write a part's rows into its silver table")
    landed.add_argument("table")
    landed.add_argument("rows", type=Path, help="Flat rows: a .jsonl, .csv or .parquet file")
    landed.set_defaults(handler=_handle)
    derived = commands.add_parser("derive", help="Build every derived table once, after loads that deferred their builds")
    derived.add_argument("--all", action="store_true",
                         help="Rebuild every partition, not only those the change list names (a damaged table)")
    derived.add_argument("--workers", type=int, default=1,
                         help="Processes that build the partitions side by side, each holding one batch of them in memory")
    derived.set_defaults(handler=_handle)
    linked = commands.add_parser("links", help="Build the links table whole from the records MDM holds now")
    linked.set_defaults(handler=_handle)
    described = commands.add_parser("describe", help="A silver table for an agent: grain, key, links, time, load mode")
    described.add_argument("table", nargs="?")
    described.set_defaults(handler=_handle)
    return commands


def register(subparsers):
    parser = subparsers.add_parser("silver", help="Silver tables made from profiling's silver table specs")
    return _commands(parser)
