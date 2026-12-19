"""The verifier confirms a catalog only when it holds the stores' tables and each of them and their columns is embedded;
invented names only."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "skills/auto-ontology/scripts/catalog-auto-verify.py"
spec = importlib.util.spec_from_file_location("catalog_auto_verify", SCRIPT)
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)

STORES = ["clinic"]
# The database as the reader reads it: two store tables, and an extension's own view readable by every login.
READABLE = {("clinic", "visit"): (3, False), ("clinic", "ward"): (2, False), ("lake", "files"): (4, True)}
# The catalog: each store table's id and its columns' ids; a relation outside the stores is listed by name only.
CATALOG = {("clinic", "visit"): ("t1", ["c1", "c2", "c3"]), ("clinic", "ward"): ("t2", ["c4", "c5"]), ("lake", "files"): None}
EMBEDDED = {"t1", "c1", "c2", "c3", "t2", "c4", "c5"}


def test_a_complete_catalog_is_confirmed_and_the_extension_view_reported_outside():
    result = verify.judge(STORES, CATALOG, READABLE, EMBEDDED)
    assert (result["confirmed"], result["tables"], result["columns"], result["embedded"], result["outside_the_stores"]) == (
        True, 2, 5, 7, 1)


def test_a_store_column_without_an_embedding_fails_though_another_embedding_stands_beside_it():
    result = verify.judge(STORES, CATALOG, READABLE, EMBEDDED - {"c5"} | {"stale"})
    assert (result["confirmed"], result["not_embedded"]) == (False, 1)


def test_a_catalog_relation_outside_the_stores_that_is_no_extensions_fails():
    catalog = {**CATALOG, ("scratch", "old_visit"): None}
    result = verify.judge(STORES, catalog, {**READABLE, ("scratch", "old_visit"): (3, False)}, EMBEDDED)
    assert (result["confirmed"], result["not_an_extension"]) == (False, 1)


def test_a_catalog_relation_outside_the_stores_the_database_no_longer_holds_fails():
    result = verify.judge(STORES, {**CATALOG, ("lake", "gone"): None}, READABLE, EMBEDDED)
    assert (result["confirmed"], result["not_an_extension"]) == (False, 1)


APPROVED = ["postgresql://reader@db.invalid/clinic"]


def test_a_container_running_without_the_approved_connections_is_named():
    running = {"auto-ontology": APPROVED[0], "auto-ontology-ingestion-service": ""}
    assert verify.unconnected(running, APPROVED) == ["auto-ontology-ingestion-service"]


def test_containers_running_the_approved_connections_name_none():
    running = {"auto-ontology": APPROVED[0], "auto-ontology-ingestion-service": APPROVED[0]}
    assert verify.unconnected(running, APPROVED) == []


def test_a_container_that_does_not_answer_is_named_not_waited_on(monkeypatch):
    def stalls(*args, **kwargs):
        raise verify.subprocess.TimeoutExpired(args[0], kwargs["timeout"])
    monkeypatch.setattr(verify.subprocess, "run", stalls)
    assert verify.unconnected(verify.running_connections(), APPROVED) == list(verify.CONTAINERS)


def test_a_store_table_the_catalog_holds_in_place_of_anothers_fails_although_the_totals_agree():
    catalog = {("clinic", "visit"): ("t1", ["c1", "c2", "c3"]), ("clinic", "stale_ward"): ("t2", ["c4", "c5"]), ("lake", "files"): None}
    assert verify.judge(STORES, catalog, READABLE, EMBEDDED)["confirmed"] is False
