"""Bookkeeping commands: control only, and the task protocol workers pull.

Workers are other processes. They call `claim`, `renew`, `report` and
`fail` and read the JSON these print;
Bookkeeping never names, imports or starts a worker (mastering to-do 20a).
"""
from __future__ import annotations

import json
import sys


def configured_bookkeeping():
    from .database import get_engine
    from .engine import Bookkeeping
    return Bookkeeping(get_engine())


def _document(path: str) -> dict:
    """An envelope, from a file or `-` (stdin)."""
    text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    return json.loads(text)


def run_command(book, operation: str, args, read=None):
    """One command against an open Bookkeeping: the one-shot CLI and `serve` both run it. `read` takes an
    envelope argument (a file, or `-` for stdin) and returns its document."""
    read = read or _document
    if operation == "runs":
        result = book.runs(limit=args.limit, state=args.state)
    elif operation == "status":
        result = book.status(args.run_id, limit=args.limit, step=args.step)
    elif operation == "checks":
        result = book.check(args.run_id)
    elif operation == "leases":
        result = book.status(args.run_id, limit=args.limit)["leases"]
    elif operation == "resume":
        result = book.resume(args.run_id)
    elif operation == "claim":
        result = book.tasks(args.run_id, args.profile, limit=args.limit)
    elif operation == "renew":
        result = book.renew(read(args.envelope))
    elif operation == "report":
        result = book.report(read(args.envelope), {"uri": args.candidate, "sha256": args.sha256},
                             {"uri": args.checks, "sha256": args.checks_sha256})
    elif operation == "fail":
        book.fail(read(args.envelope), args.message)
        result = {"failed": True}
    elif operation == "abandon":
        book.abandon(args.run_id, args.message)
        run = book.status(args.run_id, limit=1)["run"]
        result = {"run_id": args.run_id, "state": run["state"], "checks": run["checks"]}
    else:  # finalize: deliver every control event, `--limit` a batch, then record the run's checks
        from bezalel.change_journal.store import ChangeJournal, get_engine as journal_engine
        ledger = journal_engine()
        try:
            book.deliver_all(ChangeJournal(ledger), args.run_id, limit=args.limit)
        finally:
            ledger.dispose()
        result = book.finalize(args.run_id)
    return result


def serve(book, lines, out) -> None:
    """Answer commands until `lines` ends: each line is `{"argv": [...], "document": {...}}`, each answer one line,
    `{"result": ...}` or `{"error": message}`. One engine and its memo serve every command, so a worker pays
    for a process and a connection once (a hosted store: 2 s a command became about 0.3 s). Only the task
    protocol's commands are served; a worker never reaches another."""
    import argparse
    parser = argparse.ArgumentParser(prog="bezalel-bookkeeping", exit_on_error=False)
    register(parser.add_subparsers(dest="command", required=True))
    for line in lines:
        try:
            request = json.loads(line)
            args = parser.parse_args(["bookkeeping", *request["argv"]])
            if args.bookkeeping_command not in TASK_COMMANDS:
                raise ValueError("Not a task protocol command")
            reply = {"result": run_command(book, args.bookkeeping_command, args,
                                           lambda _path, document=request.get("document"): document)}
        except (Exception, SystemExit) as exc:
            reply = {"error": str(exc) or type(exc).__name__}
        out.write(json.dumps(reply, default=str, sort_keys=True) + "\n")
        out.flush()


TASK_COMMANDS = frozenset({"claim", "renew", "report", "fail"})


