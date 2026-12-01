"""The complete folders a pattern names under the captures folder, on this disk and in S3, and what each states."""
from __future__ import annotations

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


@pytest.mark.parametrize("stated", [{"revision": -1}, {"revision": "3"}, {"facts": []}, {"count": 1}, []])
def test_a_delivery_file_that_states_anything_else_is_refused(tmp_path, stated):
    (tmp_path / "f").mkdir()
    (tmp_path / "f" / "delivery.json").write_text(json.dumps(stated))
    with pytest.raises(ValueError, match="delivery.json"):
        capture_folders.delivery(tmp_path, "f")
