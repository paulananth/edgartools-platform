"""Complete traversal evidence through the same interface as both callers."""
import copy
import io
import struct
import zipfile
from pathlib import Path

import pytest

from bezalel.rules.source_engine import SourceRejected
from bezalel.workers import source_read
from bezalel.workers.__main__ import runtime
from bezalel.workers import source_traversal
from bezalel.workers.source_traversal import Traversal
from tests.engine.test_source_stream_worker import contract, delimited_contract, zipped
from tests.engine.test_xml_stream_worker import xml_contract, document


def test_named_json_traversal_returns_complete_evidence_without_mutating_contract():
    rules = contract()
    before = copy.deepcopy(rules)
    traversal = Traversal(rules)
    payload = b'{"records":[{"n":9007199254740993},{"n":2}]}'
    seen = []

    report = traversal.scan(io.BytesIO(payload), context={},
                            on_reading=lambda reading, index: seen.append((reading.tables, index)))

    assert report == {"record_count": 2, "expanded_bytes": len(payload)}
    assert seen == [({"rows": [{"n": 9007199254740993, "index": 1}]}, 0),
                    ({"rows": [{"n": 2, "index": 2}]}, 1)]
    assert rules == before


@pytest.mark.parametrize("framing", ["bare_json", "xml", "delimited"])
@pytest.mark.parametrize("compressed", [False, True])
def test_each_configured_framing_returns_evidence_for_plain_and_zip_inputs(framing, compressed):
    rules = contract()
    expected = [{"n": 10, "index": 1}, {"n": 20, "index": 2}]
    if framing == "xml":
        rules, payload = xml_contract(), document()
    elif framing == "delimited":
        rules, payload = delimited_contract(), b'n\tname\n10\tfirst\n20\tsecond\n'
        expected = [{"n": 10, "name": "first", "index": 1},
                    {"n": 20, "name": "second", "index": 2}]
    else:
        rules["read"]["stream"]["wrapper"] = None
        payload = b'[{"n":10},{"n":20}]'
    rules["read"]["stream"]["container"] = "zip" if compressed else "none"
    body = zipped({"capture": payload}) if compressed else payload
    found = []

    report = Traversal(rules).scan(
        io.BytesIO(body), context={}, on_reading=lambda reading, _: found.extend(reading.tables["rows"]))

    assert report == {"record_count": 2, "expanded_bytes": len(payload)}
    assert found == expected


def test_a_delimited_record_with_no_end_is_refused_before_the_rest_of_the_file_is_held():
    class Counted(io.BytesIO):
        taken = 0

        def read(self, size=-1):
            data = super().read(size)
            self.taken += len(data)
            return data

    rules = delimited_contract()
    rules["read"]["stream"]["container"] = "none"
    source = Counted(b"n\tname\n10\t" + b"x" * (8 * 1024**2))  # a damaged file: its last record never ends

    with pytest.raises(SourceRejected, match="record.* is over"):
        Traversal(rules).scan(source, context={}, on_reading=lambda *_: None)
    assert source.taken < rules["read"]["stream"]["max_record"] + 1024**2


@pytest.mark.parametrize("fault,refusal", [("crc", SourceRejected), ("expanded_length", (ValueError, zipfile.BadZipFile)),
                                           ("second_member", ValueError), ("encrypted", ValueError)])
def test_a_damaged_or_encrypted_zip_is_refused(fault, refusal):
    payload, buffer = b'{"records":[{"n":1}]}', io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        archive.writestr("data.json", payload)
        if fault == "second_member":
            archive.writestr("extra", b"untrusted")
    raw = bytearray(buffer.getvalue())
    central = raw.index(b"PK\x01\x02")
    if fault == "crc":
        raw = raw.replace(payload, payload.replace(b"1", b"2"), 1)
    if fault == "expanded_length":
        struct.pack_into("<I", raw, central + 24, len(payload) + 1)
    if fault == "encrypted":
        struct.pack_into("<H", raw, central + 8, 1)
    rules = contract()
    rules["read"]["stream"]["container"] = "zip"
    with pytest.raises(refusal):
        Traversal(rules).scan(io.BytesIO(raw), context={}, on_reading=lambda *_: None)


def test_compiled_traversal_reuses_private_policy_after_caller_mutation():
    rules = contract()
    traversal = Traversal(rules)
    rules["read"]["stream"]["wrapper"] = "changed"
    traversal.spec["wrapper"] = "also_changed"
    for _ in range(2):
        assert traversal.scan(io.BytesIO(b'{"records":[]}'), context={}, on_reading=lambda *_: None) == {
            "record_count": 0, "expanded_bytes": 14}


@pytest.mark.parametrize("payload", [b'{"records":[{"n":1}]} trailing', b'{"records":[{"n":1}]'])
def test_callback_prefix_never_supplies_complete_evidence(payload):
    found = []
    with pytest.raises(SourceRejected):
        Traversal(contract()).scan(
            io.BytesIO(payload), context={}, on_reading=lambda reading, _: found.append(reading.tables))
    assert found == [{"rows": [{"n": 1, "index": 1}]}]


def test_traversal_byte_changes_alter_its_callers_runtime_fingerprint(monkeypatch):
    before = runtime(source_read)
    changed = Path(source_traversal.__file__)
    read_bytes = Path.read_bytes

    def edited(path):
        data = read_bytes(path)
        return data + b"\n# Traversal implementation edit.\n" if path == changed else data

    monkeypatch.setattr(Path, "read_bytes", edited)
    assert runtime(source_read) != before
