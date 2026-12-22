"""Which of a source's files a run must process (ticket 22).

The Change Journal decides per file, never per field: a file is identical,
and skipped, when the journal already records that this source processed
this file key with this content hash under the same processing identity.
The processing identity is the digest of the source's rules version (its
reading, Dataset Contract and the part of the policy that acts on it) and every shared input the run reads,
so a change to any of them processes every file again (operator,
2026-10-13: "Rules + shared inputs"). A forced run processes every file and
says so (`--all`). Recording happens in the run's last step,
`journal.record`, once its merge is verified.
"""

from __future__ import annotations

from datetime import UTC

from bezalel.change_journal.store import FOUND_LIMIT
from bezalel.control_contract import digest

PRODUCER = "change-propagation"
EVENT_TYPE = "file.processed"


def identity(rules, policy: str, shared: list[dict] | None = None) -> str:
    """The processing identity: the rules a run reads files under (the
    source's readings and Dataset Contracts, as their documents), the digest of
    the part of the merge policy that acts on the source (`source_policy_digest`:
    its rules, their identifier contracts and the kind's field defaults, so a rule
    of another source does not process these files again), and every shared input
    by name and sha256 (a name count, the engine catalog, a reference pin its rules name: `read_inputs`)."""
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


def read_inputs(rules, policy: dict, catalog: dict, dataset: str = "") -> list[dict]:
    """The shared inputs a source's files are merged under beyond its rules and its slice of the policy: the engine
    catalog the Merge Stage reads, and each reference pin, by its name or its code set, that the source's rules, the
    kinds its matching rules act in or the catalog name (a pin no one names moves no identity)."""
    kinds = [kind for kind in (policy.get("kinds") or {}).values()
             if any(rule.get("source") == dataset for rule in kind.get("rules") or [])]
    named = _strings(rules) | _strings(kinds) | _strings(catalog)
    pins = policy.get("reference_pins") or {}
    return [{"name": "catalog", "sha256": digest(catalog)},
            *({"name": f"pin:{name}", "sha256": pin["sha256"]} for name, pin in sorted(pins.items())
              if name in named or pin.get("code_set") in named)]


KEY_BYTES = 2048  # the journal's bound on an event key


def event_key(source: str, processing: str, key: str, sha256: str) -> str:
    """One file's key: its source, the processing identity, its content hash
    and its key; refused before any work when the journal could not hold it."""
    found = f"{EVENT_TYPE}:{source}:{processing}:{sha256}:{key}"
    if len(found) > KEY_BYTES:
        raise ValueError(f"A file key too long for the Change Journal: {key[:80]}...")
    return found


# `delivered` says where a run fact's value is read from; the identity holds the value itself.
HOW_HELD = frozenset({"grain", "lease_seconds", "heartbeat_seconds", "delivered"})
# What a feed says about fetching its files (the provider, its URLs, the request and what a complete answer holds) and the
# capture file: how files come in, not how a load reads them. Changing one processes no file again.
HOW_FETCHED = frozenset({"provider", "url_prefixes", "capabilities", "completeness", "page_completeness",
                         "authorizations", "secret_header"})
CAPTURE = "capture.yaml"


def source_rules(source: str) -> dict:
    """The source's rules version: every rules file in its folder, by name. A target is taken as the
    steps it gives (never its grain) and a rules file without what its pass reads (the steps hold that), so writing the same
    steps another way processes no file again."""
    from bezalel.rules import files as rules_files
    from bezalel.rules.shape import expand_source
    from bezalel.silver_writer.spec import without_indexes

    folder = rules_files.sources_root() / source
    found = {path.name: expand_source(rules_files.contract(path), folder) for path in sorted(folder.glob("*.yaml"))
             # a source's part of the merge policy counts through the policy's slice for the source (`identity`)
             if path.name not in (rules_files.INPUTS, CAPTURE, rules_files.SOURCE_POLICY)}
    # An index finds a silver table's rows and decides none of them.
    found = {name: without_indexes(body) if name.startswith("silver-") else body for name, body in found.items()}
    if isinstance(found.get("source.yaml"), dict):  # the owner is the catalog's: no load reads it
        found["source.yaml"] = {key: value for key, value in found["source.yaml"].items() if key != "owner"}
    body = found.get("source.yaml") or {}
    feeds = (body.get("acquisition") or {}).get("feeds") if isinstance(body, dict) else None
    if isinstance(feeds, dict):
        found["source.yaml"] = {**body, "acquisition": {**body["acquisition"], "feeds": {
            name: {key: value for key, value in feed.items() if key not in HOW_FETCHED} if isinstance(feed, dict) else feed
            for name, feed in feeds.items()}}}
    # A target's grain, and what only a target held by the unit reads, say how much of its work Bookkeeping holds,
    # not what the work writes: changing one processes no file again.
    targets = ((found.get("source.yaml") or {}).get("bookkeeping") or {}).get("targets") or {}
    if any(HOW_HELD & set(target) for target in targets.values()):
        body = found["source.yaml"]
        found["source.yaml"] = {**body, "bookkeeping": {**body["bookkeeping"], "targets": {
            name: {key: value for key, value in target.items() if key not in HOW_HELD}
            for name, target in targets.items()}}}
    return found


def unprocessed(journal, source: str, processing: str, files: list[tuple[str, str]]) -> list[str]:
    """The keys of the files (key, sha256) the journal holds no record of, in their order."""
    keys = {event_key(source, processing, key, sha): key for key, sha in files}
    seen: set[str] = set()
    names = list(keys)
    for start in range(0, len(names), FOUND_LIMIT):
        seen |= journal.found(PRODUCER, names[start:start + FOUND_LIMIT])
    return [keys[name] for name in names if name not in seen]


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


def select(source: str, processing: str, files: list[tuple[str, str]], *, force: bool, ledger=None) -> list[str]:
    """The files a run names, in their order: every one when forced, else the unprocessed."""
    if force:
        return [key for key, _ in files]
    return unprocessed(ledger or journal(), source, processing, files)


def record_input(*, source: str, feed: str, processing: str, files: list[dict], forced: bool, as_of: str) -> dict:
    """What `journal.record` appends: one event per named file (its key,
    receipt URI and sha256), dated `as_of`, the run's own time in UTC."""
    from bezalel.mdm.evidence import instant

    occurred = instant(as_of).astimezone(UTC).isoformat()
    return {"version": 1, "source": source, "feed": feed, "identity": processing, "forced": forced,
            "occurred_at": occurred,
            "files": sorted(({"key": f["key"], "uri": f["uri"], "sha256": f["sha256"]} for f in files),
                            key=lambda f: f["key"])}
