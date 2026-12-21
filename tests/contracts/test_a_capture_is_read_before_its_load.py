"""An unreadable captured document is named before a load, not by the load that stops on it."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/data-operations/scripts"))
import capture_reads as reads  # noqa: E402


def check(source, folder):
    """(exit code, the lines it prints), run as an operator runs it."""
    done = subprocess.run([sys.executable, ROOT / "skills/data-operations/scripts/capture_reads.py", "--source", source, folder],
                          cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT)}, capture_output=True, text=True, timeout=60)
    return done.returncode, done.stdout.splitlines()


TABLE = """<informationTable><infoTable><nameOfIssuer>INVENTED CO</nameOfIssuer><titleOfClass>COM</titleOfClass><cusip>000000000</cusip>
<value>5</value><shrsOrPrnAmt><sshPrnamt>1</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt></infoTable>"""
CLOSED = TABLE + "</informationTable>"


def captured(folder, documents):
    for key, body in documents.items():
        (folder / key).parent.mkdir(parents=True, exist_ok=True)
        (folder / key).write_text(body)
    (folder / "receipts.jsonl").write_text("".join(json.dumps({"key": key, "sha256": "0" * 64}) + "\n" for key in documents))
    return str(folder)


def test_only_the_document_the_source_cannot_read_is_named(tmp_path):
    folder = captured(tmp_path, {"cik=1/accession=a/information_table.xml": CLOSED, "cik=2/accession=b/information_table.xml": TABLE,
                                 "form.20260203.idx": "not a holdings table"})
    code, said = check("sec.thirteenf.securities", folder)
    assert code == 1
    assert len(said) == 2 and "cik=2/accession=b/information_table.xml: malformed" in said[0]
    assert said[1] == "1 of 2 documents read, 1 refused"


def test_a_capture_that_reads_whole_passes(tmp_path):
    folder = captured(tmp_path, {"cik=1/accession=a/information_table.xml": CLOSED})
    assert check("sec.thirteenf.securities", folder) == (0, ["1 of 1 documents read, 0 refused"])


@pytest.mark.parametrize("source, documents", [
    ("sec.thirteenf.securities", {"form.20260203.idx": "x"}),  # nothing of the source
    ("sec.company", {"a.json": "{}"}),  # its reading needs what a run supplies
])
def test_a_capture_not_checked_never_passes(tmp_path, source, documents):
    code, said = check(source, captured(tmp_path, documents))
    assert code == 2 and said[0].startswith("NOT CHECKED")


def test_a_captured_document_that_is_gone_is_named_and_the_rest_are_read(tmp_path):
    folder = captured(tmp_path, {"cik=1/accession=a/information_table.xml": CLOSED, "cik=2/accession=b/information_table.xml": CLOSED})
    (tmp_path / "cik=1/accession=a/information_table.xml").unlink()
    code, said = check("sec.thirteenf.securities", folder)
    assert code == 1
    assert "cik=1/accession=a/information_table.xml: FileNotFoundError" in said[0] and said[1] == "1 of 2 documents read, 1 refused"


def test_a_folder_with_no_receipts_is_not_checked(tmp_path):
    code, said = check("sec.thirteenf.securities", str(tmp_path))
    assert code == 2 and said[0].startswith("NOT CHECKED")


def test_a_source_whose_reading_takes_a_fact_of_the_run_is_not_checked():
    """No one can give the fact here, so its documents are not read without it."""
    contract = {"pass": {"context": {"period": {"fact": "period"}}}, "read": {"format": "json", "tables": {}}}
    assert "run supplies" in reads.unchecked(contract)


def test_a_document_the_load_sets_aside_is_named_and_not_refused(tmp_path, monkeypatch, capsys):
    from bezalel.rules import loading

    folder = captured(tmp_path, {"cik=1/accession=a/information_table.xml": CLOSED, "cik=2/accession=b/information_table.xml": TABLE})
    monkeypatch.setattr(loading, "set_aside", lambda source: {"0" * 64: "its last closing tag is missing"})
    (tmp_path / "receipts.jsonl").write_text(
        json.dumps({"key": "cik=1/accession=a/information_table.xml", "sha256": "1" * 64}) + "\n"
        + json.dumps({"key": "cik=2/accession=b/information_table.xml", "sha256": "0" * 64}) + "\n")
    assert reads.main(["--source", "sec.thirteenf.securities", "--workers", "1", folder]) == 0
    said = capsys.readouterr()
    assert said.err.strip() == f"SET ASIDE {tmp_path.name}/cik=2/accession=b/information_table.xml: its last closing tag is missing"
    assert said.out.strip() == "1 of 1 documents read, 0 refused"
