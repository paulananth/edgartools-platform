"""mastering.merge: the preparation's manifest through the three-operation merge, one file a batch.

The envelope's input is the manifest `mdm.prepare` wrote. Each batch's records go to `merge_file`,
which commits one file at a time, so a retry skips what is done. The receipt names each file and its
record count, and the check reads the same rows back. The database lock, not a
lease, keeps writers apart.
"""
from __future__ import annotations

import json
import hashlib
import os
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

CHECK = "mdm.committed"
QUALITY_CHECK = "mdm.quality.evidence.v1"


def runtime_files() -> list[Path]:
    from bezalel import mastering
    from bezalel.mastering import merge, store
    from bezalel.mdm import connections, execution

    return [Path(mastering.__file__), Path(merge.__file__), Path(store.__file__), Path(connections.__file__),
            *execution.runtime_files()]


def _stage(envelope: dict, artifacts, folder: Path) -> tuple[Path, dict]:
    """The manifest and each input file it names, by their own digests."""
    from bezalel.mdm import limits

    raw = artifacts.verified(envelope["input"], max_bytes=limits.MANIFEST_BYTES)
    manifest = json.loads(raw)
    path = folder / "manifest.json"
    path.write_bytes(raw)
    base = envelope["input"]["uri"].rsplit("/", 1)[0]
    for batch in manifest.get("batches", []):
        spec = batch.get("input")
        if spec is None:
            continue
        name = Path(spec["path"])
        if name.is_absolute() or ".." in name.parts or name == Path("manifest.json"):
            raise ValueError("A manifest input must be a file beside the manifest")
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(artifacts.verified({"uri": f"{base}/{name.as_posix()}", "sha256": spec["sha256"]},
                                              max_bytes=limits.RECORDS_FILE_BYTES))
    return path, manifest


def _engine(*, restricted: bool):
    from bezalel.mdm.connections import mdm_engine

    return mdm_engine(restricted=restricted)


def _settings(rules, manifest: dict, kind: str):
    from bezalel.mastering.merge import Settings
    from bezalel.rules import registry

    with rules.connect() as conn:
        policy = registry.policy(conn, manifest["policy_digest"])
    if policy is None:
        raise ValueError("The manifest's policy is not deployed: deploy the rules first (`rules deploy`)")
    return Settings(policy, manifest["policy_digest"], kind, manifest["as_of"])


def _quiet(rules, deferred: list[dict], known: dict) -> dict:
    """The reasons each source leaves quiet; a source's contract is read once a unit, kept in `known`."""
    from bezalel.rules import registry

    missing = {r["source_code"] for r in deferred} - known.keys()
    if missing:
        with rules.connect() as conn:
            contracts = registry.first_contracts(conn, missing)
        known.update({code: set(body.get("nonblocking_deferred_reasons", [])) for code, body in contracts.items()})
    return {r["source_code"]: known[r["source_code"]] for r in deferred if r["source_code"] in known}


EVENT_TYPE = "batch.merged"


def _batch_key(source: str, identity: str, spec: dict) -> str:
    """One batch's Change Journal key: its source, the identity it was read under, its content hash and its file."""
    return f"{EVENT_TYPE}:{source}:{identity}:{spec['sha256']}:{spec['path']}"


def _identity(rules, manifest: dict, spec: dict, known: dict) -> str:
    """What a batch's records depend on besides its bytes: the reading, the processing identity its files were read
    under (the source's rules, its slice of the policy and the shared inputs it reads) and the publication it carries,
    so a change another source's files read merges none of its batches again."""
    from bezalel.control_contract import digest
    from bezalel.mdm.store import current_reading

    code = spec["source_code"]
    if code not in known:
        with rules.connect() as conn:
            found = current_reading(conn, code)
        known[code] = None if found is None else found[0]
    if "processing" not in manifest:
        raise ValueError("The merge manifest names no processing identity: prepare its batches again")
    return digest({"processing": manifest["processing"], "reading": known[code], "publication": spec["publication"]})


