"""The destination-neutral inventory is made from the rules alone, versioned by the rules digest, and the catalog
plan reads it; invented data for the shape, the real rules for the equality."""
from bezalel.rules import catalog, files, inventory
from tests.contracts.test_certified_entry import ENTRY, project, spec


def rules_for(tmp_path, **options):
    """The rules folder of an invented source, and its source document as read (a target's steps need not run here)."""
    body, folder, rules = project(tmp_path, **options)
    body = {**body, "acquisition": {"feeds": {"daily": {"family": "visits"}}}}
    (folder / "source.yaml").write_text(files.dumps(body))
    (rules / "merge").mkdir(exist_ok=True)
    (rules / "merge" / "policy.yaml").write_text("version: invented\n")
    return rules, {folder / "source.yaml": body}


def test_a_source_becomes_a_dataset_with_its_parts_and_the_inventory_is_versioned_by_the_rules_digest(tmp_path):
    rules, bodies = rules_for(tmp_path)

    found = inventory.build(rules, bodies)

    assert found["version"] == inventory.rules_digest(rules)
    dataset, = found["datasets"]
    assert (dataset["key"], dataset["owner"], dataset["certified"]) == ("visits", "data-engineering-team", ENTRY)
    assert dataset["exposure"] == {"layer": "silver", "within_ceiling": True}
    table, = dataset["tables"]
    assert (table["name"], table["description"], table["landed_by"]) == ("visit_row", "One visit.", ["silver"])
    assert [(c["name"], c["definition"], c["sensitivity"]) for c in table["columns"]] == [
        ("visit_id", "The visit.", "none"), ("share", "A share.", "none")]
    assert table["quality_rules"] == [{"id": "share_not_negative", "kind": "at_least", "failure_action": "flag",
                                       "why": "A share is never below nothing.", "case": "visit_row.share_not_negative",
                                       "column": "share"}]


def test_a_new_source_enters_by_adding_its_files_and_the_version_changes(tmp_path):
    rules, bodies = rules_for(tmp_path)
    before = inventory.build(rules, bodies)
    other = rules.parent / "sources" / "labs"
    other.mkdir(parents=True)
    (other / "source.yaml").write_text(files.dumps({"source": "labs"}))

    after = inventory.build(rules, {**bodies, other / "source.yaml": {"source": "labs"}})

    assert [d["key"] for d in after["datasets"]] == ["labs", "visits"]
    assert after["version"] != before["version"]
    assert next(d for d in after["datasets"] if d["key"] == "labs")["owner"] is None


def test_the_catalog_plan_publishes_the_owner_and_the_certified_tables_the_inventory_holds(tmp_path):
    rules, bodies = rules_for(tmp_path, landed=False)
    found = inventory.build(rules, bodies)
    plan = catalog.plan(rules)

    owned = {s["name"] for s in plan["schemas"] if s.get("owner")}
    assert owned == {d["key"] for d in found["datasets"] if d["owner"]}
    assert plan["certified_tables"] == sorted(t for d in found["datasets"] if d["certified"] for t in d["certified"]["tables"])


def test_every_silver_rule_the_inventory_holds_is_a_case_the_catalog_publishes_and_the_reverse_on_the_real_rules():
    found = inventory.build()
    plan = catalog.plan()

    held = {rule["case"] for dataset in found["datasets"] for table in dataset["tables"] for rule in table["quality_rules"]}
    silver = {case["name"] for case in plan["quality_cases"]
              if case["entityLink"].startswith("<#E::table::edgartools-rules.silver.")}
    assert held and held == silver
    assert {d["key"] for d in found["datasets"]} - {inventory.CORE} == {s["name"] for s in plan["schemas"]
                                                               if s["database"] == "edgartools-rules.sources"}
    assert all(d["owner"] == "data-engineering-team" for d in found["datasets"])


def test_a_table_a_data_product_names_carries_that_products_domain_and_the_catalog_publishes_it():
    held = inventory.build()
    plan = catalog.plan()
    published = {item["table"]: set(item["domains"]) for item in plan["memberships"]}

    configured = {(d["key"], t["name"]): t["domains"] for d in held["datasets"] for t in d["tables"] if t["domains"]}

    assert configured
    for (source, table), domains in configured.items():
        assert set(domains) <= published[f"{catalog.fqn(catalog.SERVICE, catalog.SILVER, source)}.{table}"]