def _handle(args):
    from .database import default_url, get_engine, migrate
    operation = args.bookkeeping_command
    if operation == "serve":
        book = configured_bookkeeping()
        try:
            serve(book, sys.stdin, sys.stdout)
        finally:
            book.close()
        return 0
    if operation == "init":
        owner = get_engine(default_url())
        try:
            result = migrate(
                owner,
                runtime_role=args.runtime_role,
                database_name=args.database_name or owner.url.database,
            )
        finally:
            owner.dispose()
    elif operation == "grant-profile":
        from .database import grant_profile
        owner = get_engine(default_url())
        try:
            result = grant_profile(owner, profile=args.profile, worker=args.worker)
        finally:
            owner.dispose()
    else:
        book = configured_bookkeeping()
        try:
            result = run_command(book, operation, args)
        finally:
            book.close()
    print(json.dumps(result, default=str, sort_keys=True, indent=2))
    return 3 if operation in ("resume", "finalize") and result["run"]["state"] != "complete" else 0


def register(subparsers):
    parser = subparsers.add_parser("bookkeeping", help="Runs, work units, leases and checkpoints")
    commands = parser.add_subparsers(dest="bookkeeping_command", required=True)
    for name in ("init",):
        command = commands.add_parser(name)
        command.add_argument("--runtime-role", required=True)
        command.add_argument("--database-name", help="The control database (default: the one the URL names)")
        command.set_defaults(handler=_handle)
    commands.add_parser("serve", help="Answer task protocol commands, one JSON line each, until stdin ends"
                        ).set_defaults(handler=_handle)
    grant = commands.add_parser("grant-profile", help="Let a login work a profile's steps")
    grant.add_argument("--profile", required=True)
    grant.add_argument("--worker", required=True, help="The worker's database login")

    grant.set_defaults(handler=_handle)
    listing = commands.add_parser("runs", help="Find runs after a lost submission acknowledgement")
    listing.add_argument("--state", action="append", choices=("running", "waiting", "blocked", "complete", "abandoned"),
                         help="A state; repeat it to list the runs of any of them")
    listing.add_argument("--limit", type=int, default=100)
    listing.set_defaults(handler=_handle)
    for name in ("status", "checks", "leases", "resume", "finalize"):
        command = commands.add_parser(name)
        command.add_argument("run_id")
        command.add_argument("--limit", type=int, default=100)
        if name == "status":
            command.add_argument("--step", help="Only this step's units and counts")
        command.set_defaults(handler=_handle)
    abandon = commands.add_parser("abandon", help="Close a run that cannot or need not finish; a complete run stays complete")
    abandon.add_argument("run_id")
    abandon.add_argument("--message", required=True, help="Why it is closed, kept with the run")
    abandon.set_defaults(handler=_handle)
    claim = commands.add_parser("claim", help="Claim task envelopes for a worker profile")
    claim.add_argument("run_id")
    claim.add_argument("--profile", required=True)
    claim.add_argument("--limit", type=int, default=10)
    claim.set_defaults(handler=_handle)
    renew = commands.add_parser("renew", help="Renew a task envelope's lease")
    renew.add_argument("--envelope", required=True, help="The envelope file, or - for stdin")
    renew.set_defaults(handler=_handle)
    report = commands.add_parser("report", help="Complete a unit: its output and the worker's own check report")
    report.add_argument("--envelope", required=True)
    report.add_argument("--candidate", required=True, help="The output's URI")
    report.add_argument("--sha256", required=True)
    report.add_argument("--checks", required=True, help="The check report's URI")
    report.add_argument("--checks-sha256", required=True)
    report.set_defaults(handler=_handle)
    fail = commands.add_parser("fail", help="Give up a task attempt")
    fail.add_argument("--envelope", required=True)
    fail.add_argument("--message", required=True)
    fail.set_defaults(handler=_handle)


def main(argv=None) -> int:
    """`bezalel-bookkeeping`: the control commands alone, for the control-only
    package; `bezalel bookkeeping` reaches the same commands."""
    import argparse
    parser = argparse.ArgumentParser(prog="bezalel-bookkeeping")
    commands = parser.add_subparsers(dest="command", required=True)
    register(commands)
    args = parser.parse_args(["bookkeeping", *(sys.argv[1:] if argv is None else argv)])
    return args.handler(args)
