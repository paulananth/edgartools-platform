"""A provider's downloaded bulk file is captured like a named capture: the listed companies' files and their receipts,
read from the zip, with no request and no identity."""

import json
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "ops"))
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import load_jobs  # noqa: E402
import sec_daily_capture  # noqa: E402

ARK = ROOT / "arks" / "finance"


def test_the_listed_companies_are_captured_from_the_zip(tmp_path, monkeypatch):
    monkeypatch.delenv("EDGAR_IDENTITY", raising=False)
    monkeypatch.setattr(sec_daily_capture.transport, "request", None, raising=False)
    bulk, ciks, captures = tmp_path / "companyfacts.zip", tmp_path / "ciks.txt", tmp_path / "captures"
    with zipfile.ZipFile(bulk, "w") as archive:
        for cik in (1, 2):
            archive.writestr(zipfile.ZipInfo(f"CIK{cik:010d}.json", (2026, 12, cik, 0, 13, 0)), json.dumps({"cik": cik}))
    ciks.write_text("1\n3\n")  # 2 is not asked for; the file holds no 3

    done = sec_daily_capture.main(["--source", "sec.company-facts", "--captures", str(captures),
                                   "--ciks", str(ciks), "--zip", str(bulk)])

    folder, = (captures / "company-facts").iterdir()
    receipts = [json.loads(line) for line in (folder / "receipts.jsonl").read_text().splitlines()]
    assert done == 0 and folder.name.startswith("named-")
    assert [row["key"] for row in receipts] == ["0000000001.json"]
    assert json.loads((folder / "0000000001.json").read_text()) == {"cik": 1}
    delivered = json.loads((folder / "delivery.json").read_text())  # the provider's own time, not when the file was copied
    assert delivered["facts"]["observed_at"].startswith("2026-12-02T05:13:00")  # 00:13 New York, the newest member


# The folder each load must take: the one the capture writes for its source's files.
SUBMISSIONS, FACTS = "sec.submissions.company/named-20261225", "company-facts/named-20261225"


@pytest.mark.parametrize(("source", "target", "written"), [
    ("sec.company", "mastering", SUBMISSIONS), ("sec.filing", "silver", SUBMISSIONS), ("sec.ipo", "silver", SUBMISSIONS),
    ("sec.thirteenf.filings", "silver", SUBMISSIONS), ("sec.submissions.person", "mastering", SUBMISSIONS),
    ("sec.company-facts", "silver", FACTS)])
def test_a_load_takes_the_named_folder(source, target, written, monkeypatch):
    monkeypatch.setattr(load_jobs, "captures", lambda: "captures")
    monkeypatch.setattr(load_jobs, "found", lambda captures, pattern: tuple(
        (folder, {"revision": 1}) for folder in (SUBMISSIONS, FACTS) if Path(folder).match(pattern)))
    jobs = load_jobs.jobs_file(ARK / "rules" / "load-jobs.finance.yaml")
    taken = {delivery["capture"]
             for step in jobs["subpipelines"] if (step.get("source"), step.get("target")) == (source, target)
             for delivery in load_jobs.resolve_input({"capture_run": "run", "minutes": 1, **step}, ARK / "sources")["deliveries"]}
    assert written in taken


@pytest.mark.parametrize(("since", "taken"), [(["--since", "2026-07-01"], [1]), ([], [1, 2])])
def test_a_zip_with_no_list_takes_every_company_it_holds_or_those_that_filed_since_a_date(since, taken, tmp_path, monkeypatch):
    monkeypatch.delenv("EDGAR_IDENTITY", raising=False)
    bulk, captures = tmp_path / "submissions.zip", tmp_path / "captures"
    with zipfile.ZipFile(bulk, "w") as archive:
        for cik, filed in ((1, "2026-07-01"), (2, "2026-06-30")):
            archive.writestr(f"CIK{cik:010d}.json", json.dumps({"filings": {"recent": {"filingDate": [filed]}}}))
        archive.writestr("CIK0000000001-submissions-001.json", json.dumps({"filingDate": ["2001-01-01"]}))  # an older page
        archive.writestr("placeholder.txt", "")

    done = sec_daily_capture.main(["--source", "sec.company", "--captures", str(captures), "--zip", str(bulk), *since])

    folder, = (captures / "sec.submissions.company").iterdir()
    receipts = [json.loads(line) for line in (folder / "receipts.jsonl").read_text().splitlines()]
    assert done == 0
    assert sorted(int(row["key"].rsplit("CIK", 1)[1].split(".")[0]) for row in receipts) == taken


@pytest.mark.parametrize(("extra", "says"), [
    (["--since", "2026-07-01"], "lists no filings"), (["--until", "2026-06-30"], "--zip takes no"),
    (["--filing-list", "CIK.json"], "--zip takes no")])
def test_a_zip_refuses_what_it_cannot_apply_and_writes_nothing(extra, says, tmp_path, capsys):
    bulk = tmp_path / "companyfacts.zip"
    with zipfile.ZipFile(bulk, "w") as archive:
        archive.writestr("CIK0000000001.json", json.dumps({"cik": 1}))

    code = sec_daily_capture.main(["--source", "sec.company-facts", "--captures", str(tmp_path / "out"),
                                   "--zip", str(bulk), *extra])

    assert code == 2 and says in capsys.readouterr().err and not (tmp_path / "out").exists()
