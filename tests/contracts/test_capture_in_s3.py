"""Read only the selected S3 capture content and require its receipt digest."""

import hashlib
import io
import json

import pytest

from edgar_warehouse.bookkeeping.clean.artifacts import Artifacts
from edgar_warehouse.mdm import raw_capture
from edgar_warehouse.mdm.store import Conflict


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
