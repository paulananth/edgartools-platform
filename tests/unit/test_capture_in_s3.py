"""A load reads a capture where it is: a folder on this disk, or an S3 prefix, with nothing copied."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import threading
from pathlib import Path

import pytest

from edgar_warehouse.bookkeeping.clean import artifacts as artifact_store
from edgar_warehouse.bookkeeping.clean.artifacts import Artifacts
from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.mdm import raw_capture
from edgar_warehouse.mdm.store import Conflict
from edgar_warehouse.rules import loading
from tests.support import s3
from tests.support.patching import checked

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
    monkeypatch.setattr(load_jobs.capture_folders, "s3_client", lambda: s3.Bucket())  # no dated folder in the bucket
    step = load_jobs.loads(next(s for s in load_jobs.load_jobs() if s.get("deliveries")))[0]
    given = load_jobs.arguments(step)
    assert given[given.index("--capture") + 1] == f"s3://invented/load/captures/{step['capture']}"


class Together(Bucket):
    """A bucket whose reads answer only once `at_once` of them are waiting, so a reader that asks one at a time fails."""

    def __init__(self, objects, at_once):
        super().__init__(objects)
        self.waiting = threading.Barrier(at_once, timeout=30)

    def get_object(self, Bucket, Key):
        self.waiting.wait()
        return super().get_object(Bucket, Key)


def many(count):
    bodies = {f"load/captures/x/{n}.json": f'{{"n": {n}}}'.encode() for n in range(count)}
    return bodies, {f"{n}.json": hashlib.sha256(bodies[f"load/captures/x/{n}.json"]).hexdigest() for n in range(count)}


def test_a_loop_over_captured_objects_in_s3_fetches_them_together_and_reads_each_once_in_order(monkeypatch):
    bodies, found = many(2 * artifact_store.READERS)
    held = Together(bodies, artifact_store.READERS)
    monkeypatch.setattr(raw_capture, "_OBJECTS", Artifacts(s3=held))
    capture = raw_capture.located("s3://invented/load/captures/x")
    keys = list(found)
    read = [raw_capture.document_bytes(capture, found, key) for key in raw_capture.ahead(capture, keys)]
    assert read == [bodies[f"load/captures/x/{key}"] for key in keys]
    assert sorted(held.read) == sorted(("invented", name) for name in bodies)  # one request an object: none asked twice


def test_an_object_that_cannot_be_fetched_ahead_is_refused_when_it_is_read(monkeypatch):
    bodies, found = many(2)
    del bodies["load/captures/x/1.json"]
    monkeypatch.setattr(raw_capture, "_OBJECTS", Artifacts(s3=Bucket(bodies)))
    capture = raw_capture.located("s3://invented/load/captures/x")
    reading = raw_capture.ahead(capture, list(found))
    assert raw_capture.document_bytes(capture, found, next(reading))
    with pytest.raises(Blocked):
        raw_capture.document_bytes(capture, found, next(reading))


def test_a_large_object_is_streamed_when_its_turn_comes_not_held_ahead(monkeypatch):
    monkeypatch.setattr(artifact_store, "AHEAD_BYTES", 3)
    store = Artifacts(s3=Bucket({"a": b"longer than the bound"}))
    ref = {"uri": "s3://invented/a", "sha256": hashlib.sha256(b"longer than the bound").hexdigest()}
    for group in store.ahead([ref], lambda item: item["uri"]):
        with store.verified_stream(group[0], max_bytes=64) as snapshot:
            assert snapshot.read() == b"longer than the bound"
    assert len(store.s3.read) == 2  # asked ahead and left, then streamed


def test_a_processs_artifact_stores_share_one_s3_client(monkeypatch):
    import boto3

    made = []
    checked(monkeypatch, boto3, "client", lambda *args, **kwargs: made.append(args) or Bucket({}))
    artifact_store._client.cache_clear()
    try:
        assert Artifacts().s3 is Artifacts().s3 and made == [("s3",)]
    finally:
        artifact_store._client.cache_clear()


def test_what_is_held_ahead_stays_within_the_groups_bound_and_every_object_is_still_read(monkeypatch):
    bodies, found = many(8)
    bound = 3 * len(bodies["load/captures/x/0.json"])
    monkeypatch.setattr(artifact_store, "AHEAD_GROUP_BYTES", bound)
    store = Artifacts(s3=Bucket(bodies))
    monkeypatch.setattr(raw_capture, "_OBJECTS", store)
    capture = raw_capture.located("s3://invented/load/captures/x")
    for key in raw_capture.ahead(capture, list(found)):
        assert sum(map(len, store._ahead.values())) <= bound
        assert raw_capture.document_bytes(capture, found, key) == bodies[f"load/captures/x/{key}"]
