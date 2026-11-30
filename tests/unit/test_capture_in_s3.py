"""A load reads a capture where it is: a folder on this disk, or an S3 prefix, with nothing copied."""

from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

import pytest

from edgar_warehouse.bookkeeping.clean.artifacts import Artifacts
from edgar_warehouse.mdm import raw_capture
from edgar_warehouse.mdm.store import Conflict
from edgar_warehouse.rules import loading

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "skills" / "data-operations" / "scripts"))
import load_jobs  # noqa: E402

LETTER = b'{"letter": "a"}'


class Bucket:
    """`get_object` as boto3's S3 client answers it: a body stream and its length, or an error for a key it lacks."""

    def __init__(self, objects):
        self.objects, self.read = objects, []

    def get_object(self, Bucket, Key):
        self.read.append((Bucket, Key))
        body = self.objects[Key]
        return {"Body": io.BytesIO(body), "ContentLength": len(body)}


@pytest.fixture
def bucket(monkeypatch):
    receipts = "".join(json.dumps({"file": name, "sha256": hashlib.sha256(LETTER).hexdigest()}) + "\n"
                       for name in ("letters/kind=1/a.json", "numbers/1.json")).encode()
    held = Bucket({"load/captures/x/receipts.jsonl": receipts, "load/captures/x/letters/kind=1/a.json": LETTER,
                   "load/captures/x/numbers/1.json": b"changed since its receipt"})
    monkeypatch.setattr(raw_capture, "_OBJECTS", Artifacts(s3=held))
    return held


def test_a_capture_in_s3_is_read_where_it_is_and_only_the_objects_asked_for(bucket):
    capture = raw_capture.located("s3://invented/load/captures/x/")
    _, receipts = raw_capture.receipts(capture)
    assert raw_capture.document_bytes(capture, receipts, "letters/kind=1/a.json") == LETTER
    assert raw_capture.document(capture, receipts, "letters/kind=1/a.json")["uri"] == "s3://invented/load/captures/x/letters/kind=1/a.json"
    assert bucket.read == [("invented", "load/captures/x/receipts.jsonl"), ("invented", "load/captures/x/letters/kind=1/a.json")]


def test_a_captured_object_that_differs_from_its_receipt_is_refused(bucket):
    capture = raw_capture.located("s3://invented/load/captures/x")
    _, receipts = raw_capture.receipts(capture)
    with pytest.raises(Conflict):
        raw_capture.document_bytes(capture, receipts, "numbers/1.json")


def test_a_receipts_file_over_its_bound_or_absent_is_refused(bucket, monkeypatch):
    with pytest.raises(ValueError):
        raw_capture.receipts(raw_capture.located("s3://invented/load/captures/none"))
    monkeypatch.setattr(raw_capture, "RECEIPTS_BYTES", 10)
    with pytest.raises(ValueError):
        raw_capture.receipts(raw_capture.located("s3://invented/load/captures/x"))


def test_the_load_command_takes_a_capture_in_s3(bucket):
    reading = {"bookkeeping": {"targets": {"t": {"steps": [{"name": "read", "input": {"files": "letters/*"}}]}}}}
    capture = raw_capture.located("s3://invented/load/captures/x")
    assert loading.documents(reading, "t", capture) == ["letters/kind=1/a.json"]
    assert raw_capture.located(capture) is capture


def test_a_local_capture_is_the_folder_it_names(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert raw_capture.located("one") == (tmp_path / "one").resolve()


@pytest.mark.parametrize("root", ["s3://invented/load/captures", "s3://invented/load/captures/"])
def test_a_step_is_handed_its_capture_under_an_s3_captures_folder(root, monkeypatch):
    monkeypatch.setattr(load_jobs, "CAPTURES", root)
    step = load_jobs.loads(next(s for s in load_jobs.load_jobs() if s.get("deliveries")))[0]
    given = load_jobs.arguments(step)
    assert given[given.index("--capture") + 1] == f"s3://invented/load/captures/{step['capture']}"
