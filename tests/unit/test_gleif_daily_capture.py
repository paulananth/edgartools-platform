"""The GLEIF daily capture: the latest full Level 1 golden copy into its own publisher folder, which the GLEIF load reads.
Every request goes to a fake; every value is invented."""
from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timezone
from functools import partial
from pathlib import Path

import httpx
import pytest

import capture_folders
from edgar_warehouse.mdm import raw_capture
from edgar_warehouse.workers import provider_transport as transport
from tests.support.patching import checked

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("gleif_daily_capture", ROOT / "scripts/ops/gleif_daily_capture.py")
capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capture)
NAME = "20261201-0800-gleif-goldencopy-lei2-golden-copy.json.zip"
FILE = f"https://goldencopy.gleif.org/storage/golden-copy-files/2026/12/01/1/{NAME}"
BODY = b"PK invented archive bytes"
NOON = partial(datetime, 2026, 12, 1, 12, 0, tzinfo=timezone.utc)  # the capture's clock


def listing(url: str = FILE, size: int = len(BODY)) -> bytes:
    return json.dumps({"data": {"lei2": {"publish_date": "2026-12-01 08:00:00", "full_file": {"json": {
        "url": url, "record_count": 7, "size": size}}}}}).encode()


class Gleif:
    """GLEIF as the capture asks it: the listing, and the file written to where the capture names, as given."""

    def __init__(self, answer: bytes, body: bytes = BODY):
        self.answer, self.body, self.asked = answer, body, []

    def get(self, url: str) -> bytes:
        self.asked.append(url)
        return self.answer

    def download(self, url: str, path: Path, size: int) -> None:
        self.asked.append(url)
        path.write_bytes(self.body)


def test_the_latest_publication_is_captured_into_a_folder_the_gleif_load_reads_after_the_publisher_one(tmp_path):
    gleif = Gleif(listing())
    assert capture.capture(str(tmp_path), gleif.get, gleif.download, NOON) == {
        "folder": "gleif/daily-20261201-0800", "publication_count": 7, "bytes": len(BODY), "requests": 2}
    folder = raw_capture.located(tmp_path / "gleif/daily-20261201-0800")
    _, receipts = raw_capture.receipts(folder)
    assert {key: raw_capture.document_bytes(folder, receipts, key) for key in receipts} == {NAME: BODY}
    assert capture_folders.delivery(str(tmp_path), "gleif/daily-20261201-0800") == {
        "facts": {"publication_count": 7}, "revision": 2026120112000000000}

    spec = importlib.util.spec_from_file_location("load_jobs_for_gleif", ROOT / "skills/data-operations/scripts/load_jobs.py")
    jobs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(jobs)
    jobs.CAPTURES = str(tmp_path)
    steps = {step["name"]: step for step in jobs.load_jobs()}
    loaded = [(one["capture"], one["facts"], one.get("revision")) for one in jobs.loads(steps["gleif"])]
    assert loaded[1:] == [("gleif/daily-20261201-0800", {"publication_count": 7}, 2026120112000000000)]
    assert "gleif/daily-20261201-0800" not in [one["capture"] for one in jobs.loads(steps["gleif-pairs"])]  # it reads rr


def test_a_publication_already_captured_is_not_downloaded_again(tmp_path):
    capture.capture(str(tmp_path), Gleif(listing()).get, Gleif(listing()).download, NOON)
    again = Gleif(listing())
    assert capture.capture(str(tmp_path), again.get, again.download, NOON) == {
        "folder": "gleif/daily-20261201-0800", "complete": True, "requests": 1}
    assert again.asked == [capture.LISTING]


@pytest.mark.parametrize("url", [FILE.replace(NAME, "20261201-0800-gleif-goldencopy-lei2-last-day.json.zip"),
                                 FILE.replace(NAME, "lei2-golden-copy.json.zip")])
def test_a_file_the_load_would_not_read_is_refused_before_it_is_downloaded(tmp_path, url):
    gleif = Gleif(listing(url))
    with pytest.raises(ValueError, match="full golden copy"):
        capture.capture(str(tmp_path), gleif.get, gleif.download, NOON)
    assert gleif.asked == [capture.LISTING]


