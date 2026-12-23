"""silver.land: one source extract's table into a silver table (ticket 169).

The unit's input is a `source.read` output (normally `from` the run's read
step). Its keys say what to take from it:

- `table`: the source extract's table whose rows land;
- `silver`: the registered silver table they land in.

The worker calls the existing silver writer (`land`) once for each artifact
of the source extract, so a table with `append` load mode lands each filer's rows
exactly once, and a retry lands the same rows again with no change. The loader
file names the data database; its MDM schema
finds each linked master's id. Its output is a receipt naming what the
source extract held: rows, distinct keys and a digest of the keys. The check reads
the source extract again, rebuilds the receipt, and reads silver to
confirm the table holds at least that many distinct keys.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import date, datetime, timezone

from bezalel.silver_writer.keyset import KeySet, missing
from bezalel.workers import source_readings

CHECK = "silver.landed"
QUALITY_CHECK = "silver.quality.evidence.v2"
KEYS = {"table", "silver"}
INPUT_BYTES = 16 * 1024**3
INPUT_ROWS = 100_000_000


def _artifacts(envelope: dict, artifacts):
    """Each piece of the unit's source extract, in order; the byte and row budgets are spent across all of them."""
    consumed = rows = 0
    for artifact, used in source_readings.iter_pieces(
            envelope["input"], artifacts, max_bytes=INPUT_BYTES - consumed, max_rows=INPUT_ROWS - rows,
            allow_lookup_receipts=True):
        rows += sum(len(t) for t in artifact["tables"].values() if isinstance(t, list))
        if rows > INPUT_ROWS:
            raise ValueError("silver.land source extracts exceed their row budget")
        consumed = used
        yield artifact


def _rows(artifact: dict, keys: dict) -> list[dict]:
    found = artifact["tables"].get(keys["table"])
    if found is None:
        raise ValueError(f"The source extract has no table {keys['table']}")
    if not isinstance(found, list) or any(not isinstance(row, dict) for row in found):
        raise ValueError("silver.land table rows must be objects")
    return found


def _keys(envelope: dict) -> dict:
    keys = envelope["keys"]
    if not KEYS <= set(keys):
        raise ValueError(f"silver.land needs the unit keys {sorted(KEYS)}")
    return keys


def _key_text(value, column_type: str) -> str:
    """A key value as text; a decimal is written plainly with no trailing zeros, so the places an extract wrote it with
    and the places silver keeps it with name one key; minus zero is zero."""
    if value is None or not column_type.upper().startswith(("DECIMAL", "NUMERIC")):
        return str(value)
    from decimal import Decimal

    number = Decimal(str(value)).normalize()
    return "0" if number == 0 else format(number, "f")


def _tuple(row: dict, spec: dict) -> tuple:
    types = {column["name"]: column["type"] for column in spec["columns"]}
    return tuple(_key_text(row.get(name), types[name]) for name in spec["key"])


DELIVERY_ROWS = 10_000


def _deliveries(spec: dict, artifact_rows):
    """The rows to land together. A landing costs about fifteen database statements whatever its size, and each is a
    round trip to the silver and MDM stores, so a unit's artifacts land in deliveries of up to DELIVERY_ROWS rather
    than one each. The outcome is the one each artifact landed alone would give: a snapshot table keeps one delivery
    for each artifact (a delivery replaces the table's rows); a row repeating a key of the delivery is dropped when
    equal, and when it differs it starts the next delivery, so the store sees the change as before."""
    if spec.get("load_mode") == "snapshot":
        yield from artifact_rows
        return
    batch, held = [], {}
    for rows in artifact_rows:
        for row in rows:
            key = _tuple(row, spec)
            if key in held:
                if held[key] == row:
                    continue
                yield batch
                batch, held = [], {}
            batch.append(row)
            held[key] = row
        if len(batch) >= DELIVERY_ROWS:
            yield batch
            batch, held = [], {}
    if batch:
        yield batch


def _receipt(count: int, seen: KeySet, quality: dict | None = None) -> bytes:
    """What the source extract held for the table: rows, distinct keys and a digest of them (read from the key set in one pass,
    so no copy of every key is ever in memory)."""
    distinct, digest = seen.summary()
    receipt = {"version": 2 if quality is not None else 1, "rows": count,
               "distinct_keys": distinct, "keys_sha256": digest}
    if quality is not None:
        receipt["quality"] = quality
    return json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode()


