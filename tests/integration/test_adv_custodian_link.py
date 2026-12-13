"""Real PG16: an adviser links to its custodians (ticket 75).

The real chain on two invented monthly Form ADV files: the filings and custody
source extracts (each file's month end in their context), combine.yaml,
mdm.prepare (filings and custodians, dated by `published`; a custodian one
record, restated by each file), the two Dataset Contracts, then the Merge Stage with the Form ADV
matching rules switched on in a copy of the policy. A custodian named by its
BD number or by its LEI is linked; one named only by name is linked once its name makes its Company; a custodian
named again in a later month keeps one link, its start at the first month and
its `last_seen` at the later one. Invented values only.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path


from edgar_warehouse.bookkeeping.clean.artifacts import Artifacts
from edgar_warehouse.mdm.evidence import subject_key
from edgar_warehouse.rules import files
from tests.support import masters, source_chain as chain

NAME, FILINGS, CUSTODIANS = "iapd.adv", "iapd.adv.filings.v2", "iapd.adv.custodians.v1"
FOLDER = files.sources_root() / NAME
CRD, BD, LEI = "999001", "8-99901", "9999000000EXAMPLE016"  # invented; the LEI's check digits are valid
MAY, JUNE = "2026-05-31T00:00:00+00:00", "2026-06-30T00:00:00+00:00"
BASE = ["FilingID", "DateSubmitted", "1A", "1B1", "1D", "1E1", "1P", "1F1-Street 1", "1F1-Street 2",
        "1F1-City", "1F1-State", "1F1-Country", "1F1-Postal"]
CUSTODY = ["Filing ID", "5K(3)(a)", "5K(3)(b)", "5K(3)(c) City", "5K(3)(c) State", "5K(3)(c) Country",
           "5K(3)(d)", "5K(3)(e)", "5K(3)(f)", "5K(3)(g)"]


def filing(filing_id: str) -> list[str]:
    return [filing_id, "05/20/2026 10:00:00 AM", "EXAMPLE ADVISERS LLC", "", "801-99901", CRD, "",
            "1 Example Way", "", "Example City", "NY", "United States", "10001"]


def custody(filing_id: str, name: str, bd: str = "", lei: str = "") -> list[str]:
    return [filing_id, name, "", "Example City", "NY", "United States", "N", bd, lei, "1000"]


MONTHS = {
    # May: one custodian by BD number (named twice: one link), one by LEI, one by name only.
    MAY: ([filing("F1")], [custody("F1", "EXAMPLE CLEARING LLC", bd=BD),
                           custody("F1", "EXAMPLE CLEARING LLC", bd=BD),
                           custody("F1", "EXAMPLE BANK NA", lei=LEI),
                           custody("F1", "EXAMPLE TRUST CO")]),
    # June: the adviser's next filing names the BD custodian again.
    JUNE: ([filing("F2")], [custody("F2", "EXAMPLE CLEARING LLC", bd=BD)]),
}

RELATED = {MAY: [["F1", "1", "900002"]]}
JULY, AUGUST = "2026-07-31T00:00:00+00:00", "2026-08-31T00:00:00+00:00"
def custody_in(filing_id: str, name: str, city: str) -> list[str]:
    return [filing_id, name, "", city, "NY", "United States", "N", "", "", "1000"]


MONTHS[AUGUST] = ([filing("F4")], [custody_in("F4", "EXAMPLE CAPITAL", "Example City"),
                                   custody_in("F4", "EXAMPLE CAPITAL", "Other City"),
                                   custody_in("F4", "EXAMPLE HOLDINGS INC", "Example City"),
                                   custody_in("F4", "EXAMPLE HOLDINGS INC", "Other City")])
MONTHS[JULY] = ([filing("F3")], [custody("F3", "EXAMPLE HOLDINGS INC"), custody("F3", "EXAMPLE CAPITAL"),
                                 custody("F3", "EXAMPLE FUND N.A.")])


def csv_text(header: list[str], rows: list[list[str]]) -> str:
    return "\n".join(",".join(f'"{v}"' for v in r) for r in [header, *rows]) + "\n"


def read(store, root: Path, contract_file: str, raw: dict, published: str | None) -> dict:
    root.mkdir(parents=True, exist_ok=True)
    body = {"source": NAME, "execution": {"profile": "source.read", "workers": 1, "max_artifacts": 1},
            **files.load(FOLDER / contract_file)}
    values = {"published": published} if published else {}
    context = store.put(root.as_uri(), {"version": 1, "input": raw, "values": values})
    return chain.read(store, root, body, [{"input": raw, "context": context}], 2)


def declared(table: str) -> dict:
    """The keys the source itself gives its `mdm.prepare` step for a table: what a real load runs."""
    targets = files.source(NAME)["bookkeeping"]["targets"].values()
    (keys,) = [step["input"]["keys"] for target in targets for step in target["steps"]
               if step["operation"] == "mdm.prepare" and step["input"]["keys"]["table"] == table]
    return {k: v for k, v in keys.items() if k not in ("table", "dataset", "record_column")}


def prepare(store, root: Path, reading: dict, table: str, code: str, **keys) -> list[dict]:
    prepared = chain.prepare(store, root, reading, {
        "table": table, "dataset": code, "policy": "0" * 64, "processing": "p" * 64, "consumer": "check", "batch_id": f"check-{code}",
        "as_of": "2026-10-16T00:00:00+00:00", **declared(table), **keys})
    return chain.records(store, root, prepared, code, files.source(NAME)["dataset_contracts"][code]["contract"])


def month(root: Path, published: str) -> tuple[list[dict], list[dict]]:
    """One monthly file's custodian and filing assertions, through the real chain."""
    store = Artifacts()
    root.mkdir(parents=True, exist_ok=True)
    tag = published[:7].replace("-", "")
    base, rows = MONTHS[published]
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as z:
        z.writestr(f"IA_ADV_Base_A_{tag}.csv", csv_text(BASE, base))
        z.writestr(f"IA_Schedule_D_5K3_{tag}.csv", csv_text(CUSTODY, rows))
        z.writestr(f"IA_1D3_CIK_{tag}.csv", csv_text(["FilingID", "CIK"], []))
        # Schedule D 7.A: May's filing names one related person by CIK, as filed (no leading zeros).
        z.writestr(f"IA_Schedule_D_7A_CIK_{tag}.csv", csv_text(["FilingID", "ReferenceID", "CIK"],
                                                                RELATED.get(published, [])))
        z.writestr(f"ERA_ADV_Base_{tag}.csv", csv_text(BASE, []))
        z.writestr(f"ERA_1D3_CIK_{tag}.csv", csv_text(["FilingID", "CIK"], []))
        z.writestr(f"ERA_Schedule_D_7A_CIK_{tag}.csv", csv_text(["FilingID", "ReferenceID", "CIK"], []))
    raw = store.put_bytes((root / "capture.zip").as_uri(), body.getvalue())
    filings = read(store, root / "filings", "adviser-filings-csv.yaml", raw, published)
    custody_rows = read(store, root / "custody", "custody-csv.yaml", raw, published)
    ciks = read(store, root / "ciks", "ciks-csv.yaml", raw, None)
    related = read(store, root / "related", "related-csv.yaml", raw, None)
    combined = chain.combine(store, root / "combine", FOLDER / "combine.yaml",
                             {"filings": filings, "custody": custody_rows, "ciks": ciks, "related": related,
                              "era_filings": read(store, root / "era-filings", "era-filings-csv.yaml", raw, published),
                              "era_ciks": read(store, root / "era-ciks", "era-ciks-csv.yaml", raw, None),
                              "era_related": read(store, root / "era-related", "era-related-csv.yaml", raw, None)})
    # Each month's file restates every custodian it names: its own publication, the
    # month (YYYYMM) its revision, so a later month is a later revision (ticket 129).
    custodians = prepare(store, root / "mdm-custodians", custody_rows, "custody", CUSTODIANS,
                         publication_key=f"iapd.adv:{tag}", revision=tag)
    advisers = prepare(store, root / "mdm-filings", combined, "filings", FILINGS)
    return custodians, advisers


