"""The rules commands: check the files, register them in MDM, submit a run."""
from __future__ import annotations

from collections import Counter

import json
import os
import re
import sys
from pathlib import Path

from . import files


def _selection(parser):
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--source")
    choice.add_argument("--pipeline")
    choice.add_argument("--merge")


def _handle(args):
    from . import frozen
    from .db import Rules, get_engine, migrate

    if args.rules_command == "init":
        from bezalel.database_connections import owner_url

        owner = get_engine(owner_url("rules"))
        try:
            result = migrate(owner, agent_role=args.agent_role, registrar_role=args.registrar_role,
                             deployer_role=args.deployer_role)
        finally:
            owner.dispose()
    elif args.rules_command == "entity-types":
        result = [{"source": name, "dataset_code": code, "origin": found["origin"],
                   "entity_types": ",".join(found["types"]), "rule_id": found.get("rule_id")}
                  for kind, name, path in files.documents() if kind == "source"
                  for code, found in sorted(files.source_entity_types(files.load_source(path)).items())]
    elif args.rules_command == "deploy":
        deployer = get_engine()  # the duty file sourced: the deployer's login can add a policy and write nothing else
        try:
            with deployer.begin() as conn:
                result = frozen.is_deployed(conn, Path(args.root)) if args.check else frozen.deploy(conn, Path(args.root))
        finally:
            deployer.dispose()
    elif args.rules_command == "register":
        # The store owner's connection: the runtime login cannot add to MDM's registry.
        from bezalel.database_connections import owner_url

        owner = get_engine(owner_url("rules"))  # the governance file: the registration login adds to the registry
        try:
            with owner.begin() as conn:
                result = frozen.register(conn, args.source or None, Path(args.root), policy=not args.no_policy)
        finally:
            owner.dispose()
    else:
        name = args.source or args.pipeline or args.merge
        kind = "source" if args.source else "pipeline" if args.pipeline else "merge"
        rules_engine = get_engine()
        try:
            if args.rules_command == "status":
                result = Rules(rules_engine).history(kind, name)
            else:
                result = _run(args, kind, name, Rules(rules_engine))
        finally:
            rules_engine.dispose()
    print(json.dumps(result, default=str, indent=2, sort_keys=True))
    return 3 if isinstance(result, dict) and result.get("run", {}).get("state") in ("waiting", "blocked") else 0


def _run(args, kind: str, name: str, rules) -> dict:
    """Submit only: freeze the rules files, record their digest and start the run. Workers in their own
    processes do the work (`python -m bezalel.workers`); Bookkeeping runs no worker code."""
    from bezalel.bookkeeping.clean.cli import configured_bookkeeping
    from bezalel.bookkeeping.clean.config import Blocked

    from . import frozen

    book = configured_bookkeeping()
    try:
        if args.resume_run_id:
            existing = book.status(args.resume_run_id, limit=1)["run"]["submission"]
            if ((existing["kind"], existing["name"], existing["target"]) != (kind, name, args.target)
                    or args.feed is not None and args.feed != existing["scope"].get("feed")):
                raise Blocked("Resume selection differs from the original run")
            if args.input_manifest or args.input_sha256:
                raise Blocked("Resume uses its frozen input reference; do not supply new inputs")
            return book.resume(args.resume_run_id)
        if args.work_run_id:
            existing = book.status(args.work_run_id, limit=1)["run"]["submission"]
            if (existing["kind"], existing["name"], existing["target"]) != (kind, name, args.target):
                raise Blocked("The run is of another source or target")
            from bezalel.rules.local import work_run

            return work_run(book, args.work_run_id, workers=args.workers, root=Path(args.root))
        if not args.input_manifest or not args.input_sha256:
            raise Blocked("Submission requires an exact input manifest URI and hash")
        export = frozen.export(kind, name, Path(args.root))
        rules.record(export)
        ref = book.artifacts.put(os.environ["BOOKKEEPING_MANIFEST_ROOT"], export)
        inputs = {"uri": args.input_manifest, "sha256": args.input_sha256}
        run_id = book.start(rules_ref=ref, inputs_ref=inputs,
                            target=args.target, scope={"kind": kind, "name": name, "target": args.target,
                                                     **({"source": name} if kind == "source" else {}),
                                                     **({"feed": args.feed} if args.feed else {})})
        print(f"Bookkeeping run: {run_id}", file=sys.stderr, flush=True)
        return book.status(run_id)
    finally:
        book.close()


def _inventory(args) -> int:
    """The inventory every destination reads, from the rules files alone; with `--odcs SOURCE TABLE`, one table of it as
    an Open Data Contract Standard contract."""
    from . import inventory, odcs

    held = inventory.build(Path(args.root))
    try:
        found = odcs.export(held, *args.odcs) if args.odcs else held
    except KeyError as error:
        print(f"refused: {error.args[0]}", file=sys.stderr)
        return 2
    print(json.dumps(found, indent=2, sort_keys=True))
    return 0