def _quality_identity(envelope: dict, table: str, spec: dict) -> dict:
    """Stable, source-value-free identity for one work unit's executed checks."""
    claim = envelope.get("claim") or {}
    fields = ("run_id", "step", "key")
    if any(not isinstance(claim.get(field), str) or not claim[field] for field in fields):
        raise ValueError("Version-2 quality evidence requires the Bookkeeping run, step and unit")
    # Bookkeeping keys can contain provider record identifiers. Keep a stable,
    # opaque reference so a result can be correlated back to the unit without
    # copying any source key into the receipt or catalog.
    # The identity names the work unit, never the attempt: a unit re-executed
    # after a lost report writes the same receipt to the same immutable output,
    # so the observation time already written for it is reused.
    binding = json.dumps([claim[field] for field in fields], separators=(",", ":")).encode()
    unit_ref = hashlib.sha256(binding).hexdigest()[:24]
    return {"run_id": claim["run_id"], "step": claim["step"], "work_unit_ref": unit_ref, "table": table,
            "checks": [{"id": item["id"], "kind": item["check"], "failure_action": item["on_fail"]}
                       for item in spec.get("dq_checks") or []]}


def _quality_observation(identity: dict, reports: list[dict], at: str) -> dict:
    """Deterministically combine per-artifact check counts for this work unit."""
    by_id = {item["id"]: {"kind": item["kind"], "failure_action": item["failure_action"],
                          "rows_checked": 0, "rows_failed": 0}
             for item in identity["checks"]}
    checked = flagged = refused = 0
    for report in reports:
        if not report:
            continue
        checked += report["rows_checked"]
        flagged += report["rows_flagged"]
        refused += report["rows_refused"]
        for check_id, outcome in report["checks"].items():
            if check_id not in by_id or outcome["on_fail"] != by_id[check_id]["failure_action"]:
                raise ValueError("Executed quality results differ from the registered silver checks")
            by_id[check_id]["rows_checked"] += report["rows_checked"]
            by_id[check_id]["rows_failed"] += outcome["rows_failed"]
    return {**identity, "observed_at": at,
            "rows_checked": checked, "rows_flagged": flagged, "rows_refused": refused,
            "checks": by_id}


def _retained_observation(envelope: dict, artifacts, identity: dict) -> str | None:
    """The observation time already written for this work unit, when an earlier
    attempt wrote its receipt and its report was lost. The receipt is immutable
    and names the work unit, so a re-execution reuses that time and writes the
    same bytes; a receipt of another unit is never reused."""
    try:
        retained = artifacts.read(envelope["output"])
    except ValueError:  # no receipt has been written for this unit yet
        return None
    try:
        receipt = json.loads(retained)
    except (TypeError, json.JSONDecodeError):
        return None
    quality = receipt.get("quality") if isinstance(receipt, dict) and receipt.get("version") == 2 else None
    if not isinstance(quality, dict):
        return None
    if (quality.get("run_id"), quality.get("step"), quality.get("work_unit_ref")) != (
            identity["run_id"], identity["step"], identity["work_unit_ref"]):
        return None
    observed_at = quality.get("observed_at")
    return observed_at if isinstance(observed_at, str) and observed_at else None


def _recomputed_quality(identity: dict, artifacts, envelope: dict, keys: dict, spec: dict, at: str) -> dict:
    """Recompute outcomes from original unit rows; never read the mutable latest-results file."""
    from bezalel.silver_writer.checks import run

    reports = []
    for artifact in _artifacts(envelope, artifacts):
        _, report = run(spec, _rows(artifact, keys), date.fromisoformat(at[:10]))
        reports.append(report)
    return _quality_observation(identity, reports, at)


def engines():
    from bezalel.database_connections import store_engine

    return store_engine("silver")


def execute(envelope: dict, artifacts) -> dict:
    from bezalel.silver_writer.relational import DatabaseSink
    from bezalel.silver_writer.writer import land

    requested = set(envelope["checks"])
    if requested not in ({CHECK}, {CHECK, QUALITY_CHECK}):
        raise ValueError(f"silver.land verifies {CHECK} only, with optional {QUALITY_CHECK}")
    quality_enabled = QUALITY_CHECK in requested
    keys = _keys(envelope)
    with KeySet() as seen:
        silver = engines()
        try:
            sink = DatabaseSink(silver)
            spec = sink.spec(keys["silver"])
            count = 0
            quality_reports = []

            def each_artifact():  # one pass: what lands is what the receipt counts
                nonlocal count
                for artifact in _artifacts(envelope, artifacts):
                    rows = _rows(artifact, keys)
                    count += len(rows)
                    seen.add(_tuple(row, spec) for row in rows)
                    yield rows

            for rows in _deliveries(spec, each_artifact()):
                # The mutable legacy results file is for direct silver runs only;
                # Bookkeeping has its own immutable, attempt-bound receipt.
                landed = land(sink, keys["silver"], rows, record_quality_results=False)
                if landed.get("quality") is not None:
                    quality_reports.append(landed["quality"])
            quality = None
            if quality_enabled:
                identity = _quality_identity(envelope, keys["silver"], spec)
                observed_at = (_retained_observation(envelope, artifacts, identity)
                               or datetime.now(timezone.utc).isoformat(timespec="milliseconds"))
                quality = _quality_observation(identity, quality_reports, observed_at)
            return artifacts.put_bytes(envelope["output"], _receipt(count, seen, quality))
        finally:
            silver.dispose()


