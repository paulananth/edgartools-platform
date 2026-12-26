"""Each requested filing is fetched once into the capture file a load reads; a run again asks for nothing it holds, and a filing
the provider does not have is counted. Every company, filing and page here is invented."""

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import fetch_filings  # noqa: E402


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
    assert again == {"fetched": 0, "held": 1, "missing": 1, "failed": 0}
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
