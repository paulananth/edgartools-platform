"""MDM command handlers: preparation, queries and publication requests."""

from __future__ import annotations

import json
from datetime import datetime, timezone


from .connections import mdm_engine


def prepare_capture(args) -> int:
    from .target_manifest import run_arguments, write_manifest

    facts, run_files = run_arguments(args.fact, args.file)
    report = write_manifest(
        facts=facts,
        run_files=run_files,
        source=args.source,
        target=args.target,
        capture=args.capture,
        documents=args.documents,
        capture_run=args.capture_run,
        output=args.output,
        as_of=args.as_of,
        revision=args.revision,
        force=args.all,
        defer_builds=args.defer_builds,
    )
    print(json.dumps(report, sort_keys=True))
    return 0


def _steward(args, decide) -> int:
    """Run one steward decision: `decide(store, settings_of, at)` previews or writes, and its report is printed."""
    from functools import cache

    from bezalel.mastering.store import open_store
    from bezalel.rules import registry
    from bezalel.workers.mastering_merge import _settings

    at = datetime.now(timezone.utc).isoformat()
    engine = mdm_engine(restricted=True)
    rules = registry.engine()
    db = open_store(engine)
    manifest = {"policy_digest": args.policy_digest, "as_of": at}
    try:
        report = decide(db, cache(lambda entity_type: _settings(rules, manifest, entity_type)), at)
    except ValueError:
        raise
    except Exception as error:  # a driver's message quotes the address, password included
        raise SystemExit(f"steward: {type(error).__name__}") from None
    finally:
        db.close()
        engine.dispose()
        rules.dispose()
    print(json.dumps(report, sort_keys=True))
    return 0


def steward_join(args) -> int:
    """Join golden records that are one thing (data-gaps 29): previews unless `--confirm`."""
    from pathlib import Path

    from bezalel.mastering import steward

    pairs = [(left, right) for left, right in json.loads(Path(args.pairs).read_text())]
    return _steward(args, lambda db, settings_of, at: steward.join(
        db, settings_of, pairs=pairs, actor=args.by, reason=args.reason, at=at, confirm=args.confirm))


def steward_split(args) -> int:
    """Split a consolidation a rule made (ticket 142): previews unless `--confirm`."""
    from bezalel.mastering import steward

    return _steward(args, lambda db, settings_of, at: steward.split(
        db, settings_of, merge_id=args.merge, actor=args.by, reason=args.reason, at=at, confirm=args.confirm))
