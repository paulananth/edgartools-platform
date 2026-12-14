"""A dataset's owner is a team named in its rules file, published and read back as the catalog owner; invented data only."""
import pytest

from bezalel.mdm import changed_files
from bezalel.rules import catalog, files
from tests.contracts.test_catalog_publication import CatalogServer


class StickyOwners(CatalogServer):
    """The server as OpenMetadata answers it: a PUT with no owners keeps the owners a schema holds, and only a PATCH
    that removes one clears it."""

    def __call__(self, method, path, body=None, params=None):
        if method == "PUT" and path == "/databaseSchemas" and not body.get("owners"):
            held = self.entities.get((path, f"{body['database']}.{body['name']}"), {}).get("owners")
            body = {**body, "owners": held or []}
        if method == "PATCH" and path.startswith("/databaseSchemas/"):
            key = next(key for key, row in self.entities.items() if key[0] == "/databaseSchemas" and row["id"] == path.split("/")[-1])
            for operation in body:
                assert operation["op"] == "remove" and operation["path"].startswith("/owners/")
                self.entities[key]["owners"].pop(int(operation["path"].split("/")[-1]))
            return self.entities[key]
        return super().__call__(method, path, body, params)


def source_folder(tmp_path, name, **entries):
    folder = tmp_path / "sources" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "source.yaml").write_text(files.dumps({
        "source": name, **entries,
        "dataset_contracts": {"visit": {"contract": {"record_key": "one visit", "adapter": {"record_key": ["visit_id"]}}}}}))
    return folder


def rules_root(tmp_path):
    rules = tmp_path / "rules"
    (rules / "merge").mkdir(parents=True, exist_ok=True)
    (rules / "merge" / "policy.yaml").write_text("version: invented\n")
    return rules


@pytest.mark.parametrize("owner", ["", "Jane Doe", "ada@example.org", "two words", "-lead", "Team", 7, ["a"]])
def test_an_owner_that_is_not_a_team_name_is_refused(tmp_path, owner):
    source_folder(tmp_path, "visits", owner=owner)
    answer = files.check(["visits"], root=rules_root(tmp_path))  # what `rules check` runs
    assert answer["source:visits"] != "ok" and "owner" in answer["source:visits"]


def test_a_dataset_without_an_owner_entry_is_accepted_and_stays_unassigned(tmp_path):
    folder = source_folder(tmp_path, "visits")
    assert "owner" not in files.load_source(folder / "source.yaml")
    plan = catalog.plan(rules_root(tmp_path))
    assert plan["teams"] == []
    assert [schema["owner"] for schema in plan["schemas"] if "owner" in schema] == [None]


def test_the_owner_team_is_created_and_owns_the_dataset_schema_and_is_read_back(tmp_path):
    source_folder(tmp_path, "visits", owner="finance-data-stewards")
    source_folder(tmp_path, "labs")
    plan = catalog.plan(rules_root(tmp_path))
    server = CatalogServer()

    catalog.publish(plan, server)

    team = server.entities["/teams", "finance-data-stewards"]
    assert team["displayName"] == "Finance Data Stewards"
    owned = server.entities["/databaseSchemas", "edgartools-rules.sources.visits"]
    assert owned["owners"] == [{"id": team["id"], "type": "team"}]
    assert server.entities["/databaseSchemas", "edgartools-rules.sources.labs"]["owners"] == []
    assert catalog.verify(plan, server)["ok"]

    server.entities["/databaseSchemas", "edgartools-rules.sources.visits"]["owners"] = []
    assert any("owner" in line for line in catalog.verify(plan, server)["differences"])


def test_the_ingestion_bot_is_never_shown_as_a_business_owner(tmp_path):
    source_folder(tmp_path, "visits")
    plan = catalog.plan(rules_root(tmp_path))
    server = CatalogServer()
    catalog.publish(plan, server)
    server.entities["/databaseSchemas", "edgartools-rules.sources.visits"]["owners"] = [
        {"id": "x", "type": "bot", "name": "ingestion-bot"}]

    assert any("ingestion-bot" in line for line in catalog.verify(plan, server)["differences"])


def test_changing_the_owner_processes_no_file_again(tmp_path, monkeypatch):
    folder = source_folder(tmp_path, "visits", owner="finance-data-stewards")
    monkeypatch.setattr(files, "sources_root", lambda root=None: tmp_path / "sources")
    before = changed_files.source_rules("visits")
    (folder / "source.yaml").write_text(files.dumps({**files.load_source(folder / "source.yaml", steps=False),
                                                     "owner": "another-team"}))
    assert changed_files.source_rules("visits") == before


def test_an_owner_removed_from_the_rules_is_removed_from_the_catalog(tmp_path):
    source_folder(tmp_path, "visits", owner="finance-data-stewards")
    server = StickyOwners()
    catalog.publish(catalog.plan(rules_root(tmp_path)), server)

    source_folder(tmp_path, "visits")
    plan = catalog.plan(rules_root(tmp_path))
    assert not catalog.verify(plan, server)["ok"]  # the server still holds the owner the rules no longer name
    catalog.publish(plan, server)

    assert server.entities["/databaseSchemas", "edgartools-rules.sources.visits"]["owners"] == []
    assert catalog.verify(plan, server)["ok"]


def test_the_ingestion_bot_is_never_shown_as_the_owner_of_a_table(tmp_path):
    source_folder(tmp_path, "visits")
    plan = catalog.plan(rules_root(tmp_path))
    server = CatalogServer()
    catalog.publish(plan, server)
    table = next(row for key, row in server.entities.items() if key[0] == "/tables")
    table["owners"] = [{"id": "x", "type": "bot", "name": "ingestion-bot"}]

    assert any("ingestion-bot" in line for line in catalog.verify(plan, server)["differences"])
