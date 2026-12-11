"""A provider's publication is attested by its own declaration (`sources/<source>/publication.yaml`). Invented
providers and records only."""

import hashlib
import io
import json
import shutil

import pytest
import yaml

from edgar_warehouse.mdm.publication import attest_publication, declaration, header_references, validate_metadata
from edgar_warehouse.mdm.store import Conflict
from edgar_warehouse.rules import files
from tests.support.gleif_archives import archive_bytes

# An invented provider: its own member, version, formats, date fields and file content.
ACME = {
    "attestation_version": "acme-thing-v1",
    "formats": ["json.zip"],
    "members": {"things": {"cdf_version": "ACME_1", "readings": "things"}},
    "content_date": "issued_on",
    "predecessor": "follows",
    "file_content": {"ACME_WHOLE": {"predecessor": "none"}, "ACME_CHANGES": {"predecessor": "before_content_date"}},
    "header_references": {},
}


@pytest.fixture
def acme(tmp_path):
    (tmp_path / "rules").mkdir()
    folder = tmp_path / "sources" / "acme"
    folder.mkdir(parents=True)
    (folder / "publication.yaml").write_text(yaml.safe_dump(ACME))
    # Its reading has the same shape as a GLEIF level 1 JSON reading (a `records` array), copied under the invented
    # provider's own name: the test proves the declaration, not a new kind of reading.
    shutil.copy(files.sources_root() / "gleif" / "level1-json.yaml", folder / "things-json.yaml")
    return tmp_path / "rules"


def metadata(count=1, **changes):
    return {"format": "json.zip", "cdf_version": "ACME_1", "issued_on": "2026-03-01T00:00:00+00:00",
            "file_content": "ACME_WHOLE", "follows": None, "record_count": count, **changes}


def test_a_second_providers_publication_attests_through_its_own_declaration(acme):
    record = {"LEI": {"$": "THING-1"}, "Entity": {"EntityCategory": {"$": "GENERAL"}}}
    raw = archive_bytes(json.dumps({"records": [record]}).encode())
    report = attest_publication(io.BytesIO(raw), source="acme", member="things", metadata=metadata(),
                                expected_sha256=hashlib.sha256(raw).hexdigest(), root=acme)
    assert report["adapter_version"] == "acme-thing-v1" and report["record_count"] == 1
    # Pinned once: any change to the hashed text, the member or the record's canonical form changes it.
    assert report["domain_content_hash"] == "f92639488d672eaa0d8837ff27e9c8cff5f00c79436771b2196c17f64b16ff94"


@pytest.mark.parametrize("change, refused", [
    ({"cdf_version": "ACME_2"}, "version or member"),
    ({"format": "xml.zip"}, "archive format"),
    ({"record_count": -1}, "record count"),
    ({"file_content": "ACME_CHANGES", "follows": None}, "source time"),
    ({"file_content": "ACME_CHANGES", "follows": "2026-03-02T00:00:00+00:00"}, "predecessor"),
    ({"file_content": "ACME_WHOLE", "follows": "2026-02-01T00:00:00+00:00"}, "predecessor"),
    ({"file_content": "ACME_SOMETHING"}, "predecessor"),
])
def test_a_publication_its_declaration_does_not_allow_is_refused(change, refused):
    with pytest.raises(Conflict, match=refused):
        validate_metadata(ACME, "things", metadata(**change))


def test_a_delta_starting_before_its_content_date_is_accepted():
    validate_metadata(ACME, "things", metadata(file_content="ACME_CHANGES", follows="2026-02-01T00:00:00+00:00"))


def test_the_record_count_is_the_publications_own_and_not_a_cap():
    validate_metadata(ACME, "things", metadata(count=10_000_001))


def test_a_declaration_that_leaves_a_part_out_is_refused(acme):
    body = {k: v for k, v in ACME.items() if k != "predecessor"}
    (acme.parent / "sources" / "acme" / "publication.yaml").write_text(yaml.safe_dump(body))
    with pytest.raises(Conflict, match="declares exactly"):
        declaration("acme", acme)


def test_header_references_are_filled_from_the_declared_fields():
    declared = {**ACME, "header_references": {
        "issue_dates": {"field": "issued_on", "as": "instant"},
        "counts": {"field": "record_count", "as": "text"},
        "contents": {"field": "file_content", "as": "text", "requires_predecessor": "needs_earlier"},
        "earlier_dates": {"field": "follows", "as": "instant"},
    }}
    whole = header_references(declared, metadata(count=7, issued_on="2026-03-01T00:00:00Z"))
    assert whole == {"issue_dates": {"2026-03-01T00:00:00+00:00": {"valid": True}}, "counts": {"7": {"valid": True}},
                     "contents": {"ACME_WHOLE": {"valid": True, "needs_earlier": False}}, "earlier_dates": {}}
    changes = header_references(declared, metadata(file_content="ACME_CHANGES", follows="2026-02-01T00:00:00Z"))
    assert changes["contents"] == {"ACME_CHANGES": {"valid": True, "needs_earlier": True}}
    assert changes["earlier_dates"] == {"2026-02-01T00:00:00+00:00": {"valid": True}}


def test_an_archive_holding_more_records_than_its_stated_count_is_refused(acme):
    raw = archive_bytes(json.dumps({"records": [{"LEI": {"$": "THING-1"}}, {"LEI": {"$": "THING-2"}}]}).encode())
    with pytest.raises(Conflict):
        attest_publication(io.BytesIO(raw), source="acme", member="things", metadata=metadata(count=1),
                           expected_sha256=hashlib.sha256(raw).hexdigest(), root=acme)
