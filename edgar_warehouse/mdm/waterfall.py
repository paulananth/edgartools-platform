"""The waterfall pass: pair one source's records with another's, strictest comparison first (ticket 202, step A).

It runs the passes (`waterfall_passes.assign`) over the two whole sources: the left source's records already in the
store and the right source's whole publication, counted once by the reading the pair comparison names
(`name_count_reading`). Nothing here names a source or a field: the pair comparison declares them."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import replace

from edgar_warehouse.rules import files as rules_files
from edgar_warehouse.workers import source_readings

from . import waterfall_passes
from .store import Conflict

# The reading's spool and output limits: a whole publication of 13.25 GB expanded projects to about 211 MB and
# 3.3 million rows.
READING_BYTES = 1024**3
READING_ROWS = 10_000_000
CONTRACT_BYTES = 1024**2


def reading_path(spec: dict):
    """The reading that counts the right source's names, as the pair comparison names it."""
    return rules_files.sources_root() / spec["comparison"]["name_count_reading"]


def lefts_from_records(records: Iterable[dict], spec: dict) -> list[waterfall_passes.Left]:
    """The left source's records as the store holds them, each as the passes read it."""
    normalize = waterfall_passes.normalizer(spec["left_normalizer"])
    return [waterfall_passes.left_of(record, spec["comparison"], normalize) for record in records]


def stored_lefts(store, source_code: str, spec: dict) -> list[waterfall_passes.Left]:
    """Every record the store holds for `source_code`, each as a left record. The store keeps a record's body as
    text; one already parsed is read as it is."""
    bodies = store.rows("select body from mastering_record where source_code=%s", [source_code])
    return lefts_from_records((json.loads(body) if isinstance(body, str) else body for (body,) in bodies), spec)


def assignments(lefts: Iterable[waterfall_passes.Left], rights: Iterable[waterfall_passes.Right], spec: dict, *,
                right_addresses: Counter) -> dict[str, dict]:
    """Left id -> the right record it pairs with, one to one. An address is counted over every left and every right
    record, not only the candidates in hand, so `right_addresses` is the whole publication's count."""
    lefts = list(lefts)
    counts = waterfall_passes.count_addresses(f.place for f in lefts) + Counter(right_addresses)
    return waterfall_passes.assign(lefts, rights, spec["passes"], address_counts=counts,
                                   over_shared=spec["over_shared"],
                                   answer=spec["comparison"]["waterfall_identifier_field"])


def fold_reading(readings, *, names_wanted: set, address_counts, identifier: str) -> tuple[dict, dict, list]:
    """What the configured complete reading of the right source counted.

    `readings` yields the reading's tables, in source order: legal holders with their last update (a later record
    wins), other-name holders, and for every supported record its waterfall view. A candidate is a record holding a
    left record's name; the same id later in the source replaces it, and its other rows in one record add their
    names. Every supported address adds to `address_counts`. `identifier` is the column holding the right id.
    Returns (legal, other, candidates in first-seen order).
    """
    legal: dict[str, dict[str, str]] = defaultdict(dict)
    other: dict[str, set] = defaultdict(set)
    rights: dict = {}
    position: dict[str, int] = {}
    for tables in readings:
        for row in tables["a_legal"]:
            legal[row["key"]][row[identifier]] = row["updated"] or ""
        for table in ("b_other", "c_transliterated"):
            for row in tables[table]:
                other[row["key"]].add(row[identifier])
        for table in ("a_legal", "b_other", "c_transliterated"):
            for row in tables[table]:
                seen = row["cascade"]
                if seen is None:
                    continue
                keys = frozenset({seen["legal"], *([row["key"]] if row["key"] in names_wanted else [])}) - {""}
                if not keys & names_wanted:
                    continue
                right_id, index = seen[identifier], row["source_index"]
                if index > position.get(right_id, -1):
                    rights[right_id] = waterfall_passes.Right(right_id, keys, waterfall_passes.place(seen["place"]),
                                                              seen["jurisdiction"], seen["eligible"],
                                                              seen["last_update"], seen["legal"])
                    position[right_id] = index
                elif index == position[right_id]:
                    rights[right_id] = replace(rights[right_id], keys=rights[right_id].keys | keys)
        for row in tables["d_addresses"]:
            address_counts[(row["street"], row["postcode"], row["country"])] += 1
    return legal, other, list(rights.values())


def wanted_names(lefts: Iterable[waterfall_passes.Left]) -> set[str]:
    """The name keys the whole-publication reading keeps: the left records' current names (an empty key is none)."""
    return {left.key for left in lefts} - {""}


def over_publication(lefts: Iterable[waterfall_passes.Left], readings, spec: dict) -> dict:
    """The waterfall pass over the whole publication: fold its tables for the left records' names, then pair."""
    lefts = list(lefts)
    right_addresses: Counter = Counter()
    _, _, rights = fold_reading(readings, names_wanted=wanted_names(lefts), address_counts=right_addresses,
                                identifier=spec["comparison"]["waterfall_identifier_field"])
    return assignments(lefts, rights, spec, right_addresses=right_addresses)


def _publication_projection(reading, artifacts, expected_records, wanted, spec):
    """The recipe, count, lookup and complete traversal checks."""
    opened = source_readings.OpenedExtract(reading, artifacts, max_bytes=READING_BYTES, max_rows=READING_ROWS,
                                          max_contract_bytes=CONTRACT_BYTES, allow_lookup_receipts=True)
    if opened.contract != rules_files.load(reading_path(spec)):
        raise Conflict(f"The publication reading was not made by {spec['comparison']['name_count_reading']}")
    (artifact,) = opened.artifacts
    if artifact["record_count"] != expected_records:
        raise Conflict("The publication reading and its publication disagree on the record count")
    if set(opened.lookup_sets(0)["wanted"]) != wanted:
        raise Conflict("The publication reading projected other names than the records in the store hold")
    return artifact, (chunk["tables"] for _, _, chunk, _ in opened.chunks())


def declared_pairs(lefts: Iterable[waterfall_passes.Left], reading: dict, artifacts, expected_records: int,
                   spec: dict) -> tuple[dict, dict]:
    """A source-declared complete capture, without independent publisher metadata.

    It keeps the pinned recipe, EOF/count and population checks. The receipt makes no publisher-time or
    provider-completeness claim.
    """
    if type(expected_records) is not int or not 0 <= expected_records <= READING_ROWS:
        raise Conflict("Invalid complete-capture record count")
    lefts = list(lefts)
    artifact, chunks = _publication_projection(reading, artifacts, expected_records, wanted_names(lefts), spec)
    publication = {"archive_sha256": artifact["input"]["sha256"], "record_count": expected_records,
                   "evidence": "source-declared-complete-capture"}
    return publication, over_publication(lefts, chunks, spec)