def test_a_source_added_to_the_rules_folder_is_found_on_disk_with_no_code_change(tmp_path):
    rules, _ = rules_for(tmp_path, landed=False)
    before = inventory.build(rules)
    labs = rules.parent / "sources" / "labs"
    labs.mkdir()
    (labs / "source.yaml").write_text(files.dumps({"source": "labs", "owner": "data-engineering-team"}))

    after = inventory.build(rules)

    assert [d["key"] for d in before["datasets"]] == ["visits"]
    assert [(d["key"], d["owner"]) for d in after["datasets"]] == [("labs", "data-engineering-team"), ("visits", "data-engineering-team")]
    assert after["version"] != before["version"]


def test_every_mastered_kind_is_in_the_inventory_with_its_identifier_limits_and_no_catalog_case_for_them():
    held = inventory.build()
    plan = catalog.plan()

    masters = {m["kind"]: m for m in held["masters"]}
    assert set(masters) == {t["name"] for t in plan["tables"] if t["databaseSchema"] == "edgartools-rules.mdm.master_records"}
    assert all(m["exposure"] == {"layer": "mdm", "within_ceiling": True} for m in masters.values())
    company = masters["company"]
    assert {"sec.company", "gleif"} <= {dataset["dataset"] for dataset in company["fed_by"]}
    cik = next(i for i in company["identifiers"] if i["name"] == "cik")
    assert cik["claim"] == {"forward": 1, "reverse": 1}  # the limit is stated; the merge enforces it and no result exists for it
    on_masters = [c["name"] for c in plan["quality_cases"] if c["entityLink"].startswith("<#E::table::edgartools-rules.mdm.")]
    assert on_masters == []


CORE = {"pending_recalculation", "master_binding", "relationship", "relationship_evidence", "relationship_path", "held_back_identifier"}


def test_the_core_silver_tables_the_exposure_ceiling_names_are_a_dataset_and_in_the_catalog():
    plan = catalog.plan()
    held = inventory.build()

    shown = {t["name"] for t in plan["tables"] if t["databaseSchema"] == "edgartools-rules.silver.core"}
    assert shown == CORE
    assert any(s["name"] == inventory.CORE and s["database"] == "edgartools-rules.silver" for s in plan["schemas"])
    core = next(d for d in held["datasets"] if d["key"] == inventory.CORE)
    assert {t["name"] for t in core["tables"]} == CORE
    assert core["owner"] == "data-engineering-team"
    assert {c["name"] for c in plan["quality_cases"]} >= {rule["case"] for t in core["tables"] for rule in t["quality_rules"]}


def test_the_core_dataset_has_no_owner_when_its_owner_file_is_absent(tmp_path):
    import shutil

    rules = tmp_path / "rules"
    shutil.copytree(files.ROOT / "silver", rules / "silver")
    (rules / "silver" / "owner.yaml").unlink()
    (rules / "merge").mkdir()
    (rules / "merge" / "policy.yaml").write_text("version: invented\n")
    (tmp_path / "sources").mkdir()
    (rules.parent / "destination").mkdir()
    shutil.copy(files.ROOT.parent / "destination" / "authorised_data_sharing.yaml", rules.parent / "destination")

    core = next(d for d in inventory.build(rules, {})["datasets"] if d["key"] == inventory.CORE)

    assert core["owner"] is None and {t["name"] for t in core["tables"]} == CORE
    assert core["exposure"] == {"layer": "silver", "within_ceiling": True}


def test_a_silver_spec_the_rules_refuse_stops_the_inventory_and_is_not_left_out(tmp_path):
    import shutil

    import pytest

    rules = tmp_path / "rules"
    shutil.copytree(files.ROOT / "silver", rules / "silver")
    (rules / "silver" / "silver-held-back-identifier.yaml").write_text("table: held_back_identifier\n")
    (rules / "merge").mkdir()
    (rules / "merge" / "policy.yaml").write_text("version: invented\n")
    (tmp_path / "sources").mkdir()

    with pytest.raises(Exception):
        inventory.build(rules, {})


def test_a_source_cannot_take_the_name_of_the_core_dataset(tmp_path):
    import pytest

    rules, bodies = rules_for(tmp_path)
    with pytest.raises(ValueError, match="core"):
        inventory.build(rules, {rules.parent / "sources" / inventory.CORE / "source.yaml": {"source": "core"}})
