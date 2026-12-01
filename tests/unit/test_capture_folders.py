"""The complete folders a pattern names under the captures folder, on this disk and in S3, and what each states."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

from tests.support import s3

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/data-operations/scripts"))
import capture_folders  # noqa: E402

FOLDERS = {
    "daily/day-20261202/receipts.jsonl": b"{}\n",
    "daily/day-20261202/delivery.json": json.dumps({"facts": {"seen": "b"}, "revision": 2}).encode(),
    "daily/day-20261130/receipts.jsonl": b"{}\n",
    "daily/day-20261130/bronze/x.json": b"{}",
    "daily/day-20261203/bronze/x.json": b"{}",  # a capture still writing: no receipts yet
    "daily/other-20261130/receipts.jsonl": b"{}\n",
}


@pytest.fixture(params=["disk", "s3"])
def captures(request, tmp_path, monkeypatch):
    """The same invented folders under a captures folder on this disk, or under a prefix of a bucket."""
    if request.param == "disk":
        for name, body in FOLDERS.items():
            (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / name).write_bytes(body)
        return str(tmp_path)
    bucket = s3.Bucket({f"load/captures/{name}": body for name, body in FOLDERS.items()}, page=1)
    monkeypatch.setattr(capture_folders, "s3_client", lambda: bucket)
    return "s3://invented/load/captures/"


def test_a_pattern_names_each_complete_folder_in_name_order(captures):
    assert capture_folders.complete(captures, "daily/day-*") == ["daily/day-20261130", "daily/day-20261202"]


def test_a_folder_states_its_facts_and_revision_or_nothing(captures):
    assert capture_folders.delivery(captures, "daily/day-20261202") == {"facts": {"seen": "b"}, "revision": 2}
    assert capture_folders.delivery(captures, "daily/day-20261130") == {}


def test_a_captures_folder_that_does_not_exist_has_no_folder(tmp_path):
    assert capture_folders.complete(tmp_path / "none", "daily/day-*") == []


@pytest.mark.parametrize("pattern", ["/daily/day-*", "daily/../day-*", "da*ly/day-*", "daily/day-20261130", "", None])
def test_a_pattern_is_a_folder_under_the_captures_folder_whose_last_part_alone_is_a_glob(tmp_path, pattern):
    with pytest.raises(ValueError, match="folders must be"):
        capture_folders.complete(tmp_path, pattern)


@pytest.mark.parametrize("stated", [{"revision": -1}, {"revision": "3"}, {"revision": 2**63}, {"facts": []}, {"count": 1}, []])
def test_a_delivery_file_that_states_anything_else_is_refused(tmp_path, stated):
    (tmp_path / "f").mkdir()
    (tmp_path / "f" / "delivery.json").write_text(json.dumps(stated))
    with pytest.raises(ValueError, match="delivery.json"):
        capture_folders.delivery(tmp_path, "f")


TICKERS = b'{"fields": [], "data": []}'
COMPANY = b'{"cik": "1"}'
FILES = [("warehouse/bronze/submissions/sec/cik=1/main/2026/12/01/CIK0000000001.json", COMPANY),
         ("warehouse/bronze/reference/sec/company_tickers_exchange/2026/12/01/company_tickers_exchange.json", TICKERS)]
STATED = {"facts": {"observed_at": "2026-12-01T11:00:00+00:00"}, "revision": 20261130}


@pytest.fixture(params=["disk", "s3"])
def empty(request, tmp_path, monkeypatch):
    """An empty captures folder on this disk or in a bucket, and the load's own reader pointed at the same place."""
    from edgar_warehouse.bookkeeping.clean.artifacts import Artifacts
    from edgar_warehouse.mdm import raw_capture

    if request.param == "disk":
        return str(tmp_path / "captures")
    bucket = s3.Bucket(page=2)
    monkeypatch.setattr(capture_folders, "s3_client", lambda: bucket)
    monkeypatch.setattr(raw_capture, "_OBJECTS", Artifacts(s3=bucket))
    return "s3://invented/load/captures"