def _mapdoc(args):
    """The Mapping Documents, from the rules files alone (no database). Plain
    text, not JSON: stewards read it, and `diff` goes into a pull request."""
    from . import mapdoc

    found = mapdoc.documents(Path(args.root))
    if args.only:
        found = {path: item for path, item in found.items() if item[0] == args.only}
        if not found:
            print(f"No source, entity type, pipeline or relationships named {args.only} has a Mapping Document", file=sys.stderr)
            return 2
    if args.action == "write":
        try:
            files.writable(args.root)
        except ValueError as error:
            print(error, file=sys.stderr)
            return 2
        from bezalel import ark

        assembled = Path(args.root).resolve() == (files.INSTALL / "rules").resolve()
        # The checkout's install is rebuilt from the core and the arks: each document is written where it came from too.
        try:
            kept = {path: ark.origin(path, files.INSTALL, files.CHECKOUT) if assembled else None for path in found}
        except ark.ArkError as error:
            print(error, file=sys.stderr)
            return 2
        for path, (_, sheets, sources) in found.items():
            mapdoc.write(path, sheets, sources)
            if kept[path]:
                kept[path].parent.mkdir(parents=True, exist_ok=True)
                kept[path].write_bytes(path.read_bytes())
            print(kept[path] or path)
        return 0
    changed = {path: mapdoc.differences(path, sheets) for path, (_, sheets, _) in found.items()}
    for path, lines in changed.items():
        for line in lines:
            print(f"{path}: {line}")
    # `diff` reports what a steward changed; `check` fails on it (CI).
    return 1 if args.action == "check" and any(changed.values()) else 0


def _check(args):
    """Each rules file checked as a run checks it, offline, so an agent that
    edited one as text never writes Python to see whether it still holds."""
    results = files.check(args.source or None, Path(args.root))
    print(json.dumps(results, indent=2, sort_keys=True))
    return 0 if all(value == "ok" for value in results.values()) else 1


def _show_try(args):
    """Show one rule page, or serve its interactive loopback UI."""
    from .try_page import MissingFamily, present, press

    directory = Path(args.families) if args.families else None
    if not args.family:
        print(json.dumps({"refused": "Name the family to try."}))
        return 1
    if args.serve:
        if args.button:
            print(json.dumps({"refused": "Do not combine --serve with --button."}))
            return 1
        from .try_server import serve
        try:
            serve(args.family, directory, args.port)
        except (MissingFamily, ValueError) as error:
            print(json.dumps({"refused": str(error)}))
            return 1
        return 0
    inputs = _try_inputs(args.input)
    if inputs is None:
        print(json.dumps({"refused": "An input is name=text."}))
        return 1
    expected, refused = _try_expected(args.expected)
    if refused:
        print(json.dumps(refused))
        return 1
    try:
        if not args.button:
            print(present(args.family, directory))
            return 0
        result = press(args.button, args.family, rule=args.rule, inputs=inputs,
                       expected=expected, path=Path(args.path) if args.path else None,
                       directory=directory)
    except MissingFamily as error:
        print(json.dumps({"refused": str(error)}))
        return 1
    print(json.dumps(result, sort_keys=True))
    if set(result) == {"refused"} or result.get("passed") is False:
        return 1
    return 0


def _try_inputs(pairs):
    found = {}
    for pair in pairs or []:
        name, separator, value = pair.partition("=")
        if not separator or not name:
            return None
        found[name] = value
    return found


def _try_expected(text):
    if not text:
        return None, None
    try:
        return json.loads(text), None
    except json.JSONDecodeError:
        return None, {"refused": "Expected output is not JSON."}


def _results(args) -> dict:
    from bezalel.silver_writer import results

    path = getattr(args, "results", None)
    run_id = getattr(args, "bookkeeping_run", None)
    if path and run_id:
        raise ValueError("Use either --results or --bookkeeping-run, not both")
    if run_id:
        from bezalel.bookkeeping.clean.quality import catalog_results
        return catalog_results(_bookkeeping_quality(run_id))
    return results.load(path) if path else {}


def _bookkeeping_quality(run_id: str) -> dict:
    from bezalel.bookkeeping.clean.cli import configured_bookkeeping
    from bezalel.bookkeeping.clean.quality import aggregate, kept

    bookkeeping = configured_bookkeeping()
    try:
        return kept(bookkeeping, run_id) or aggregate(bookkeeping, run_id)
    finally:
        bookkeeping.close()


