"""A fund share class is named by its fund and its class (operator, 2026-12-24: "Fund name + class").

Both as filed, "fund/class"; a class name that already holds the fund's name stands alone; with no fund
name there is no name. Invented values only.
"""

from __future__ import annotations

import json
import zipfile

import pytest

from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.mdm import adapters
from bezalel.rules import files
from bezalel.rules.source_engine import SourceEngine, SourceRejected
from tests.support import source_chain as chain

CODE, FUND = "sec.ncen.class.v1", "0000000117_1"
PUBLICATION = {"publication_key": "invented", "revision": 1, "artifact_sha256": "a" * 64, "member": "invented"}


@pytest.mark.parametrize("class_name, fund_name, expected", [
    ("Class A", "Invented Fund", "Invented Fund/Class A"),
    ("Invented Fund Class A", "Invented Fund", "Invented Fund Class A"),
    ("INVENTED FUND - ADMIRAL", "Invented Fund", "INVENTED FUND - ADMIRAL"),
    ("Invented Fund", "Invented Fund", "Invented Fund"),
    ("Class A", None, None),
    ("", "Invented Fund", None),
])
def test_a_share_class_is_named_by_its_fund_and_class(tmp_path, class_name, fund_name, expected):
    """Operator, 2026-12-24: "Fund name + class"; a class name that holds the fund's name stands alone."""
    folder = files.sources_root() / "sec.ncen.class"
    store = Artifacts()
    with zipfile.ZipFile(tmp_path / "set.zip", "w") as archive:
        archive.writestr("SHARES_OUTSTANDING.tsv",
                         f"FUND_ID\tCLASS_ID\tCLASS_NAME\tTICKER\n{FUND}\tC000000117\t{class_name}\t\n")
    raw = store.put_bytes((tmp_path / "raw.zip").as_uri(), (tmp_path / "set.zip").read_bytes())
    entry = {"input": raw,
             "context": store.put(tmp_path.as_uri(), {"version": 1, "input": raw, "values": {}}),
             "lookups": store.put(tmp_path.as_uri(), {"version": 1, "input": raw, "sets": {
                 "filed": [[FUND, "2026-01-02T00:00:00+00:00"]], "series": [],
                 "fund_names": [[FUND, fund_name]] if fund_name else []}})}
    body = {"source": "sec.ncen.class", **files.load(folder / "source.yaml")}
    classes = chain.read(store, tmp_path / "read", body, [entry], 3)
    combined = chain.combine(store, tmp_path / "combine", folder / "combine.yaml", {"classes": classes})
    row, = [r for artifact in store.json(combined)["artifacts"] for r in artifact["tables"]["share_class"]]
    record = adapters.normalize(row, source_code=CODE, publication=PUBLICATION, policy=files.policy(),
                                contract=files.source("sec.ncen.class")["dataset_contracts"][CODE]["contract"])
    assert record["fields"].get("name", {}).get("value") == expected


def test_contains_compares_texts_alone():
    """A list is not a text: the reading is refused, never read as false."""
    read = {"format": "json", "limits": {"max_bytes": 1024, "max_records": 1}, "tables": {"row": {
        "each": ".", "columns": {"held": {"contains": {"left": {"value": {"path": "names"}},
                                                        "right": {"const": {"value": "a"}}}}}}}}
    with pytest.raises(SourceRejected, match="value_type|contains compares two texts"):
        SourceEngine({"read": read}).read(json.dumps({"names": ["a"]}).encode())
