"""The AutoOntology reader can read the exposure list's tables, with or without a DQ Check, and no other; invented data only."""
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
                   "mdm": {"connection": "MDM_DATABASE_URL", "source_schema": "mdm"},
                   "rdm": {"connection": "RDM_DATABASE_URL", "source_schema": "rdm"}},
        "tables": [{"layer": "silver", "table": t, "requirement": f"sources/silver-{t}.yaml", "scope": "history", "grain": "one row"}
                   for t in (tested, bare)] + [{"layer": "mdm", "table": "invented_master", "requirement": "sources", "scope": "current",
                                                "grain": "one row"}]}))
    return path


def test_the_reader_is_granted_every_listed_table_with_or_without_a_dq_check(tmp_path):
    path = exposure(tmp_path, "tested_visit", "bare_visit")

    assert readers.exposed(path, "silver") == ("silver", ["bare_visit", "tested_visit"])
    assert readers.exposed(path, "mdm") == ("mdm", ["invented_master"])


def test_a_store_with_no_listed_table_gets_no_reader(tmp_path, monkeypatch):
    path = exposure(tmp_path, "tested_visit", "bare_visit")

    class NoRole:  # a database whose reader role does not exist: nothing to revoke
        def __enter__(self): return self
        def __exit__(self, *error): return False
        def cursor(self): return self
        def execute(self, *query): pass
        def fetchone(self): return None

    monkeypatch.setattr(readers, "owner_url", lambda owner, store: "postgresql://owner@localhost/invented")
    monkeypatch.setattr(readers.psycopg, "connect", lambda *args, **kwargs: NoRole())

    assert readers.exposed(path, "rdm") == ("rdm", [])
    assert readers.provision({"variable": "RDM_DATABASE_URL", "role": "invented_reader", "store": "rdm"}, {}, tmp_path / "reader.env",
                             path) == (None, {"skipped": "no table of this store is on the exposure list and Certified", "revoked": []})


def test_the_reader_is_granted_the_certified_tested_tables_only(tmp_path):
    path = exposure(tmp_path, "tested_visit", "bare_visit")

    assert readers.exposed(path, "silver", certified={"tested_visit"}) == ("silver", ["tested_visit"])
    assert readers.exposed(path, "silver", certified={"bare_visit"}) == ("silver", ["bare_visit"])  # certified, no DQ Check needed
    assert readers.exposed(path, "silver", certified=set()) == ("silver", [])  # certification withdrawn


def test_the_certified_tables_are_those_a_sources_entry_signs_off_inside_the_ceiling(tmp_path):
    from tests.contracts.test_inventory import rules_for

    rules, bodies = rules_for(tmp_path)

    assert readers.certified_tables(rules, bodies) == {"visit_row"}