def _recorded(journal, keys: list[str]) -> dict[str, list[list]]:
    """The files of each batch the journal holds, as [file, records]: the batch is not parsed again."""
    from bezalel.mdm import changed_files

    found = {}
    for start in range(0, len(keys), 400):
        for key, receipt in journal.get_many(changed_files.PRODUCER, keys[start:start + 400]).items():
            found[key] = [item.split(":") for item in receipt["event"]["scope"]["files"].split(",") if item]
    return found


def _record(journal, envelope: dict, manifest: dict, spec: dict, key: str, files: list[dict]) -> None:
    """Record a merged batch after its files committed; a batch another run recorded first keeps its record."""
    from bezalel.change_journal import JournalConflict
    from bezalel.change_journal.store import envelope as event
    from bezalel.mdm import changed_files
    from bezalel.mdm.evidence import instant

    value = event(producer=changed_files.PRODUCER, event_key=key, run_id=envelope["claim"]["run_id"],
                  source=spec["source_code"], feed="mastering", event_type=EVENT_TYPE,
                  occurred_at=instant(manifest["as_of"]).isoformat(),
                  scope={"files": ",".join(f"{f['file']}:{f['records']}" for f in files)},
                  evidence=[{"uri": f"batch:{spec['path']}", "sha256": spec["sha256"]}])
    try:
        journal.append(value)
    except JournalConflict:
        pass


def processes(envelope: dict | None = None) -> int:
    """How many processes one merge unit merges its batches on: the share its load hands it (`processes`),
    else MASTERING_MERGE_PROCESSES, default 1."""
    given = (envelope or {}).get("processes")
    return max(1, int(given if given is not None else os.environ.get("MASTERING_MERGE_PROCESSES", "1")))


def _quality_identity(envelope: dict) -> dict:
    claim = envelope.get("claim") or {}
    if any(not isinstance(claim.get(field), str) or not claim[field]
           for field in ("run_id", "step", "key")):
        raise ValueError("MDM quality evidence requires a Bookkeeping run, step and unit")
    reference = hashlib.sha256(json.dumps([claim["run_id"], claim["step"], claim["key"]],
                                         separators=(",", ":")).encode()).hexdigest()[:24]
    return {"run_id": claim["run_id"], "step": claim["step"], "work_unit_ref": reference}


def _merge_batches(envelope: dict, manifest: dict, folder: str, work: list[tuple[int, str | None]],
                   mapping_versions: dict[str, int]) -> dict[int, dict]:
    """Merge these batches and return their files plus contract-driven check counts."""
    from bezalel.mastering import merge
    from bezalel.mastering.store import open_store
    from bezalel.mdm import changed_files
    from bezalel.mdm.execution import batch_input
    from bezalel.rules import registry

    engine = _engine(restricted=True)
    rules = registry.engine()
    db = open_store(engine)
    known: dict = {}
    settings: dict = {}
    journal = changed_files.journal()
    done: dict[int, dict] = {}
    alone: Counter = Counter()  # the parts that merged alone, by reason: the cost of each reason is read from this
    try:
        for position, key in work:
            batch = manifest["batches"][position]
            found = batch_input(batch, Path(folder), rules, policy_digest=manifest["policy_digest"],
                                mapping_versions=mapping_versions)
            quality = found.get("quality")
            kinds = defaultdict(list)
            for record in found["assertions"]:
                kinds[record["kind"]].append(record)
            deferred = found["deferred"]
            quiet = _quiet(rules, deferred, known)
            files = []
            for kind, records in sorted(kinds.items()) or [("", [])]:
                if kind not in settings:
                    settings[kind] = _settings(rules, manifest, kind)
                made = merge.merge_file(db, settings[kind], records, deferred=deferred, quiet=quiet)
                files.extend(made["files"])
                alone.update(made["alone"])
                deferred = ()
            if key is not None:
                _record(journal, envelope, manifest, batch["input"], key, files)
            done[position] = {"files": files, "quality": quality}
    finally:
        db.close()
        engine.dispose()
        rules.dispose()
        if alone:
            print(json.dumps({"mastering_merge_alone": dict(alone)}, sort_keys=True), file=sys.stderr, flush=True)
    return done