def test_a_written_folder_is_complete_and_the_load_reads_each_file_by_its_receipt(empty):
    from edgar_warehouse.mdm import raw_capture

    rows = capture_folders.write(empty, "sec/daily-20261130", iter(FILES), STATED, kept=[("index/form.20261130.idx", b"lines")])
    assert [row["key"] for row in rows] == sorted(key for key, _ in FILES)
    capture = raw_capture.located(f"{empty}/sec/daily-20261130")
    raw, receipts = raw_capture.receipts(capture)
    assert [json.loads(line) for line in raw.decode().splitlines()] == [
        {"bytes": len(body), "key": key, "sha256": hashlib.sha256(body).hexdigest()} for key, body in sorted(FILES)]
    assert {key: raw_capture.document_bytes(capture, receipts, key) for key in receipts} == dict(FILES)
    assert capture_folders.complete(empty, "sec/daily-*") == ["sec/daily-20261130"]
    assert capture_folders.delivery(empty, "sec/daily-20261130") == STATED
    assert "index" in capture_folders.located(empty).folders("sec/daily-20261130")  # kept beside, named by no receipt


def test_a_complete_folder_is_never_written_again(empty):
    capture_folders.write(empty, "sec/daily-20261130", FILES, STATED)
    with pytest.raises(FileExistsError, match="never replaced"):
        capture_folders.write(empty, "sec/daily-20261130", [(FILES[0][0], b"other")], STATED)
    assert capture_folders.located(empty).read(f"sec/daily-20261130/{FILES[0][0].replace('warehouse/', '')}", 64) == COMPANY


def test_a_folder_a_stopped_capture_left_without_receipts_is_written_over(empty):
    def stopped():
        yield FILES[0][0], b"bytes the stopped capture fetched"
        raise ConnectionError("the capture stopped")
    with pytest.raises(ConnectionError):
        capture_folders.write(empty, "sec/daily-20261130", stopped(), STATED)
    assert capture_folders.complete(empty, "sec/daily-*") == []
    capture_folders.write(empty, "sec/daily-20261130", FILES, STATED)
    assert capture_folders.located(empty).read(f"sec/daily-20261130/{FILES[0][0].replace('warehouse/', '')}", 64) == COMPANY


def test_receipts_another_capture_wrote_meanwhile_are_never_replaced(empty):
    store = capture_folders.located(empty)

    def raced():
        yield FILES[0]
        written = b'{"bytes": 1, "key": "k", "sha256": "0"}\n'
        if isinstance(store, capture_folders.Bucket):
            store.client.put_object(Bucket=store.bucket, Key=store.key("sec/daily-20261130/receipts.jsonl"), Body=written)
        else:
            (store.root / "sec/daily-20261130/receipts.jsonl").write_bytes(written)
        yield FILES[1]
    with pytest.raises(FileExistsError):
        capture_folders.write(empty, "sec/daily-20261130", raced(), STATED)
    assert store.read("sec/daily-20261130/receipts.jsonl", 64) == b'{"bytes": 1, "key": "k", "sha256": "0"}\n'


def test_a_file_on_this_disk_is_written_from_its_path(empty, tmp_path):
    big = tmp_path / "20261201-0800-gleif-goldencopy-lei2-golden-copy.json.zip"
    big.write_bytes(b"z" * 300_000)
    (row,) = capture_folders.write(empty, "gleif/daily-20261201-0800", [(big.name, big)], {"facts": {"publication_count": 3}})
    assert row == {"bytes": 300_000, "key": big.name, "sha256": hashlib.sha256(b"z" * 300_000).hexdigest()}
    assert capture_folders.located(empty).read(f"gleif/daily-20261201-0800/{big.name}", 300_000) == b"z" * 300_000


@pytest.mark.parametrize("key", ["../x", "/x", "warehouse/bronze/../../x", "receipts.jsonl", "delivery.json", ""])
def test_a_file_is_kept_inside_its_folder_and_never_as_its_receipts_or_delivery(tmp_path, key):
    with pytest.raises(ValueError, match="inside"):
        capture_folders.write(tmp_path, "f", [(key, b"x")], {})
    assert not (tmp_path / "f" / "receipts.jsonl").exists()


def test_a_capture_holds_one_file_at_least_and_each_once(tmp_path):
    with pytest.raises(ValueError, match="no file"):
        capture_folders.write(tmp_path, "f", [], {})
    with pytest.raises(ValueError, match="twice"):
        capture_folders.write(tmp_path, "g", [FILES[0], FILES[0]], {})
