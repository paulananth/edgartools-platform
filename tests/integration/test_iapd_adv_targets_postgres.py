"""The Form ADV bulk file's two targets through real workers on PG16 (ticket 176).

An invented monthly file runs through Bookkeeping's claim, lease and verify path up to the
preparation (read, combine, record, prepare; the merge and the Change Journal have their own
tests): the filings carry their custodians, and the custodians are one record each however
many advisers name them. Every name and number is invented."""
from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.rules import frozen
import hashlib
import io
import json
import zipfile
from copy import deepcopy
from uuid import uuid4


from bezalel.bookkeeping.clean.database import grant_profile
from bezalel.bookkeeping.clean.engine import Bookkeeping
from bezalel.mdm import target_manifest
from bezalel.workers import mdm_prepare, source_combine, source_read
from tests.integration.test_adv_custodian_link import BASE, BD, CUSTODY, LEI, csv_text, custody, filing
from tests.integration.test_configured_bookkeeping_postgres import databases  # noqa: F401
from tests.support.bookkeeping_protocol import drive
from tests.support.memory_journal import MemoryJournal

WORKERS = {"source.read": source_read, "source.combine": source_combine, "mdm.prepare": mdm_prepare}
SOURCE = "iapd.adv"
KEY = "warehouse/bronze/reference/iapd_adv_bulk/2026-05/ADV_Filing_Data_20260501_20260531.zip"
# One filing naming four custody rows: the BD custodian twice, one by LEI, one by name only.
ROWS = [custody("F1", "EXAMPLE CLEARING LLC", bd=BD), custody("F1", "EXAMPLE CLEARING LLC", bd=BD),
        custody("F1", "EXAMPLE BANK NA", lei=LEI), custody("F1", "EXAMPLE TRUST CO")]
IDS = [f"bd:{BD}", f"lei:{LEI}", "name:EXAMPLE TRUST CO"]


def archive() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("IA_ADV_Base_A_20260501_20260531.csv", csv_text(BASE, [filing("F1"), filing("F2"), filing("F3")]))
        z.writestr("IA_Schedule_D_5K3_20260501_20260531.csv", csv_text(CUSTODY, ROWS))
        # Item 1.D(3): F1 lists its CIK twice and as filed, without SEC's leading zeros, a blank row and a row of spaces; F2 lists two, its own and a fund's; F3's rows are blank.
        z.writestr("IA_1D3_CIK_20260501_20260531.csv", csv_text(["FilingID", "CIK"], [["F1", "900001"], ["F1", "900001"], ["F1", ""], ["F1", "   "],
                                                                                    ["F2", "900003"], ["F2", "900004"], ["F3", ""], ["F3", "  "]]))
        z.writestr("IA_Schedule_D_7A_CIK_20260501_20260531.csv",
                   csv_text(["FilingID", "ReferenceID", "CIK"], [["F1", "1", "900002"]]))
        z.writestr("ERA_ADV_Base_20260501_20260531.csv", csv_text(BASE, []))
        z.writestr("ERA_1D3_CIK_20260501_20260531.csv", csv_text(["FilingID", "CIK"], []))
        z.writestr("ERA_Schedule_D_7A_CIK_20260501_20260531.csv", csv_text(["FilingID", "ReferenceID", "CIK"], []))
    return out.getvalue()


def capture(tmp_path):
    raw = archive()
    path = tmp_path / "capture" / "bronze" / KEY.removeprefix("warehouse/bronze/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    (tmp_path / "capture" / "receipts.jsonl").write_text(
        json.dumps({"bytes": len(raw), "key": KEY, "sha256": hashlib.sha256(raw).hexdigest()}) + "\n")
    (tmp_path / "documents.json").write_text(json.dumps([KEY]))
    return {"source": SOURCE, "capture": str(tmp_path / "capture"), "documents": str(tmp_path / "documents.json"),
            "capture_run": "capture-1", "output": str(tmp_path / "bundle"), "as_of": "2026-11-02T00:00:00Z",
            "revision": 0, "journal": MemoryJournal(), "facts": {"published": "2026-05-31T00:00:00Z"}}


def prepared(databases, tmp_path, target):
    """Plan the target, run it without merge and journal, and return the prepared records."""
    report = target_manifest.write_manifest(**capture(tmp_path), target=target)
    for profile in WORKERS:
        grant_profile(databases.admin, profile=profile, worker="bk_runtime")
    reading = deepcopy(target_manifest.rules_files.source(SOURCE))
    plan = deepcopy(reading["bookkeeping"]["targets"][target])
    names = [s["name"] for s in plan["steps"]]
    assert names[names.index("merge"):] in (["merge", "processed"], ["merge", "land_custody", "processed"])
    plan["steps"] = plan["steps"][:names.index("merge")]  # the merge, the silver landing and the journal step have their own tests
    body = {"source": f"iapd-{uuid4().hex}", "bookkeeping": {"version": 2, "targets": {target: plan}}}
    book = Bookkeeping(databases.runtime)
    steps = book.artifacts.json(report["manifest"])["steps"]
    for later in ("merge", "land_custody", "processed"):
        steps.pop(later, None)
    manifest = book.artifacts.put(tmp_path.as_uri() + "/submitted", {"version": 2, "steps": steps})
    saved = frozen.of("source", body["source"], body)
    rules = Artifacts().put(tmp_path.as_uri() + "/rules", saved)
    rid = book.start(rules_ref=rules, inputs_ref=manifest, target=target, scope={"test": body["source"]})
    state = drive(book, rid, databases.ledger, workers=WORKERS)
    assert state["run"]["state"] == "complete"
    book.resume(rid)  # nothing is redone
    assert drive(book, rid, databases.ledger, workers=WORKERS)["counts"] == state["counts"]
    lines = (tmp_path / "bundle/prepare/records.0.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


def test_the_filing_carries_its_custodians(databases, tmp_path):
    record = {r["filing_id"]: r for r in prepared(databases, tmp_path, "mastering")}["F1"]
    assert (record["filing_id"], record["crd"]) == ("F1", "999001")
    assert record["custodians"] == IDS  # the BD custodian once, however many rows name it
    assert record["ciks"] == ["900001"]  # once, as filed: the identifier format pads it for MDM
    assert record["related_persons"] == ["0000900002"]  # zero-filled: the key of SEC's Company record


def test_a_filing_listing_several_ciks_lends_none(databases, tmp_path):
    several = {r["filing_id"]: r for r in prepared(databases, tmp_path, "mastering")}["F2"]
    assert several["ciks"] == []  # its own and a fund's: each another Company, so neither identifies the adviser


def test_a_filing_whose_cik_rows_are_blank_lands_with_none(databases, tmp_path):
    blank = {r["filing_id"]: r for r in prepared(databases, tmp_path, "mastering")}["F3"]
    assert blank["ciks"] == []


def test_a_custodian_named_by_several_rows_is_one_record(databases, tmp_path):
    records = prepared(databases, tmp_path, "custodians")
    assert sorted(r["custodian_id"] for r in records) == IDS  # four rows, three custodians