def _quality_for_recorded(envelope: dict, manifest: dict, folder: str, positions: list[int],
                          mapping_versions: dict[str, int]) -> dict[int, dict]:
    """Recompute read-only outcomes for journal-skipped batches under the same reading identity."""
    from bezalel.mdm.execution import batch_input
    from bezalel.rules import registry

    rules = registry.engine()
    try:
        return {position: {"files": [], "quality": batch_input(
            manifest["batches"][position], Path(folder), rules,
            policy_digest=manifest["policy_digest"], mapping_versions=mapping_versions).get("quality")}
                for position in positions}
    finally:
        rules.dispose()


def _attach_replayed_quality(done: dict[int, dict], replayed: dict[int, dict]) -> dict[int, dict]:
    """Attach recomputed outcomes without discarding the journal's committed-file receipt."""
    for position, value in replayed.items():
        if position not in done:
            raise ValueError("Replayed quality names a batch without a committed merge receipt")
        done[position] = {**done[position], "quality": value["quality"]}
    return done


def _quality_receipt(envelope: dict, outcomes: list[dict | None], observed_at: str) -> dict:
    identity = _quality_identity(envelope)
    grouped = {}
    for outcome in outcomes:
        if not outcome:
            continue
        source = outcome["table"]
        target = grouped.setdefault(source, {"table": source, "rule_version": outcome["version"], "checks": {}})
        if target["rule_version"] != outcome["version"]:
            raise ValueError("One source unit contains conflicting quality versions")
        for name, check in outcome["checks"].items():
            item = target["checks"].setdefault(name, {"kind": check["kind"],
                "failure_action": check["failure_action"], "rows_checked": 0,
                "rows_failed": 0, "rows_expected": 0, "rows_unknown": 0})
            if (item["kind"], item["failure_action"]) != (check["kind"], check["failure_action"]):
                raise ValueError("One source unit contains conflicting check definitions")
            for field in ("rows_checked", "rows_failed", "rows_expected", "rows_unknown"):
                if check[field] < 0 or item[field] > 2**63 - 1 - check[field]:
                    raise ValueError("MDM quality evidence count exceeds signed 64-bit storage")
                item[field] += check[field]
    return {"version": 1, **identity, "observed_at": observed_at,
            "sources": [grouped[key] for key in sorted(grouped)]}


def _retained_observation(envelope: dict, artifacts, quality_identity: dict) -> str | None:
    try:
        receipt = json.loads(artifacts.read(envelope["output"]))
    except (ValueError, TypeError, json.JSONDecodeError):
        return None
    quality = receipt.get("quality") if isinstance(receipt, dict) else None
    if not isinstance(quality, dict) or any(quality.get(key) != value for key, value in quality_identity.items()):
        return None
    value = quality.get("observed_at")
    return value if isinstance(value, str) and value else None


def _spread(work: list, count: int) -> list[list]:
    """The work dealt out to `count` processes in turn, so each gets a share of every stretch of the manifest."""
    return [work[turn::count] for turn in range(count)]


def _in_lanes(task, before: tuple, items: list, lanes: int, after: tuple = ()) -> dict:
    """`task(*before, share, *after)` for each share of the items dealt out to the lanes, one process a share when
    there is more than one; the answers joined."""
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    shares = [share for share in _spread(items, max(1, min(lanes, len(items)))) if share]
    if len(shares) <= 1:
        return task(*before, shares[0], *after) if shares else {}
    joined: dict = {}
    with ProcessPoolExecutor(len(shares), mp_context=get_context("spawn")) as pool:
        for part in [pool.submit(task, *before, share, *after) for share in shares]:
            joined.update(part.result())
    return joined


