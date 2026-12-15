"""The AutoOntology reader can read only the tables that state a DQ Check; invented data only."""
import importlib.util
from pathlib import Path

import yaml

SCRIPT = Path(__file__).parents[2] / "skills/auto-ontology/scripts/catalog-readers.py"
spec = importlib.util.spec_from_file_location("catalog_readers", SCRIPT)
readers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readers)


def exposure(tmp_path, tested, bare):
    (tmp_path / "sources").mkdir()
    for name, checks in ((tested, [{"id": "id_filled", "check": "identifier"}]), (bare, [])):
        (tmp_path / "sources" / f"silver-{name}.yaml").write_text(yaml.safe_dump({"table": name, "dq_checks": checks}))
    (tmp_path / "destination").mkdir()
    path = tmp_path / "destination" / "authorised_data_sharing.yaml"
    path.write_text(yaml.safe_dump({
        "layers": {"silver": {"connection": "SILVER_DATABASE_URL", "source_schema": "silver"},
                   "mdm": {"connection": "MDM_DATABASE_URL", "source_schema": "mdm"}},
        "tables": [{"layer": "silver", "table": t, "requirement": f"sources/silver-{t}.yaml", "scope": "history", "grain": "one row"}
                   for t in (tested, bare)] + [{"layer": "mdm", "table": "invented_master", "requirement": "sources", "scope": "current",
                                                "grain": "one row"}]}))
    return path


def test_the_reader_is_granted_the_tested_tables_only(tmp_path):
    path = exposure(tmp_path, "tested_visit", "bare_visit")

    assert readers.exposed(path, "silver") == ("silver", ["tested_visit"])


def test_a_store_with_no_tested_table_gets_no_reader(tmp_path):
    path = exposure(tmp_path, "tested_visit", "bare_visit")
    (tmp_path / "sources").mkdir(exist_ok=True)

    assert readers.exposed(path, "mdm") == ("mdm", [])
    assert readers.provision({"variable": "MDM_DATABASE_URL", "role": "invented_reader", "store": "mdm"}, {}, tmp_path / "reader.env",
                             path) == (None, {"skipped": "no table of this store states a DQ Check"})