def test_an_adviser_links_to_its_custodians_across_months(database, tmp_path):
    may_custodians, may_filings = month(tmp_path / "may", MAY)
    june_custodians, june_filings = month(tmp_path / "june", JUNE)
    (may_filing,) = may_filings
    # The custodian alone keys its record (ticket 129, "Fix 5"): the month is the publication's.
    custodian_subjects = {subject_key(CUSTODIANS, f"{p}{v}") for p, v in
                          (("bd:", BD), ("lei:", LEI), ("name:", "EXAMPLE TRUST CO"))}
    assert {l["target_subject"] for l in may_filing["relationships"] if l["type"] == "CUSTODIAN"} == custodian_subjects
    assert {subject_key(CUSTODIANS, r["provenance"]["record_key"]) for r in may_custodians} == custodian_subjects
    assert len(may_custodians) == 3  # the BD custodian's two rows are one record
    # June restates the same custodians as new publications of the same records, not new ones.
    june_keys = {r["provenance"]["record_key"] for r in june_custodians}
    assert june_keys <= {r["provenance"]["record_key"] for r in may_custodians}
    for records in (may_custodians, may_filings, june_custodians, june_filings):
        masters.seed(database.application, records)
    links = masters.links(database.application, of_type="CUSTODIAN")
    named = {name: entity for entity, name in masters.names(database.application).items()}
    assert len(links) == 3  # BD, LEI and the custodian named only by name, whose legal form makes its Company (2026-11-09)
    by_target = {l["target_id"]: l for l in links}
    bd_link, lei_link = by_target[named["EXAMPLE CLEARING LLC"]], by_target[named["EXAMPLE BANK NA"]]
    assert named["EXAMPLE TRUST CO"] in by_target  # named only by name, it still links once its Company exists
    assert {l["source_id"] for l in links} == {named["EXAMPLE ADVISERS LLC"]}
    assert [(p["valid_from"], p["valid_from_basis"]) for p in bd_link["periods"]] == [(MAY, "observed")]
    assert bd_link["last_seen"] == JUNE
    assert [(p["valid_from"], p["valid_from_basis"]) for p in lei_link["periods"]] == [(MAY, "observed")]
    assert lei_link["last_seen"] == MAY