def _missing(engine, spec: dict, wanted: KeySet) -> int:
    """How many of the unit's own keys silver lacks. Silver is asked only for the rows of the unit's
    first-key values (a filer, say), in groups, so other units' rows cannot hide a missing one; the keys are read in key
    order from the key set, a group at a time."""
    from sqlalchemy import Text, cast, select
    from bezalel.silver_writer.tables import data_table

    types = {column["name"]: column["type"] for column in spec["columns"]}
    table = data_table(spec, engine.dialect.name)
    columns = [table.c[name] if types[name].upper().startswith(("DECIMAL", "NUMERIC")) else cast(table.c[name], Text)
               for name in spec["key"]]
    first = cast(table.c[spec["key"][0]], Text)

    def fetch(values: list[str]) -> set:
        with engine.connect() as conn:
            return {tuple(_key_text(value, types[name]) for name, value in zip(spec["key"], row))
                    for row in conn.execute(select(*columns).where(first.in_(values)))}

    return missing(wanted.sorted(), fetch)


def check(envelope: dict, artifacts) -> tuple[dict, list]:
    from bezalel.silver_writer.relational import DatabaseSink

    if envelope["candidate"]["uri"] != envelope["output"]:
        raise ValueError("Candidate URI differs from the intended output")
    requested = set(envelope["checks"])
    if requested not in ({CHECK}, {CHECK, QUALITY_CHECK}):
        raise ValueError(f"silver.land verifies {CHECK} only, with optional {QUALITY_CHECK}")
    keys = _keys(envelope)
    with KeySet() as seen:
        silver = engines()
        try:
            spec = DatabaseSink(silver).spec(keys["silver"])
            count = 0
            for artifact in _artifacts(envelope, artifacts):
                rows = _rows(artifact, keys)
                count += len(rows)
                seen.add(_tuple(row, spec) for row in rows)
            stored = artifacts.verified(envelope["candidate"])
            try:
                receipt = json.loads(stored)
            except (TypeError, json.JSONDecodeError) as exc:
                raise ValueError("The silver receipt is not valid JSON") from exc
            if not isinstance(receipt, dict) or receipt.get("version") not in (1, 2):
                raise ValueError("The silver receipt version is unsupported")
            if receipt["version"] == 1:
                expected = _receipt(count, seen)
            else:
                quality = receipt.get("quality")
                if not isinstance(quality, dict) or not isinstance(quality.get("observed_at"), str):
                    raise ValueError("Version-2 silver receipt lacks its quality observation time")
                try:
                    observed_at = datetime.fromisoformat(quality["observed_at"])
                except ValueError as exc:
                    raise ValueError("Version-2 silver receipt has an invalid observation time") from exc
                if observed_at.tzinfo is None:
                    raise ValueError("Version-2 silver receipt observation time must include a timezone")
                identity = _quality_identity(envelope, keys["silver"], spec)
                actual = _recomputed_quality(identity, artifacts, envelope, keys, spec, quality["observed_at"])
                if quality != actual:
                    raise ValueError("The receipt's quality outcomes differ from the original source extract")
                expected = _receipt(count, seen, actual)
            if stored != expected:
                raise ValueError("The receipt differs from the source extract")
            if _missing(silver, spec, seen):
                raise ValueError("Silver lacks keys the source extract holds")
        finally:
            silver.dispose()
    completed = {CHECK: True}
    if receipt["version"] == 2:
        if QUALITY_CHECK not in requested:
            raise ValueError("A version-2 quality receipt requires the frozen quality evidence check")
        completed[QUALITY_CHECK] = True
    elif QUALITY_CHECK in requested:
        raise ValueError("The frozen quality evidence check requires a version-2 receipt")
    return completed, []
