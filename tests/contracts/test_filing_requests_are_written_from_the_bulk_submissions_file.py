"""The requests for a capture of filings' main documents are written from the bulk submissions file alone: the forms and dates
asked for, one for each filing, by filing quarter. Every company, filing and name here is invented."""

import hashlib
import json
import sys
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import filing_requests  # noqa: E402


def rows(*filings):
    keys = ("accessionNumber", "filingDate", "form", "primaryDocument")
    return {key: [filing[place] for filing in filings] for place, key in enumerate(keys)}


def bulk(path):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("CIK0000000007.json", json.dumps({"filings": {"recent": rows(
            ("0000000007-25-000001", "2025-02-03", "424B4", "offer.htm"),
            ("0000000007-25-000002", "2025-02-04", "424B2", "note.htm"),       # a form not asked for
            ("0000000007-23-000001", "2023-02-03", "424B4", "old.htm"),        # before the window
            ("0000000007-25-000003", "2025-05-02", "424B5", ""))}}))           # no document named
        archive.writestr("CIK0000000007-submissions-001.json",                 # an older page of the same company
                         json.dumps(rows(("0000000007-25-000004", "2025-05-05", "424B1", "page.htm"))))
        archive.writestr("CIK0000000009.json", json.dumps({"filings": {"recent": rows(  # the same filing under a second company
            ("0000000007-25-000001", "2025-02-03", "424B4", "offer.htm"))}}))


def written(tmp_path):
    bulk(tmp_path / "submissions.zip")
    counts = filing_requests.write(tmp_path / "submissions.zip", ["424B1", "424B4", "424B5"], date(2025, 1, 1), date(2025, 12, 31),
                                   tmp_path / "captures", "sec.prospectus", "prospectus", 4, "2026-01-01T00:00:00+00:00")
    units = {}
    for manifest in (tmp_path / "captures" / "sec.prospectus").glob("*/manifests/*.json"):
        assert manifest.stem == hashlib.sha256(manifest.read_bytes()).hexdigest()
        units[manifest.parts[-3]] = json.loads(manifest.read_bytes())["units"]
    return counts, units


def test_one_request_for_each_filing_of_the_forms_and_dates_by_quarter(tmp_path):
    counts, units = written(tmp_path)

    assert {quarter: [u["keys"]["accession_number"] for u in found] for quarter, found in units.items()} == {
        "2025q1": ["0000000007-25-000001"], "2025q2": ["0000000007-25-000004"]}
    assert counts == {"2025q1": 1, "2025q2": 1, "no_document": 1}


def test_a_request_names_the_filing_s_document_and_its_hash_is_the_unit_s_input(tmp_path):
    unit = written(tmp_path)[1]["2025q1"][0]
    body = Path(unit["input"]["uri"].removeprefix("file://")).read_bytes()

    assert hashlib.sha256(body).hexdigest() == unit["input"]["sha256"]
    assert json.loads(body) == {
        "document": "main", "feed": "prospectus", "version": 1, "requests_per_second": 4, "requested_at": "2026-01-01T00:00:00+00:00",
        "scope": {"accession_number": "0000000007-25-000001", "cik": "0000000007"},
        "url": "https://www.sec.gov/Archives/edgar/data/7/000000000725000001/offer.htm"}
    assert unit["keys"] == {"accession_number": "0000000007-25-000001", "cik": "0000000007", "feed": "prospectus",
                            "id": "0000000007-25-000001", "destination": unit["output"]}
    assert unit["output"].endswith("/sec.prospectus/2025q1/bronze/prospectus/sec/cik%3D0000000007/000000000725000001/receipt.json")


def test_the_capture_run_takes_each_manifest(tmp_path):
    from bezalel.bookkeeping.clean import config

    written(tmp_path)
    manifest = json.loads(next((tmp_path / "captures" / "sec.prospectus" / "2025q1" / "manifests").iterdir()).read_bytes())

    assert [item["key"] for item in config.worklist(manifest, {"steps": [{"name": "capture", "key": "{id}", "leases": ["{destination}"]}]})] == ["0000000007-25-000001"]


def test_writing_again_leaves_one_manifest_and_a_complete_quarter_alone(tmp_path):
    archive, captures = tmp_path / "submissions.zip", tmp_path / "captures"
    bulk(archive)

    def write(at):
        return filing_requests.write(archive, ["424B4"], date(2024, 1, 1), date(2026, 12, 31), captures, "a.source", "a_feed", 4, at)

    first = write("2026-01-01T00:00:00+00:00")
    quarters = sorted(k for k in first if k != "no_document")
    write("2026-01-02T00:00:00+00:00")
    assert [len(list((captures / "a.source" / q / "manifests").glob("*.json"))) for q in quarters] == [1] * len(quarters)
    (captures / "a.source" / quarters[0] / "receipts.jsonl").write_text("")
    assert quarters[0] not in write("2026-01-03T00:00:00+00:00")