def _quality_audit(args) -> int:
    """The end-of-load data quality audit: it reads what the runs kept and counts the filled values, and runs no check.
    A run or a table that cannot be read is said, and the rest is reported."""
    from bezalel import quality_audit
    from bezalel.bookkeeping.clean.cli import configured_bookkeeping
    from bezalel.bookkeeping.clean.quality import aggregate, kept
    from bezalel.database_connections import store_engine
    from bezalel.silver_writer import database

    summaries, landed, derived, unread = [], set(), set(), Counter()
    try:
        bookkeeping = configured_bookkeeping()
    except Exception as error:  # a driver's message quotes the address, password included
        print(f"quality audit: {type(error).__name__}", file=sys.stderr)
        return 1
    try:
        for run in args.bookkeeping_run:
            try:
                summary = kept(bookkeeping, run) or aggregate(bookkeeping, run)
                quality_audit.by_dimension([summary])  # a check of an unknown type refuses this run alone
                summaries.append(summary)
                submission = bookkeeping.status(run, limit=1)["run"]["submission"]
                rules = bookkeeping.artifacts.json(submission["rules"])["body"]
                for name, operation in quality_audit.silver_tables(rules, submission["target"]).items():
                    (derived if operation == "silver.derive" else landed).add(name)
            except Exception as error:  # noqa: BLE001  one run never loses the report
                unread[type(error).__name__] += 1
    finally:
        bookkeeping.close()
    audit = quality_audit.by_dimension(summaries, landed | derived)
    unproven = sum(s.get("units_unknown", 0) for s in summaries)
    print(f"{len(summaries)} of {len(args.bookkeeping_run)} runs read; "
          f"{sum(not s.get('results') for s in summaries)} kept no check result"
          + (f"; at least {unproven:,} units with no evidence" if unproven else "")
          + "".join(f"; {count} runs not fully read ({kind})" for kind, count in sorted(unread.items())))
    print("\n".join(quality_audit.lines(audit, derived - landed)), flush=True)  # before the counts, which take longer
    try:
        engine = store_engine("silver")
        try:
            for name, counted in database.filled(engine, audit):
                print(quality_audit.filled_line(name, counted), flush=True)
        finally:
            engine.dispose()
    except Exception as error:  # noqa: BLE001
        print(f"quality audit: {type(error).__name__}", file=sys.stderr)
        return 1
    return 1 if unread else 0


def _bookkeeping_status(run_id: str) -> dict:
    """Read bounded Bookkeeping execution evidence without exposing its errors."""
    from bezalel.bookkeeping.clean.cli import configured_bookkeeping

    bookkeeping = configured_bookkeeping()
    try:
        return bookkeeping.status(run_id, limit=1000)
    finally:
        bookkeeping.close()