def execute(envelope: dict, artifacts) -> dict:
    from bezalel.mdm import changed_files

    checks = set(envelope["checks"])
    if checks not in ({CHECK}, {CHECK, QUALITY_CHECK}):
        raise ValueError(f"mastering.merge verifies {CHECK}, with optional {QUALITY_CHECK}")
    from bezalel.rules import registry

    rules = registry.engine()
    readings: dict = {}
    journal = changed_files.journal()
    with tempfile.TemporaryDirectory(prefix="mastering-") as folder:
        try:
            path, manifest = _stage(envelope, artifacts, Path(folder))
            keys = {}
            for position, batch in enumerate(manifest["batches"]):
                spec = batch.get("input")
                if spec is not None:
                    keys[position] = _batch_key(spec["source_code"], _identity(rules, manifest, spec, readings), spec)
            recorded = _recorded(journal, list(keys.values()))
        finally:
            rules.dispose()
        done = {position: {"files": [{"file": name, "records": int(count)} for name, count in recorded[key]],
                           "quality": None}
                for position, key in keys.items() if key in recorded}
        work = [(position, keys.get(position)) for position in range(len(manifest["batches"])) if position not in done]
        lanes, before = processes(envelope), (envelope, manifest, str(path.parent))
        if QUALITY_CHECK in checks and done:
            replayed_quality = _in_lanes(_quality_for_recorded, before, sorted(done), lanes, (readings,))
            done = _attach_replayed_quality(done, replayed_quality)
        done.update(_in_lanes(_merge_batches, before, work, lanes, (readings,)))
    files = sorted((item for position in sorted(done) for item in done[position]["files"]), key=lambda item: item["file"])
    receipt = {"version": 1, "files": files}
    if QUALITY_CHECK in checks:
        identity = _quality_identity(envelope)
        previous = _retained_observation(envelope, artifacts, identity)
        observed_at = previous or datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        receipt["quality"] = _quality_receipt(
            envelope, [done[position]["quality"] for position in sorted(done)], observed_at)
    return artifacts.put_bytes(envelope["output"], json.dumps(receipt, sort_keys=True,
                                                              separators=(",", ":")).encode())


def check(envelope: dict, artifacts) -> tuple[dict, list]:
    from bezalel.mastering.store import open_store

    if envelope["candidate"]["uri"] != envelope["output"]:
        raise ValueError("Candidate URI differs from the intended output")
    receipt = json.loads(artifacts.verified(envelope["candidate"], max_bytes=64 * 1024 * 1024))
    claimed = receipt["files"]
    requested = set(envelope["checks"])
    if requested not in ({CHECK}, {CHECK, QUALITY_CHECK}):
        raise ValueError(f"mastering.merge verifies {CHECK}, with optional {QUALITY_CHECK}")
    engine = _engine(restricted=False)
    db = open_store(engine)
    try:
        held = db.done_files([item["file"] for item in claimed])
    finally:
        db.close()
        engine.dispose()
    if len(held) != len({item["file"] for item in claimed}) or any(held[i["file"]] != i["records"] for i in claimed):
        raise ValueError("The receipt differs from what mastering holds")
    verified = {CHECK: True}
    if QUALITY_CHECK in requested:
        quality = receipt.get("quality")
        identity = _quality_identity(envelope)
        if (not isinstance(quality, dict) or quality.get("version") != 1
                or any(quality.get(key) != value for key, value in identity.items())
                or not isinstance(quality.get("observed_at"), str)
                or not isinstance(quality.get("sources"), list)):
            raise ValueError("MDM quality evidence receipt is absent or mismatched")
        verified[QUALITY_CHECK] = True
    return verified, []
