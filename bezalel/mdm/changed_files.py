"""Which of a source's files a run must process (ticket 22).

A load takes only new files (operator, 2026-12-22: "skip and load only the new
files"). The Change Journal decides per file, never per field: a file is
skipped when the journal records that this source's target processed this file
key with this content hash, under whatever rules. Each record names those rules
by the processing identity: the digest of what the run's target reads its files
under and nothing else: its steps, the contracts they read with, the Dataset
Contract it prepares, the tables it lands, its part of the policy and every
shared input (`rules_read`, `read_inputs`). A changed rule reaches the files
already loaded by a forced run, which processes every file and says so
(`--all`). Recording happens in the run's
last step, `journal.record`, once its merge is verified.
"""

from __future__ import annotations

from datetime import UTC

from bezalel.change_journal.store import FOUND_LIMIT
from bezalel.control_contract import digest, source_policy_slice

PRODUCER = "change-propagation"
EVENT_TYPE = "file.processed"


def identity(rules, policy: str, shared: list[dict] | None = None) -> str:
    """The processing identity: the rules a target's files are read under (`rules_read`), the digest of the part of
    the merge policy that acts on its dataset (`source_policy_digest`), and every shared input by name and sha256
    (`read_inputs`, a run fact, a run file)."""
    return digest({"rules": rules, "policy": policy,
                   "shared": sorted((s["name"], s["sha256"]) for s in shared or [])})


def _strings(value) -> set[str]:
    if isinstance(value, str):
        return {value}
    if isinstance(value, dict):
        return set().union(*map(_strings, value.keys()), *map(_strings, value.values()))
    if isinstance(value, list):
        return set().union(*map(_strings, value))
    return set()


# The engine's settings no load reads: its label and the fields a shown name is read from. A section added later counts
# until it is listed here: one file read twice costs time, one skipped in silence costs the data.
NOT_MERGED = frozenset({"version", "name_fields"})
PAIRING = frozenset({"pair_passes", "pair_comparisons", "default_pair_comparison"})


def _settings(catalog: dict, entity_types: dict) -> dict:
    """The engine's settings a merge into `kinds` reads; those that pair records by name, only where a comparison
    applies to one of the entity types."""
    paired = any(comparison.get("eligibility_kind") in entity_types for comparison in (catalog.get("pair_comparisons") or {}).values())
    return {name: value for name, value in catalog.items()
            if name not in NOT_MERGED and (paired or name not in PAIRING)}


def read_inputs(rules, policy: dict, catalog: dict, dataset: str = "", *, types: dict | None = None) -> list[dict]:
    """The shared inputs a target's files are processed under beyond its rules and its slice of the policy: the engine
    settings its merge reads (none for a target that merges nothing), and each reference pin (by its name or its code
    set) and declared identifier type (by its name) that its rules, its slice of the policy or those settings name. One no one names moves no identity."""
    entity_types = source_policy_slice(policy, dataset)["kinds"] if dataset else {}
    settings = _settings(catalog, entity_types) if dataset else {}
    named = _strings(rules) | _strings(entity_types) | _strings(settings)
    # A rule also names a type through its normalizer or its format: `normalize_identifier@<type>-v2`, `<type>@1`.
    named |= {part for text in named if "@" in text for part in (text.split("@")[0], text.split("@")[-1].rsplit("-v", 1)[0])}
    pins = policy.get("reference_pins") or {}
    return [*([{"name": "catalog", "sha256": digest(settings)}] if dataset else []),
            *({"name": f"pin:{name}", "sha256": pin["sha256"]} for name, pin in sorted(pins.items())
              if name in named or pin.get("code_set") in named),
            *({"name": f"identifier:{name}", "sha256": digest({k: v for k, v in body.items() if k != "description"})}
              for name, body in sorted((types or {}).items()) if name in named)]


KEY_BYTES = 2048  # the journal's bound on an event key


def event_key(source: str, processing: str, key: str, sha256: str) -> str:
    """One file's key: its source, the processing identity, its content hash
    and its key; refused before any work when the journal could not hold it."""
    found = f"{EVENT_TYPE}:{source}:{processing}:{sha256}:{key}"
    if len(found) > KEY_BYTES:
        raise ValueError(f"A file key too long for the Change Journal: {key[:80]}...")
    return found


# The sections of a contract a reader takes its rows by, and those it does not: a bound on the work refuses a file or
# lets it pass, and a refused file is recorded nowhere.
READ_SECTIONS = frozenset({"read", "attestation", "combine", "reduce"})
UNREAD_SECTIONS = frozenset({"execution", "source", "acquisition", "bookkeeping", "bronze", "catalog", "certified",
                             "dataset_contracts", "owner"})
# What a Dataset Contract says about its data in words.
CONTRACT_WORDS = frozenset({"provider", "family", "record_key", "publication_key", "effective_time", "semantics",
                            "completeness", "publication_families"})
# How Bookkeeping holds a step's work, not what the work writes.
HOW_HELD = frozenset({"key", "leases", "checks"})
# A derived table's build names what it rebuilds when it is registered, and a record of the files read changes no row.
WRITES_NO_ROW_OF_A_FILE = frozenset({"silver.derive", "journal.record"})


def _step(step: dict) -> dict:
    """A step without how its work is held or how large a slice of the files each unit takes."""
    return {name: value for name, value in step.items()
            if name not in HOW_HELD and not (name == "units" and isinstance(value, dict) and "slices" in value)}