def _catalog_run_status(args, plan: dict, counts: dict, catalog) -> int:
    if getattr(args, "results", None) is not None or getattr(args, "draft_terms", False):
        report = {"ok": False, "status": "failed", "failed_stage": "configuration",
                  "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "not_run"}, "readback": {"status": "not_run"},
                  "cause": "Pipeline status does not accept quality result or draft-term options",
                  "next_action": "Run status with only --bookkeeping-run and --root."}
        report["summary"] = "FAILED: Pipeline status accepts only a Bookkeeping run and Rules root."
        return _catalog_output(report, failure_code=2)
    run_id = getattr(args, "bookkeeping_run", None)
    if not run_id:
        report = {"ok": False, "status": "failed", "failed_stage": "configuration",
                  "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "not_run"}, "readback": {"status": "not_run"},
                  "cause": "A Bookkeeping run is required",
                  "next_action": "Supply --bookkeeping-run with the target run UUID."}
        report["summary"] = "FAILED: Pipeline status requires `--bookkeeping-run`."
        return _catalog_output(report, failure_code=2)
    try:
        snapshot = _bookkeeping_status(run_id)
        update = catalog.pipeline_status_from_bookkeeping(plan, Path(args.root), snapshot)
    except (catalog.CatalogError, ValueError, KeyError, OSError) as error:
        report = {"ok": False, "status": "failed", "failed_stage": "bookkeeping",
                  "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "not_run"}, "readback": {"status": "not_run"},
                  "cause": ("Bookkeeping run has no unique planned target Pipeline"
                            if isinstance(error, catalog.CatalogError) else
                            "Bookkeeping run status is unavailable"),
                  "next_action": "Check the Bookkeeping run and its configured source/target, then retry."}
        report["summary"] = "FAILED: Bookkeeping run status could not be mapped to a target Pipeline."
        return _catalog_output(report)
    except Exception as error:
        from sqlalchemy.exc import SQLAlchemyError
        from bezalel.bookkeeping.clean.config import Blocked
        if not isinstance(error, (SQLAlchemyError, Blocked)):
            raise
        report = {"ok": False, "status": "failed", "failed_stage": "bookkeeping",
                  "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "not_run"}, "readback": {"status": "not_run"},
                  "cause": "Bookkeeping could not provide verified run status",
                  "next_action": "Check Bookkeeping database access and the run's retained status."}
        report["summary"] = "FAILED: Bookkeeping run status is unavailable."
        return _catalog_output(report)

    url, token = os.environ.get("OPENMETADATA_URL"), os.environ.get("OPENMETADATA_TOKEN")
    endpoint = catalog.endpoint_identity(url)
    if not url or not token:
        report = {"ok": False, "status": "failed", "failed_stage": "configuration",
                  "endpoint": endpoint, "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "not_run"}, "readback": {"status": "not_run"},
                  "cause": "OpenMetadata endpoint or bot token is not configured",
                  "next_action": "Set OPENMETADATA_URL and OPENMETADATA_TOKEN, then rerun status."}
        report["summary"] = (f"FAILED: Pipeline status configuration for {endpoint or 'OpenMetadata'}; "
                             "set OPENMETADATA_URL and OPENMETADATA_TOKEN.")
        return _catalog_output(report, failure_code=2)
    completed_writes = 0
    write_attempts = 0
    try:
        api_call = catalog.connect(url, token)

        def call(method, path, body=None, params=None):
            nonlocal completed_writes, write_attempts
            is_write = method in ("POST", "PUT", "PATCH", "DELETE")
            if is_write:
                write_attempts += 1
            answer = api_call(method, path, body, params)
            if is_write:
                completed_writes += 1
            return answer

        catalog.publish_pipeline_status(plan, call, update)
    except catalog.CatalogError as error:
        cause = _catalog_cause(error, catalog)
        missing_pipeline = "target Pipeline is not published" in str(error)
        rejected = re.search(r"HTTP 4\d\d\b", cause) is not None
        status = "failed" if missing_pipeline or rejected or write_attempts == 0 else "partial"
        report = {"ok": False, "status": status,
                  "failed_stage": "precondition" if missing_pipeline else "publish",
                  "endpoint": endpoint, "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "rejected" if rejected else
                              "partial" if write_attempts else "not_run",
                              "completed_write_requests": completed_writes},
                  "readback": {"status": "failed" if "readback" in str(error) else "not_run"},
                  "cause": cause,
                  "next_action": ("Run `rules catalog publish` to create or migrate the target Pipeline, then retry."
                                  if missing_pipeline else
                                  "Check the OpenMetadata token and Pipeline status permission, then retry."
                                  if rejected else
                                  "Run the read-only catalog check before retrying status publication.")}
        report["summary"] = f"{status.upper()}: Pipeline status was not confirmed at {endpoint}: {cause}."
        return _catalog_output(report)

    status = update["status"]
    failed_tasks = sum(task["executionStatus"] == "Failed" for task in status.get("taskStatus") or [])
    report = {"ok": True, "status": "confirmed", "endpoint": endpoint,
              "plan": {"status": "ready", "counts": counts},
              "pipeline_status": {"execution_status": status["executionStatus"],
                                  "failed_tasks": failed_tasks},
              "publish": {"status": "sent", "completed_write_requests": 1},
              "readback": {"status": "matched"},
              "next_action": None}
    report["summary"] = (f"CONFIRMED: target Pipeline status read back from {endpoint} as "
                         f"{status['executionStatus']}; {failed_tasks} failed task(s) recorded.")
    return _catalog_output(report)


def _catalog_cause(error, catalog) -> str:
    """Summarize API failures without returning response bodies or endpoint data."""
    if not isinstance(error, catalog.CatalogError):
        return type(error).__name__
    message = str(error)
    if "Bookkeeping target Pipeline is not published" in message:
        return "The target Pipeline is not published yet"
    if "Bookkeeping Pipeline status readback did not match" in message:
        return "OpenMetadata Pipeline status readback did not match"
    if "quality result readback mismatch after send" in message:
        return "OpenMetadata quality result readback mismatch after send"
    if "quality result readback mismatch" in message:
        return "OpenMetadata quality result readback mismatch after bounded correction"
    status = re.search(r"\bHTTP (\d{3})\b", message)
    if status:
        return f"OpenMetadata returned HTTP {status.group(1)}"
    if "did not answer" in message:
        return "OpenMetadata endpoint did not answer"
    if "invalid JSON" in message:
        return "OpenMetadata returned an invalid response"
    if "named" in message or "identity" in message:
        return "OpenMetadata returned an unexpected object identity"
    return "OpenMetadata request failed"


