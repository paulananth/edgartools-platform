"""The catalog names the pipeline control and metadata database and its three schemas; the journal's own tables are plumbing and stay out."""

from bezalel.rules import catalog, files


def plan():
    return catalog.plan(files.INSTALL / "rules")


def test_the_control_database_is_named_with_its_three_schemas():
    found = plan()
    database = next(item for item in found["databases"] if item["name"] == "control")
    assert database["displayName"] == "Pipeline Control and Metadata Database"
    held = {schema["name"] for schema in found["schemas"] if schema["database"] == f"{database['service']}.control"}
    assert held == {"rules", "bookkeeping", "change_journal"}


def test_the_journal_has_no_table_in_the_catalog():
    found = plan()
    assert found["tables"]
    assert "processed_files" not in {table["name"] for table in found["tables"]}
    assert not [table for table in found["tables"] if ".control." in table["databaseSchema"] + "."]
