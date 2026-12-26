"""Each requested filing is fetched once into the capture file a load reads; a run again asks for nothing it holds, and a filing
the provider does not have is counted. Every company, filing and page here is invented."""

import json
import sys
import zipfile
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import fetch_filings  # noqa: E402
import filing_requests  # noqa: E402


def requests(folder):
    units = []
    for number, name in enumerate(("offer.htm", "gone.htm"), 1):
        request = folder / "requests" / f"{number}.json"
        request.parent.mkdir(parents=True, exist_ok=True)
        request.write_text(json.dumps({"feed": "prospectus", "url": f"https://www.sec.gov/{name}",
                                       "scope": {"cik": "0000000007", "accession_number": f"0000000007-25-00000{number}"}}))
        units.append({"input": {"uri": request.as_uri()}, "output": (folder / "bronze" / str(number) / "receipt.json").as_uri()})
    (folder / "manifests").mkdir()
    (folder / "manifests" / "m.json").write_text(json.dumps({"version": 1, "units": units}))


def test_each_filing_is_fetched_once_and_a_missing_one_is_counted(tmp_path):
    requests(tmp_path)
    asked = []

    def get(url):
        asked.append(url)
        return b"<html>offer</html>" if url.endswith("offer.htm") else None

    first = fetch_filings.fetch(tmp_path, "sec.prospectus", get)
    again = fetch_filings.fetch(tmp_path, "sec.prospectus", get)

    assert first == {"fetched": 1, "held": 0, "missing": 1, "failed": 0}
    assert again == {"fetched": 0, "held": 1, "missing": 0, "failed": 0}
    assert asked.count("https://www.sec.gov/offer.htm") == 1
    held = tmp_path / "bronze" / "1" / "receipt.json.capture.zip"
    with zipfile.ZipFile(held) as archive:
        metadata = json.loads(archive.read("metadata.json"))
        assert archive.read("payload") == b"<html>offer</html>"
    assert metadata["scope"] == {"cik": "0000000007", "accession_number": "0000000007-25-000001"} and metadata["captured_at"]
    receipts = [json.loads(line) for line in (tmp_path / "receipts.jsonl").read_text().splitlines()]
    assert [r["file"] for r in receipts] == ["bronze/1/receipt.json.capture.zip"]


def test_a_filing_the_provider_does_not_answer_is_counted_and_the_rest_are_fetched(tmp_path):
    requests(tmp_path)

    def get(url):
        if url.endswith("offer.htm"):
            raise fetch_filings.transport.Unanswered("no answer")
        return b"page"

    assert fetch_filings.fetch(tmp_path, "sec.prospectus", get) == {"fetched": 1, "held": 0, "missing": 0, "failed": 1}
    assert not (tmp_path / "receipts.jsonl").exists()  # not complete: the load must not take it


def test_an_address_written_with_an_escape_names_the_folder_decoded(tmp_path):
    assert fetch_filings.local((tmp_path / "x").as_uri() + "/cik%3D0000000007/receipt.json") == tmp_path / "x" / "cik=0000000007" / "receipt.json"


@pytest.mark.parametrize("status, asked_for", [(403, 1), (None, 2)])
def test_a_refusal_stops_at_once_and_a_provider_that_is_down_stops_the_run(tmp_path, monkeypatch, status, asked_for):
    requests(tmp_path)
    monkeypatch.setattr(fetch_filings.sec_requests, "DOWN", 2)
    asked = []

    def get(url):
        asked.append(url)
        raise fetch_filings.transport.Unanswered("no", status=status) if status else fetch_filings.transport.Unanswered("no")

    with pytest.raises(fetch_filings.transport.Unanswered):
        fetch_filings.fetch(tmp_path, "sec.prospectus", get)

    assert len(asked) == asked_for and not (tmp_path / "receipts.jsonl").exists()


def test_a_folder_with_receipts_is_complete_and_nothing_more_is_asked(tmp_path):
    requests(tmp_path)
    fetch_filings.fetch(tmp_path, "sec.prospectus", lambda url: b"page" if url.endswith("offer.htm") else None)
    asked = []

    again = fetch_filings.fetch(tmp_path, "sec.prospectus", lambda url: asked.append(url) or b"late")

    assert asked == [] and again == {"fetched": 0, "held": 1, "missing": 0, "failed": 0}
    assert len((tmp_path / "missing.jsonl").read_text().splitlines()) == 1


def test_a_blank_answer_or_an_unusable_address_is_counted_and_gets_no_receipt(tmp_path):
    requests(tmp_path)

    def get(url):
        if url.endswith("offer.htm"):
            raise ValueError("URL is outside the approved provider endpoint")
        return b"   \n"

    assert fetch_filings.fetch(tmp_path, "sec.prospectus", get) == {"fetched": 0, "held": 0, "missing": 0, "failed": 2}
    assert not (tmp_path / "receipts.jsonl").exists()


def test_a_filing_several_companies_list_is_asked_once_for_the_lowest_cik(tmp_path):
    bulk = tmp_path / "submissions.zip"
    listed = {"accessionNumber": ["0000000007-25-000001"], "filingDate": ["2025-02-03"], "form": ["424B4"], "primaryDocument": ["a.htm"]}
    with zipfile.ZipFile(bulk, "w") as archive:
        for cik in ("0000000009", "0000000008"):  # invented, written highest first
            archive.writestr(f"CIK{cik}.json", json.dumps({"filings": {"recent": listed}}))
    counts = filing_requests.write(bulk, ["424B4"], date(2025, 1, 1), date(2025, 3, 31), tmp_path, "sec.prospectus", "filings", 1,
                                   "2026-12-26T00:00:00+00:00")
    assert counts["2025q1"] == 1
    requests = [json.loads(path.read_text()) for path in (tmp_path / "sec.prospectus/2025q1/requests").glob("*.json")]
    assert [one["scope"]["cik"] for one in requests if "scope" in one] == ["0000000008"]