def test_a_file_is_downloaded_whatever_size_the_listing_states(tmp_path):
    gleif = Gleif(listing(size=10**13))
    with pytest.raises(ValueError, match="the listing states"):  # the invented body is shorter than listed
        capture.capture(str(tmp_path), gleif.get, gleif.download, NOON)
    assert gleif.asked == [capture.LISTING, FILE]


def test_a_download_that_differs_from_the_size_the_listing_states_leaves_no_capture(tmp_path):
    gleif = Gleif(listing(size=len(BODY) + 1))
    with pytest.raises(ValueError, match="states"):
        capture.capture(str(tmp_path), gleif.get, gleif.download, NOON)
    assert capture_folders.complete(str(tmp_path), "gleif/daily-*") == []


def test_the_file_is_streamed_to_disk_from_an_approved_url_and_bounded_by_its_stated_size(tmp_path, monkeypatch):
    seen = []

    def gleif(request):
        seen.append(str(request.url))
        return httpx.Response(200, content=BODY)
    monkeypatch.setattr(transport.httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(gleif)))
    monkeypatch.setattr(transport.time, "sleep", lambda pause: None)
    get, download = capture.gleif_requests()
    download(FILE, tmp_path / NAME, len(BODY))
    assert (tmp_path / NAME).read_bytes() == BODY and get(capture.LISTING) == BODY
    with pytest.raises(ValueError, match="byte bound"):
        download(FILE, tmp_path / "short", len(BODY) - 1)
    with pytest.raises(ValueError, match="outside"):
        download("https://elsewhere.invalid/" + NAME, tmp_path / "x", len(BODY))
    assert seen == [FILE, capture.LISTING, FILE]


def test_a_plan_names_the_newest_capture_and_sends_no_request(tmp_path, monkeypatch, capsys):
    (tmp_path / "gleif/daily-20261130-1600").mkdir(parents=True)
    (tmp_path / "gleif/daily-20261130-1600/receipts.jsonl").write_text("{}\n")
    checked(monkeypatch, capture, "gleif_requests", lambda *, before_request=None: pytest.fail("a plan sends no request"))
    assert capture.main(["--plan", "--captures", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out) == {"newest": "gleif/daily-20261130-1600", "asks": capture.LISTING}


@pytest.mark.parametrize("body, expected", [(BODY, ["file_downloaded", "finished"]), (BODY[:-1], ["failed"])])
def test_capture_log_distinguishes_a_download_from_completion_or_failure(tmp_path, monkeypatch, capsys, body, expected):
    def gleif(request):
        return httpx.Response(200, content=listing() if str(request.url) == capture.LISTING else body)

    monkeypatch.setattr(transport.httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(gleif)))
    monkeypatch.setattr(transport.time, "sleep", lambda pause: None)
    args = ["--captures", str(tmp_path)]
    if body == BODY:
        assert capture.main(args) == 0
    else:
        with pytest.raises(ValueError, match="bytes; the listing states"):
            capture.main(args)

    output = capsys.readouterr()
    records = [json.loads(line.removeprefix("CAPTURE_EVENT ")) for line in output.err.splitlines()]
    assert [record["event"] for record in records[:2]] == ["started", "progress"]
    assert [record["event"] for record in records[2:]] == expected
    assert [record["requests"] for record in records] == [0, 1] + [2] * len(expected)
    assert FILE not in output.err
    if body == BODY:
        assert records[2]["bytes"] == len(BODY)
        assert json.loads(output.out)["requests"] == records[-1]["requests"]
        assert capture_folders.complete(str(tmp_path), "gleif/daily-*")
    else:
        assert not output.out and not capture_folders.complete(str(tmp_path), "gleif/daily-*")


def test_the_listing_is_kept_beside_the_file_as_gleif_sent_it(tmp_path):
    gleif = Gleif(listing())
    capture.capture(str(tmp_path), gleif.get, gleif.download, NOON)
    assert (tmp_path / "gleif/daily-20261201-0800/publication/latest.json").read_bytes() == listing()
