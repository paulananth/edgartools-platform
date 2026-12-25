"""A fund series' LEI is kept for lookup and never joins (operator, 2026-12-24: "Series id only").

The fund reading through reduce.yaml, combine.yaml and the Dataset Contract. Invented values only.
"""

from __future__ import annotations

import zipfile

import pytest

from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.mdm import adapters
from bezalel.rules import files
from tests.support import source_chain as chain

LEIS = ["ZZZZ00INVENTED000156", "ZZZZ00INVENTED000253"]
ACCESSION, CIK = "0000000117-26-000001", "0000000118"
PUBLICATION = {"publication_key": "invented", "revision": 1, "artifact_sha256": "a" * 64, "member": "invented"}


@pytest.mark.parametrize("source, name_header, lei_header", [
    ("sec.nport.fund", "SERIES_NAME", "SERIES_LEI"),
    ("sec.ncen.fund", "FUND_NAME", "LEI"),
])
def test_a_fund_record_is_identified_by_its_series_id_alone(tmp_path, source, name_header, lei_header):
    folder = files.sources_root() / source
    store = Artifacts()
    header = ["ACCESSION_NUMBER", "FUND_ID", "SERIES_ID", name_header, lei_header]
    rows = [[ACCESSION, ACCESSION + "_1", "S000000117", "Invented Fund", LEIS[0]],
            [ACCESSION, ACCESSION + "_2", "S000000118", "Invented Other Fund", LEIS[1]]]
    with zipfile.ZipFile(tmp_path / "set.zip", "w") as archive:
        archive.writestr("FUND_REPORTED_INFO.tsv", "\n".join("\t".join(row) for row in [header, *rows]) + "\n")
    raw = store.put_bytes((tmp_path / "raw.zip").as_uri(), (tmp_path / "set.zip").read_bytes())
    entry = {"input": raw,
             "context": store.put(tmp_path.as_uri(), {"version": 1, "input": raw, "values": {}}),
             "lookups": store.put(tmp_path.as_uri(), {"version": 1, "input": raw, "sets": {
                 "filed": [[ACCESSION, "2026 06 05"]], "registrant": [[ACCESSION, CIK]]}})}
    body = {"source": source, **files.load(folder / "source.yaml")}
    filings = chain.read(store, tmp_path / "read", body, [entry], 3)
    series = chain.combine(store, tmp_path / "reduce", folder / "reduce.yaml", {"filings": filings})
    combined = chain.combine(store, tmp_path / "combine", folder / "combine.yaml",
                             {"series": series, "filings": filings})
    funds = [row for artifact in store.json(combined)["artifacts"] for row in artifact["tables"]["fund"]]
    code = f"{source}.v1"
    records = [adapters.normalize(row, source_code=code, publication=PUBLICATION, policy=files.policy(),
                                  contract=files.source(source)["dataset_contracts"][code]["contract"])
               for row in funds]
    assert sorted((r["identifiers"] for r in records), key=str) == [
        {"sec_series_id": "S000000117"}, {"sec_series_id": "S000000118"}]
    assert [r["cross_references"][f"{source.split('.')[1]}_series_lei"] for r in records] == LEIS
