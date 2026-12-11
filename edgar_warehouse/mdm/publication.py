"""What a provider's publication must prove before its records are attested, from its declaration.

`sources/<source>/publication.yaml` names the members and the version each is published under, the archive formats,
the dates and the file contents (with the predecessor rule of each), the header references a reading checks, and the
version text hashed into every attestation. Nothing here names a provider, a member, a version or a format.
"""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

from edgar_warehouse.rules import files
from edgar_warehouse.rules.source_engine import SourceRejected
from edgar_warehouse.workers.source_attestation import attest_zip

from .evidence import instant
from .store import Conflict

# One record's bytes held in memory while it is read and hashed (the reading's own per-record bound).
MAX_RECORD = 1024**2
# The header read beside a record: the header's own bytes.
HEADER_BYTES = 65536


REQUIRED_PARTS = {"attestation_version", "formats", "members", "content_date", "predecessor", "file_content", "header_references"}


def declaration(source: str, root: Path | None = None) -> dict:
    """A source's publication declaration; one that leaves a part out is refused."""
    declared = files.load(files.sources_root(root) / source / "publication.yaml")
    if not isinstance(declared, dict) or set(declared) != REQUIRED_PARTS:
        raise Conflict(f"sources/{source}/publication.yaml declares exactly {sorted(REQUIRED_PARTS)}")
    return declared


def validate_metadata(declared: dict, member: str, metadata: dict) -> None:
    """The publication's member, version, format, record count, dates and file content, against its declaration."""
    if not isinstance(metadata, dict):
        raise Conflict("Invalid publication metadata")
    found = declared["members"].get(member)
    if found is None or metadata.get("cdf_version") != found["cdf_version"]:
        raise Conflict("Unsupported publication version or member")
    if metadata.get("format") not in declared["formats"]:
        raise Conflict("Unsupported publication archive format")
    count = metadata.get("record_count")
    if type(count) is not int or count < 0:
        raise Conflict("Invalid publication record count")
    try:
        date = instant(metadata[declared["content_date"]])
        content = declared["file_content"].get(metadata["file_content"])
        predecessor = metadata.get(declared["predecessor"])
        if content is not None:
            if content["predecessor"] == "none" and predecessor is None:
                return
            if content["predecessor"] == "before_content_date" and instant(predecessor) < date:
                return
    except (KeyError, ValueError, TypeError) as exc:
        raise Conflict("Invalid publication source time") from exc
    raise Conflict("Unsupported publication mode or predecessor time")


def header_references(declared: dict, metadata: dict) -> dict:
    """The references a header read checks, each filled from the metadata field its declaration names."""
    predecessor = metadata.get(declared["predecessor"])
    references = {}
    for name, reference in declared["header_references"].items():
        value = metadata.get(reference["field"])
        if value is None:
            references[name] = {}
            continue
        key = instant(value).isoformat() if reference["as"] == "instant" else str(value)
        entry = {"valid": True}
        if "requires_predecessor" in reference:
            entry[reference["requires_predecessor"]] = predecessor is not None
        references[name] = {key: entry}
    return references


def attest_publication(stream, *, source, member, metadata, expected_sha256, on_record=None, max_record=MAX_RECORD,
                       root: Path | None = None):
    """Verify all captured records of one member's publication; authority comes from the pinned manifest. The read
    stops at the publication's own stated record count."""
    declared = declaration(source, root)
    validate_metadata(declared, member, metadata)
    format_name = metadata["format"].removesuffix(".zip")
    contract = files.load(files.sources_root(root) / source
                          / f"{declared['members'][member]['readings']}-{format_name}.yaml")
    read = contract["read"]
    spec = read["stream"]
    # The read stops at the publication's own stated count, a record past it refused (a count, not a memory bound;
    # the reading needs at least one). Memory is bounded per record, by `max_record`.
    spec.update(max_record=max(1, max_record), max_records=max(1, metadata["record_count"]))
    read["limits"]["max_bytes"] = max(1, max_record)
    if "header_read" in spec:
        spec["max_header"] = max(1, max_record) + HEADER_BYTES
        spec["header_read"]["limits"]["max_bytes"] = spec["max_header"]
        spec["header_read"]["references"] = header_references(declared, metadata)
    consumer_error = None

    def consume(row, ordinal):
        nonlocal consumer_error
        if on_record is not None:
            try:
                on_record(row, ordinal)
            except BaseException as error:
                consumer_error = error
                raise

    try:
        report = attest_zip(stream, contract=contract, context={"publication_count": metadata["record_count"]},
                            expected_sha256=expected_sha256, on_record=consume)
    except (zipfile.BadZipFile, SourceRejected, StopIteration, ValueError) as exc:
        if exc is consumer_error:
            raise
        raise Conflict(f"Invalid publication archive, header or bound: {exc}") from exc
    version = declared["attestation_version"]
    return {"adapter_version": version, **report, "domain_content_hash": hashlib.sha256(
        f"{version}\n{member}\n{report['canonical_source_hash']}".encode()).hexdigest()}