def _contract(name: str, body: dict) -> dict:
    """What a reader takes of a contract; a section placed nowhere here is refused, never left out in silence."""
    if unknown := set(body) - READ_SECTIONS - UNREAD_SECTIONS:
        raise ValueError(f"Contract {name} holds {sorted(unknown)}: say in changed_files whether a reader takes it")
    found = {section: value for section, value in body.items() if section in READ_SECTIONS}
    if isinstance(found.get("read"), dict):  # its limits bound the work, as `execution` does
        found["read"] = {name: value for name, value in found["read"].items() if name != "limits"}
    return found


def _tables(source: str, names: set[str]) -> dict:
    """The spec of each table a target lands, as a landing reads it, from the source's folder."""
    from bezalel.rules import files as rules_files
    from bezalel.silver_writer.spec import landed

    specs = (rules_files.load(path) for path in sorted((rules_files.sources_root() / source).glob("silver-*.yaml"))) if names else ()
    found = {spec["table"]: landed(spec) for spec in specs if spec["table"] in names}
    if missing := names - set(found):
        raise ValueError(f"Source {source} holds no silver table spec for {sorted(missing)}, which its target lands")
    return found


def rules_read(source: str, steps: list[dict], contracts: dict, reading: dict, dataset: str = "") -> dict:
    """The rules one target's files are processed under: its steps, each contract they read with (`contracts`, by
    name), the Dataset Contract it prepares (`reading` is the source's document, quality rules included) and the
    tables it lands. The source's other targets, datasets and tables, and every word about them, are no part of it."""
    steps = [step for step in steps if step["operation"] not in WRITES_NO_ROW_OF_A_FILE]
    contract = reading["dataset_contracts"][dataset]["contract"] if dataset else {}
    return {"steps": [_step(step) for step in steps],
            "contracts": {name: _contract(name, body) for name, body in contracts.items()},
            "dataset": {name: value for name, value in contract.items() if name not in CONTRACT_WORDS},
            "tables": _tables(source, {step["input"]["keys"]["silver"] for step in steps
                                       if step["operation"] == "silver.land"})}


def unprocessed(journal, source: str, identities: list[str], files: list[tuple[str, str]]) -> list[str]:
    """The keys of the files (key, sha256) the journal holds no record of under any of the identities, in their order."""
    names = {event_key(source, processing, key, sha): (key, sha) for processing in identities for key, sha in files}
    asked, seen = list(names), set()
    for start in range(0, len(asked), FOUND_LIMIT):
        seen |= {names[name] for name in journal.found(PRODUCER, asked[start:start + FOUND_LIMIT])}
    return [key for key, sha in files if (key, sha) not in seen]


_JOURNALS: dict = {}


def journal():
    """The Change Journal of this process: opened once for a database, since each new engine is a new database session
    (a persons bundle opened fifteen on a hosted store)."""
    import os

    from bezalel.change_journal.store import ChangeJournal, get_engine

    from bezalel.database_connections import configured, store_url

    url = str(store_url("change_journal")) if configured("change_journal") else ""
    if url not in _JOURNALS:
        _JOURNALS[url] = ChangeJournal(get_engine())
    return _JOURNALS[url]


def earlier_identities(ledger, source: str, target: str, targets_of=None) -> list[str]:
    """Every processing identity this source's target recorded files under. The journal names a run for each identity and
    Bookkeeping that run's target: an identity belongs to one target, since no two targets of a source
    take the same steps (a test holds it). One whose run is not held is left out, so its files load again."""
    opening = f"{EVENT_TYPE}:{source}:"
    runs = ledger.key_prefixes(PRODUCER, source, EVENT_TYPE, len(opening) + 64)
    ran = (targets_of or _targets_of)(set(runs.values())) if runs else {}
    return sorted(prefix[len(opening):] for prefix, run in runs.items() if ran.get(run) == target)


def _targets_of(run_ids: set[str]) -> dict[str, str]:
    from bezalel.bookkeeping.clean import database, storage

    engine = database.get_engine()
    try:
        return storage.targets(engine, run_ids)
    finally:
        engine.dispose()


def select(source: str, target: str, processing: str, files: list[tuple[str, str]], *, force: bool, ledger=None,
           targets_of=None) -> list[str]:
    """The files a run names, in their order: every one when forced, else those this target has not processed. The
    earlier identities are read only when the present one leaves a file, so a delivery already loaded costs one read."""
    if force:
        return [key for key, _ in files]
    ledger = ledger or journal()
    left = unprocessed(ledger, source, [processing], files)
    if not left:
        return left
    kept = set(left)
    return unprocessed(ledger, source, earlier_identities(ledger, source, target, targets_of),
                       [pair for pair in files if pair[0] in kept])


def record_input(*, source: str, feed: str, processing: str, files: list[dict], forced: bool, as_of: str) -> dict:
    """What `journal.record` appends: one event per named file (its key,
    receipt URI and sha256), dated `as_of`, the run's own time in UTC."""
    from bezalel.mdm.evidence import instant

    occurred = instant(as_of).astimezone(UTC).isoformat()
    return {"version": 1, "source": source, "feed": feed, "identity": processing, "forced": forced,
            "occurred_at": occurred,
            "files": sorted(({"key": f["key"], "uri": f["uri"], "sha256": f["sha256"]} for f in files),
                            key=lambda f: f["key"])}
