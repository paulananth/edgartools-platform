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
            archive.writestr(f"CIK{cik:010d}.json", json.dumps({"cik": cik}))
    ciks.write_text("1\n3\n")  # 2 is not asked for; the file holds no 3

    done = sec_daily_capture.main(["--source", "sec.company-facts", "--captures", str(captures),
                                   "--ciks", str(ciks), "--zip", str(bulk)])

    folder, = (captures / "company-facts").iterdir()
    receipts = [json.loads(line) for line in (folder / "receipts.jsonl").read_text().splitlines()]
    assert done == 0 and folder.name.startswith("named-")
    assert [row["key"] for row in receipts] == ["0000000001.json"]
    assert json.loads((folder / "0000000001.json").read_text()) == {"cik": 1}


@pytest.mark.parametrize(("source", "target"), [
    ("sec.company", "mastering"), ("sec.filing", "silver"), ("sec.ipo", "silver"), ("sec.thirteenf.filings", "silver"),
    ("sec.submissions.person", "mastering"), ("sec.company-facts", "silver")])
def test_a_load_takes_the_named_folder(source, target, monkeypatch):
    monkeypatch.setattr(load_jobs, "captures", lambda: "captures")
    monkeypatch.setattr(load_jobs, "found", lambda captures, pattern: tuple(
        (folder, {"revision": 1}) for folder in (f"{pattern.rsplit('/', 1)[0]}/named-20261225",)
        if Path(folder).match(pattern)))
    jobs = load_jobs.jobs_file(ARK / "rules" / "load-jobs.finance.yaml")
    taken = {delivery["capture"].rsplit("/", 1)[1]
             for step in jobs["subpipelines"] if (step.get("source"), step.get("target")) == (source, target)
             for delivery in load_jobs.resolve_input({"capture_run": "run", "minutes": 1, **step}, ARK / "sources")["deliveries"]}
    assert "named-20261225" in taken