def _catalog_counts_text(counts: dict) -> str:
    lineage = counts["lineage"]
    return (f"{counts['domains']} domains, {counts['glossaries']} glossaries, "
            f"{counts['glossary_terms']} terms, {counts['assets']} assets, "
            f"{counts['quality_definitions']} quality definitions, {counts['quality_cases']} quality cases, "
            f"{counts['products']} products, "
            f"{counts['pipelines']} load-job pipelines in {counts['pipeline_services']} PipelineServices, "
            f"{counts['lineage_steps']} lineage steps, {sum(lineage.values())} lineage edges")


def _catalog_removed_text(removed: dict) -> str:
    counts = [f"{count} {kind}" for kind, count in sorted(removed.items()) if count]
    total = sum(removed.values())
    return f"{total} owned objects" + (f" ({', '.join(counts)})" if counts else "")


def _catalog_output(report: dict, *, failure_code: int = 1) -> int:
    print(report["summary"], file=sys.stderr)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else failure_code


def _catalog(args):
    """Plan, reconcile and read back the catalog with stage-specific outcomes."""
    from . import catalog

    try:
        plan = catalog.plan(Path(args.root))
    except (catalog.CatalogError, ValueError) as error:
        cause = _catalog_cause(error, catalog)
        report = {"ok": False, "status": "failed", "failed_stage": "plan", "cause": cause,
                  "next_action": "Correct the Rules configuration and rerun `rules catalog plan`.",
                  "summary": f"FAILED: catalog plan: {cause}. Correct the Rules configuration and retry."}
        return _catalog_output(report)

    counts = catalog.plan_counts(plan)
    if args.action == "plan":
        print(f"PENDING: catalog plan only; {_catalog_counts_text(counts)}. Nothing was sent.", file=sys.stderr)
        print(json.dumps(plan, indent=2, sort_keys=True))
        return 0

    if args.action == "status":
        return _catalog_run_status(args, plan, counts, catalog)

    quality_summary = None
    try:
        if getattr(args, "bookkeeping_run", None):
            quality_summary = _bookkeeping_quality(args.bookkeeping_run)
            from bezalel.bookkeeping.clean.quality import catalog_results
            results = catalog_results(quality_summary)
        else:
            results = _results(args)
    except (ValueError, KeyError, OSError) as error:
        report = {"ok": False, "status": "failed", "failed_stage": "quality_evidence",
                  "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "not_run"}, "readback": {"status": "not_run"},
                  "cause": "Bookkeeping quality evidence is incomplete or invalid",
                  "next_action": "Complete and verify the Bookkeeping run, then retry with --bookkeeping-run."}
        report["summary"] = (f"FAILED: quality evidence unavailable ({type(error).__name__}); "
                             "complete and verify the Bookkeeping run.")
        return _catalog_output(report)
    except Exception as error:
        from sqlalchemy.exc import SQLAlchemyError
        if not isinstance(error, SQLAlchemyError):
            raise
        report = {"ok": False, "status": "failed", "failed_stage": "quality_evidence",
                  "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "not_run"}, "readback": {"status": "not_run"},
                  "cause": "Bookkeeping could not be read",
                  "next_action": "Check the loader file's access to Bookkeeping, then retry with --bookkeeping-run."}
        report["summary"] = "FAILED: cannot read Bookkeeping quality evidence. Check Bookkeeping access and retry."
        return _catalog_output(report)

    if quality_summary and quality_summary.get("status") == "unknown" and not results:
        report = {"ok": False, "status": "pending", "failed_stage": "quality_evidence",
                  "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "not_run"}, "readback": {"status": "not_run"},
                  "quality": quality_summary,
                  "cause": "No verified per-check counts are available for this incomplete run",
                  "next_action": "Complete or reconcile work and retry; no zero-count result was fabricated."}
        report["summary"] = (f"PENDING: Bookkeeping run {quality_summary.get('run_id')} is incomplete/unknown; "
                              "there are no verified check counts to publish. No zero-count result was fabricated.")
        return _catalog_output(report)

    url, token = os.environ.get("OPENMETADATA_URL"), os.environ.get("OPENMETADATA_TOKEN")
    endpoint = catalog.endpoint_identity(url)
    if not url or not token:
        report = {"ok": False, "status": "failed", "failed_stage": "configuration",
                  "endpoint": endpoint, "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "not_run"}, "readback": {"status": "not_run"},
                  "cause": "OpenMetadata endpoint or bot token is not configured",
                  "next_action": "Set OPENMETADATA_URL and OPENMETADATA_TOKEN, then rerun the command."}
        report["summary"] = (f"FAILED: catalog configuration for {endpoint or 'OpenMetadata'}; "
                             "set OPENMETADATA_URL and OPENMETADATA_TOKEN, then retry.")
        return _catalog_output(report, failure_code=2)

    from bezalel import ark

    if not (Path(args.root) / ark.RECORD).is_file():
        report = {"ok": False, "status": "failed", "failed_stage": "root", "endpoint": endpoint,
                  "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "not_run"}, "readback": {"status": "not_run"},
                  "cause": f"{args.root} is a core-only rules folder: no ark is installed in it",
                  "next_action": "Run `bezalel ark assemble` and use its install/rules folder."}
        report["summary"] = (f"FAILED: {args.root} holds no installed ark ({ark.RECORD} is missing), so it plans "
                             "less than the catalog holds. Nothing was sent; run `bezalel ark assemble` and use install/rules.")
        return _catalog_output(report, failure_code=2)

    try:
        api_call = catalog.connect(url, token)
    except (catalog.CatalogError, ValueError) as error:
        cause = _catalog_cause(error, catalog)
        report = {"ok": False, "status": "failed", "failed_stage": "connect", "endpoint": endpoint,
                  "plan": {"status": "ready", "counts": counts}, "publish": {"status": "not_run"},
                  "readback": {"status": "not_run"}, "cause": cause,
                  "next_action": "Check the OpenMetadata endpoint and bot token, then retry."}
        report["summary"] = f"FAILED: cannot connect to {endpoint}: {cause}. Check endpoint and token."
        return _catalog_output(report)

    completed_writes = 0

    def call(method, path, body=None, params=None):
        nonlocal completed_writes
        answer = api_call(method, path, body, params)
        if method in ("POST", "PUT", "PATCH", "DELETE"):
            completed_writes += 1
        return answer

    if args.action == "check":
        try:
            result = catalog.verify(plan, call, results=results)
        except catalog.CatalogError as error:
            cause = _catalog_cause(error, catalog)
            report = {"ok": False, "status": "partial", "failed_stage": "readback", "endpoint": endpoint,
                      "plan": {"status": "ready", "counts": counts}, "publish": {"status": "not_run"},
                      "readback": {"status": "failed", "ok": False}, "cause": cause,
                      "next_action": "Restore API access and rerun the read-only `rules catalog check`."}
            report["summary"] = f"PARTIAL: readback from {endpoint} failed: {cause}. Retry the read-only check."
            return _catalog_output(report)
        report = {"ok": result["ok"], "status": "confirmed" if result["ok"] else "partial",
                  "endpoint": endpoint, "plan": {"status": "ready", "counts": counts},
                  **({"quality": quality_summary} if quality_summary else {}),
                  "publish": {"status": "not_run"},
                  "readback": {"status": "matched" if result["ok"] else "drift",
                               **result,
                               "scope": ["database service", "databases", "schemas", "tables",
                                         "per-source PipelineServices", "Pipelines and tasks",
                                         "table-to-table lineage", "pipeline-to-table lineage"]},
                  "next_action": None if result["ok"] else
                      "Review readback differences, then rerun `rules catalog publish` and `check`."}
        quality_label = ("quality evidence is incomplete/unknown; verified counts only" if quality_summary and
                         quality_summary.get("status") == "unknown" else None)
        report["summary"] = (f"CONFIRMED: readback from {endpoint} matches its checked scope; "
                             f"{_catalog_counts_text(counts)}; "
                             f"{result.get('quality_results_confirmed', 0)} per-load quality result(s) confirmed"
                             f"{'; ' + quality_label if quality_label else ''}." if result["ok"] else
                             f"PARTIAL: readback from {endpoint} found {len(result['differences'])} difference(s). "
                             "Review the differences and reconcile the catalog.")
        return _catalog_output(report)

    try:
        sent = catalog.publish(plan, call, draft_terms=args.draft_terms, results=results)
    except catalog.CatalogError as error:
        cause = _catalog_cause(error, catalog)
        rejected = re.search(r"HTTP 4\d\d\b", cause) is not None and completed_writes == 0
        quality_readback_failed = "quality result readback mismatch" in cause
        status = "failed" if rejected else "partial"
        failed_stage = "readback" if quality_readback_failed else "publish"
        report = {"ok": False, "status": status, "failed_stage": failed_stage, "endpoint": endpoint,
                  "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "failed" if rejected else "partial", "completed_write_requests": completed_writes,
                              "created": None, "updated": None,
                              "created_updated_counts": "unavailable", "removed": None,
                              "removed_counts_status": "unavailable"},
                  "readback": {"status": "failed" if quality_readback_failed else "not_run",
                               **({"ok": False} if quality_readback_failed else {})}, "cause": cause,
                  "next_action": ("Inspect the exact quality-result timestamp with the read-only `rules catalog check`; "
                                  "do not resend until the held result is understood."
                                  if quality_readback_failed else
                                  "Correct the rejected request or bot permissions, then retry publication."
                                  if rejected else
                                  "Run the read-only `rules catalog check` before retrying publication.")}
        report["summary"] = (f"PARTIAL: quality result readback from {endpoint} did not confirm the one permitted "
                              f"correction: {cause}. Inspect with read-only check before retrying."
                              if quality_readback_failed else
                              f"FAILED: publish to {endpoint} was rejected: {cause}. Correct the request and retry."
                              if rejected else
                              f"PARTIAL: publish to {endpoint} stopped after {completed_writes} confirmed write "
                              f"request(s): {cause}. Check readback before retrying.")
        return _catalog_output(report)

    try:
        verified = catalog.verify(plan, call, results=results)
    except catalog.CatalogError as error:
        cause = _catalog_cause(error, catalog)
        report = {"ok": False, "status": "partial", "failed_stage": "readback", "endpoint": endpoint,
                  "plan": {"status": "ready", "counts": counts},
                  "publish": {"status": "sent", "completed_write_requests": completed_writes,
                              "created": None, "updated": None,
                              "created_updated_counts": "unavailable", "removed": sent["removed"],
                              "removed_counts_status": "available",
                              "response": sent},
                  "readback": {"status": "failed", "ok": False}, "cause": cause,
                  "next_action": "Restore API access and rerun the read-only `rules catalog check`."}
        report["summary"] = f"PARTIAL: publish reached {endpoint}, but readback failed: {cause}. Retry check."
        return _catalog_output(report)

    report = {"ok": verified["ok"], "status": "confirmed" if verified["ok"] else "partial",
              "endpoint": endpoint, "plan": {"status": "ready", "counts": counts},
              **({"quality": quality_summary} if quality_summary else {}),
              "publish": {"status": "sent", "completed_write_requests": completed_writes,
                          "quality_results_sent": sent.get("quality_results_sent", 0),
                          "created": None, "updated": None,
                          "created_updated_counts": "unavailable", "removed": sent["removed"],
                          "removed_counts_status": "available",
                          "response": sent},
              "readback": {"status": "matched" if verified["ok"] else "drift",
                           **verified,
                           "scope": ["database service", "databases", "schemas", "tables",
                                     "per-source PipelineServices", "Pipelines and tasks",
                                     "table-to-table lineage", "pipeline-to-table lineage"]},
              "next_action": None if verified["ok"] else
                  "Review readback differences, then rerun `rules catalog publish` and `check`."}
    if verified["ok"]:
        report["summary"] = (f"CONFIRMED: publish and checked readback scope matched at {endpoint}; "
                             f"{_catalog_counts_text(counts)}. Removed {_catalog_removed_text(sent['removed'])}; "
                             f"{verified.get('quality_results_confirmed', 0)} per-load quality result(s) confirmed; "
                             f"{'quality evidence is incomplete/unknown with verified counts only; ' if quality_summary and quality_summary.get('status') == 'unknown' else ''}"
                             "created/updated counts unavailable.")
    else:
        report["failed_stage"] = "readback"
        report["summary"] = (f"PARTIAL: publish reached {endpoint}, but readback found "
                             f"{len(verified['differences'])} difference(s). Removed "
                             f"{_catalog_removed_text(sent['removed'])}; review and reconcile.")
    return _catalog_output(report)


