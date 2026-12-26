"""One GLEIF publication is captured as a folder for each file, with that file's own record count, and each GLEIF load takes the
newest folder of the file it reads. Invented listing and files on this disk; no request is sent."""
import fnmatch
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts/ops"), str(ROOT / "skills/data-operations/scripts")]
import gleif_daily_capture as gleif  # noqa: E402

COUNTS = {"lei2": 7, "rr": 5, "repex": 3}
FOLDERS = {"lei2": "gleif/daily-20261201-0800", "rr": "gleif.relationships/daily-20261201-0800",
           "repex": "gleif.reporting-exceptions/daily-20261201-0800"}


def name(kind: str) -> str:
    return f"20261201-0800-gleif-goldencopy-{kind}-golden-copy.json.zip"


def listing(**names) -> bytes:
    return json.dumps({"data": {kind: {"publish_date": "2026-12-01 08:00:00", "full_file": {"json": {
        "url": f"https://example.invalid/{names.get(kind, name(kind))}", "size": len(kind), "record_count": count}}}
        for kind, count in COUNTS.items()}}).encode()


def captured(place: Path, answer: bytes, asked: list) -> list[dict]:
    def download(url, path, size):
        asked.append(url.rsplit("/", 1)[-1])
        path.write_bytes(asked[-1].split("-")[4].encode())  # a file as long as the listing states
    return gleif.capture(str(place), lambda url: answer, download, lambda: datetime(2026, 12, 1, 9, tzinfo=timezone.utc))


def test_each_file_of_a_publication_has_its_own_folder_and_record_count(tmp_path):
    asked = []
    found = captured(tmp_path, listing(), asked)
    assert asked == [name("lei2"), name("rr"), name("repex")]
    assert {each["folder"]: each["publication_count"] for each in found} == {FOLDERS[kind]: COUNTS[kind] for kind in COUNTS}
    for kind, folder in FOLDERS.items():
        assert json.loads((tmp_path / folder / "delivery.json").read_text())["facts"] == {"publication_count": COUNTS[kind]}
        (receipt,) = (tmp_path / folder / "receipts.jsonl").read_text().splitlines()
        assert json.loads(receipt)["key"] == name(kind)


def test_a_capture_takes_only_the_files_it_lacks(tmp_path):
    (tmp_path / FOLDERS["lei2"]).mkdir(parents=True)
    (tmp_path / FOLDERS["lei2"] / "receipts.jsonl").write_text("")
    asked = []
    captured(tmp_path, listing(), asked)
    assert asked == [name("rr"), name("repex")]
    asked.clear()
    assert all(each["complete"] for each in captured(tmp_path, listing(), asked)) and asked == []


def test_a_listing_that_names_another_file_downloads_nothing(tmp_path):
    asked = []
    with pytest.raises(ValueError, match="rr-last-day"):
        captured(tmp_path, listing(rr="20261201-0800-gleif-goldencopy-rr-last-day.json.zip"), asked)
    assert asked == []


def test_each_gleif_load_takes_the_newest_folder_of_the_file_its_target_reads():
    from bezalel.rules import files

    root = files.sources_root()
    source, inputs = files.source("gleif"), files.load(root / "gleif/inputs.yaml")["inputs"]
    jobs = [job for job in files.combined(files.ROOT / "load-jobs.yaml")["subpipelines"] if job.get("source") == "gleif"]
    reads = {}
    for job in jobs:
        names = [job["input"]] if isinstance(job["input"], str) else job["input"]
        (daily,) = [inputs[each] for each in names if "folders" in inputs[each]]
        (kind,) = [kind for kind, folder in FOLDERS.items() if fnmatch.fnmatchcase(folder, daily["folders"])]
        read, = [step for step in source["bookkeeping"]["targets"][job["target"]]["steps"] if step["operation"] == "source.read"]
        assert daily["newest"] is True and fnmatch.fnmatchcase(name(kind), read["input"]["files"]), job["name"]
        reads[job["name"]] = kind
    assert reads == {"gleif-companies": "lei2", "gleif-parent-exceptions": "repex", "gleif-parent-links": "rr"}
