"""CLI subcommand: `bezalel mdm ...`, MDM only.

Commands: init, prepare-capture, steward join and steward split.
"""
from __future__ import annotations

import argparse
import json
import time
from typing import Callable

from bezalel.mdm.observability import elapsed_ms, emit_mdm_event


def register_mdm_subparser(subparsers: argparse._SubParsersAction) -> None:
    mdm = subparsers.add_parser("mdm", help="MDM: schema, connectivity, counts, and preparation")
    mdm_sub = mdm.add_subparsers(dest="mdm_command", required=True)

    migrate = mdm_sub.add_parser("init", help="Create the MDM schema, or bring it to current")
    migrate.add_argument("--application-role", default="application")
    migrate.set_defaults(handler=_logged_handler("init", _handle_migrate))


    views = mdm_sub.add_parser("views", help="The master views, for readers that are not Gold: one per entity type, "
                               "their identifiers and source keys")
    views.set_defaults(handler=_logged_handler("views", _handle_views))

    capture = mdm_sub.add_parser("prepare-capture", help="Write a declared target's input manifest for one bundle of "
                                 "captured documents, from the source's Bookkeeping section (version 2)")
    capture.add_argument("--source", required=True, help="The source under sources/")
    capture.add_argument("--target", default="mastering", help="The source's Bookkeeping target (default mastering)")
    capture.add_argument("--capture", required=True, help="A capture folder (receipts.jsonl and bronze/): on this disk, or s3://bucket/prefix")
    capture.add_argument("--documents", required=True, help="JSON file: this bundle's documents by receipt key (at most 512)")
    capture.add_argument("--capture-run", required=True, help="Approved capture run ID")
    capture.add_argument("--output", required=True)
    capture.add_argument("--as-of", required=True)
    capture.add_argument("--revision", type=int, required=True)
    capture.add_argument("--fact", action="append", help="A run fact the target declares: name=value (repeat)")
    capture.add_argument("--file", action="append", help="A run file the target declares: name=path (repeat)")
    capture.add_argument("--all", action="store_true", help="Name every document, processed or not (a forced run); "
                     "by default only documents the Change Journal does not record as processed under these rules")
    capture.add_argument("--defer-builds", action="store_true",
                         help="Leave derived tables for `silver derive`, run once after the loads")
    capture.set_defaults(handler=_logged_handler("prepare-capture", _command("prepare_capture")))

    steward = mdm_sub.add_parser("steward", help="Steward decisions on master data")
    steward_sub = steward.add_subparsers(dest="steward_command", required=True)
    join = steward_sub.add_parser("join", help="Join golden records that are one thing: the older survives. Shows what it "
                                  "would do; writes only with --confirm")
    join.add_argument("--pairs", required=True, help="A private JSON file: a list of [master id, master id]")
    join.add_argument("--by", required=True, help="Who joins them, recorded on each decision")
    join.add_argument("--reason", required=True, help="Why, in words, recorded on each decision")
    join.add_argument("--policy-digest", required=True, help="The registered merge rules the masters are replayed under")
    join.add_argument("--confirm", action="store_true", help="Write the joins (without it, only count them)")
    join.set_defaults(handler=_logged_handler("steward-join", _command("steward_join")))

    split = steward_sub.add_parser("split", help="Split a consolidation a matching rule made: both masters return and "
                                   "the pair becomes a Match Exclusion. Shows what it would do; writes only with --confirm")
    split.add_argument("--merge", required=True, help="The merge decision's id, as `bezalel context` shows it")
    split.add_argument("--by", required=True, help="Who splits it, recorded on the decision")
    split.add_argument("--reason", required=True, help="Why, in words, recorded on the decision")
    split.add_argument("--policy-digest", required=True, help="The registered merge rules the masters are replayed under")
    split.add_argument("--confirm", action="store_true", help="Write the split (without it, only show it)")
    split.set_defaults(handler=_logged_handler("steward-split", _command("steward_split")))


def _handle_migrate(args: argparse.Namespace) -> int:
    from bezalel.database_connections import owner_engine
    from bezalel.mdm.store import migrate

    engine = owner_engine("mdm")
    try:
        payload = migrate(engine, application_role=args.application_role)
    finally:
        engine.dispose()
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


def _handle_views(args: argparse.Namespace) -> int:
    from bezalel.database_connections import owner_engine
    from bezalel.gold import views
    from bezalel.mdm.master_views import master_views

    engine = owner_engine("mdm")
    try:
        payload = {"master_views": master_views(engine, views.load())}
    finally:
        engine.dispose()
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


def _command(name: str) -> Callable[[argparse.Namespace], int]:
    """The MDM command function, imported when the command runs."""
    def run(args: argparse.Namespace) -> int:
        from bezalel.mdm import commands

        return getattr(commands, name)(args)

    return run


def _logged_handler(command_name: str, handler: Callable[[argparse.Namespace], int]) -> Callable[[argparse.Namespace], int]:
    def _wrapped(args: argparse.Namespace) -> int:
        started_at = time.monotonic()
        emit_mdm_event("mdm_command_started", command=command_name, arguments=_safe_arguments(args))
        try:
            exit_code = handler(args)
        except Exception as exc:
            emit_mdm_event(
                "mdm_command_failed",
                command=command_name,
                duration_ms=elapsed_ms(started_at),
                error=exc.__class__.__name__,
            )
            raise
        emit_mdm_event(
            "mdm_command_completed",
            command=command_name,
            duration_ms=elapsed_ms(started_at),
            exit_code=exit_code,
        )
        return exit_code

    return _wrapped


def _safe_arguments(args: argparse.Namespace) -> dict[str, object]:
    safe: dict[str, object] = {}
    blocked_fragments = ("password", "secret", "token", "key")
    for name, value in vars(args).items():
        if name == "handler" or any(fragment in name.lower() for fragment in blocked_fragments):
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            safe[name] = value
        elif isinstance(value, (list, tuple)):
            safe[name] = [str(item) for item in value]
        else:
            safe[name] = str(value)
    return safe