def register(subparsers):
    parser = subparsers.add_parser("rules", help="The rules files: check them, register them in MDM, submit a run")
    commands = parser.add_subparsers(dest="rules_command", required=True)
    from .sequence import register as register_sequence
    register_sequence(commands)
    # init and migrate both create the Rules Database's table: "migrate" means a schema upgrade in every store.
    for name, help_text in (("init", "Create the Rules Database's table (first time; rerunning changes nothing)"),
                            ("migrate", "Upgrade the Rules Database's table after a schema change")):
        schema = commands.add_parser(name, help=help_text)
        schema.add_argument("--agent-role", default="rules_agent")
        schema.add_argument("--registrar-role", default="rules_governance",
                            help="The login that registers rules for MDM (`rules register`)")
        schema.add_argument("--deployer-role", default=None,
                            help="The group that may add to the policy table alone (`rules deploy`); named where provisioning made it")
        schema.set_defaults(handler=_handle)
    deploying = commands.add_parser("deploy", help="Deploy the merge rules: add the rules files' policy to the policy table "
                                    "and write nothing else (rerunning changes nothing); a run uses no rule that is not deployed")
    deploying.add_argument("--root", default=str(files.ROOT))
    deploying.add_argument("--check", action="store_true", help="Only say whether the rules files' policy is deployed (reads, writes nothing)")
    deploying.set_defaults(handler=_handle)
    registering = commands.add_parser("register", help="Register the merge rules and the sources' Dataset Contracts "
                                      "for MDM from the files (rerunning changes nothing)")
    registering.add_argument("--source", action="append", help="Only this source (repeatable); default every source")
    registering.add_argument("--root", default=str(files.ROOT))
    registering.add_argument("--no-policy", action="store_true", help="Register the Dataset Contracts only: the merge rules are deployed by `rules deploy`")
    registering.set_defaults(handler=_handle)
    mapping = commands.add_parser(
        "mapdoc", help="The Mapping Documents (spreadsheets) generated from the rules files")
    mapping.add_argument("action", choices=("write", "diff", "check"),
                         help="write: regenerate, keeping Notes; diff: what a workbook changed; "
                              "check: fail when any workbook differs from its rules")
    mapping.add_argument("--only", help="One source, entity type, standalone pipeline or relationships")
    mapping.add_argument("--root", default=str(files.ROOT))
    mapping.set_defaults(handler=_mapdoc)
    held = commands.add_parser(
        "inventory", help="The inventory every destination reads, made from the rules files (no file holds it)")
    held.add_argument("--odcs", nargs=2, metavar=("SOURCE", "TABLE"),
                      help="One table of the inventory as an Open Data Contract Standard contract")
    held.add_argument("--root", default=str(files.ROOT))
    held.set_defaults(handler=_inventory)
    catalog = commands.add_parser(
        "catalog", help="The Data Catalog (OpenMetadata), published one way from the rules files")
    catalog.add_argument("action", choices=("plan", "publish", "check", "status"),
                         help="plan: preview; publish: reconcile; check: read back; status: publish a Bookkeeping run status")
    catalog.add_argument("--root", default=str(files.ROOT))
    catalog.add_argument("--results", type=Path,
                         help="publish, check: silver quality results JSON file of a direct silver run")
    catalog.add_argument("--bookkeeping-run",
                         help="publish/check: verified quality receipts; status: update the target Pipeline from this run")
    catalog.add_argument("--draft-terms", action="store_true",
                         help="publish: set every glossary term to Draft (a steward approves it); "
                              "by default the server's own status is left alone")
    catalog.set_defaults(handler=_catalog)
    audit = commands.add_parser(
        "quality-audit", help="What runs' quality checks and the loaded silver tables say, by data quality dimension")
    audit.add_argument("--bookkeeping-run", action="append", required=True, help="A run to read; repeat for each")
    audit.set_defaults(handler=_quality_audit)
    check = commands.add_parser("check", help="Check each rules file, offline: it loads, its targets and "
                                "acquisition hold, the merge rules pass. A run makes the same check")
    check.add_argument("--source", action="append", help="Only this source (repeatable); default every file")
    check.add_argument("--root", default=str(files.ROOT))
    check.set_defaults(handler=_check)
    trying = commands.add_parser(
        "try", help="Try one rule: show its page or open an interactive local UI")
    trying.add_argument("--family", help="The family to try")
    trying.add_argument("--families", help="The folder of family files")
    trying.add_argument("--button", choices=("Try", "Show the full rule", "Keep a copy", "Store this draft"),
                        help="Press one button. Omit it to show the page")
    trying.add_argument("--rule", default="")
    trying.add_argument("--expected", default="", help="The expected output, as JSON")
    trying.add_argument("--input", action="append", default=None, help="One pasted input, as name=text")
    trying.add_argument("--path", help="The path Keep a copy would write, once that button is available")
    trying.add_argument("--serve", action="store_true", help="Open the interactive page on loopback")
    trying.add_argument("--port", type=int, default=0, help="Local server port (default: choose an available port)")
    trying.set_defaults(handler=_show_try)
    entity_types = commands.add_parser("entity-types", help="Where each source's records get their entity type")
    entity_types.set_defaults(handler=_handle)
    for operation in ("status", "run"):
        command = commands.add_parser(operation)
        _selection(command)
        if operation == "run":
            command.add_argument("--target", required=True)
            command.add_argument("--root", default=str(files.ROOT), help="The rules folder the run freezes")
            command.add_argument("--feed", help="Exact acquisition feed identity")
            command.add_argument("--input-manifest")
            command.add_argument("--input-sha256")
            command.add_argument("--resume-run-id")
            command.add_argument("--work-run-id", help="Do the work of this run of a target at grain `run`, in "
                                 "this process, and complete it (safe to repeat on a stopped run)")
            command.add_argument("--workers", type=int, default=1,
                                 help="With --work-run-id: units of one step worked at once, each in its own process")
            command.add_argument("--capture-run", help="With --work-run-id: the capture run of the load that drives this "
                                 "work, which names the process to the load's scheduler")
            command.add_argument("--limit", type=int, default=100)
        command.set_defaults(handler=_handle)