def test_a_related_person_named_by_cik_links_to_secs_company_record(tmp_path):
    """Schedule D 7.A (operator, 2026-11-08: "RELATED_PERSON (Recommended)"): each CIK the filing names
    links its adviser to SEC's Company record of that CIK, the record key zero-filled to ten digits."""
    _, (may_filing,) = month(tmp_path / "may", MAY)
    related = [l for l in may_filing["relationships"] if l["type"] == "RELATED_PERSON"]
    assert [l["target_subject"] for l in related] == [subject_key("sec.company.v1", "0000900002")]
    _, (june_filing,) = month(tmp_path / "june", JUNE)
    assert not [l for l in june_filing["relationships"] if l["type"] == "RELATED_PERSON"]  # June names none


def test_a_custodian_named_only_by_name_carries_its_name_keys(tmp_path):
    """Name only: the name id for every name, the legal-form key only for a name that ends in a legal form,
    the name-and-place key for a name with a place (operator, 2026-11-09: the strict list, "Name plus place")."""
    custodians, _ = month(tmp_path / "july", JULY)
    by_name = {r["fields"]["name"]["value"]: r["cross_references"] for r in custodians}
    assert set(by_name) == {"EXAMPLE HOLDINGS INC", "EXAMPLE CAPITAL", "EXAMPLE FUND N.A."}
    assert all("name_id" in refs and "name_place_id" in refs for refs in by_name.values())
    assert "name_form_id" in by_name["EXAMPLE HOLDINGS INC"] and "name_form_id" in by_name["EXAMPLE FUND N.A."]
    assert "name_form_id" not in by_name["EXAMPLE CAPITAL"]  # no legal form: the name alone does not make a Company
    assert by_name["EXAMPLE HOLDINGS INC"]["name_form_id"] == by_name["EXAMPLE HOLDINGS INC"]["name_id"]


def test_a_name_with_no_legal_form_is_one_custodian_per_place_and_one_with_a_legal_form_is_one_whatever_the_place(tmp_path):
    """Operator, 2026-11-09: "Name plus place". Two bare-name custodians in two cities are two records, so two
    links; a legal-form name in two cities is one."""
    custodians, (filing_record,) = month(tmp_path / "august", AUGUST)
    keys = {r["provenance"]["record_key"] for r in custodians}
    assert keys == {"name:EXAMPLE CAPITAL|EXAMPLE CITY|NY|UNITED STATES", "name:EXAMPLE CAPITAL|OTHER CITY|NY|UNITED STATES",
                    "name:EXAMPLE HOLDINGS INC"}
    targets = {l["target_subject"] for l in filing_record["relationships"] if l["type"] == "CUSTODIAN"}
    assert targets == {subject_key(CUSTODIANS, key) for key in keys}
