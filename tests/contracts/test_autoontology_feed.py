"""The feed puts the inventory's definitions of the Certified tables into AutoOntology's model file; invented data only."""
import copy
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "skills/auto-ontology/scripts/catalog-feed.py"
spec = importlib.util.spec_from_file_location("catalog_feed", SCRIPT)
feed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feed)


def table(name, description, **columns):
    return {"name": name, "description": description,
            "columns": [{"name": n, "definition": d} for n, d in columns.items()]}


def dataset(certified, *tables, within_ceiling=True):
    return {"key": "invented", "certified": {"tables": certified} if certified is not None else None,
            "exposure": {"layer": "silver", "within_ceiling": within_ceiling}, "tables": list(tables)}


INVENTORY = [dataset(["visit"], table("visit", "One visit of a patient.", visit_id="The visit's number.", ward="Where the patient stayed."),
                     table("draft_visit", "Not signed off.", visit_id="A draft."))]


def model():
    """What AutoOntology's export gives for the schema `silver`: two imported tables, a term and a column attribute for each."""
    def columns(prefix):
        return [{"id": f"{prefix}-id", "name": "visit_id", "description": "generated"},
                {"id": f"{prefix}-ward", "name": "ward", "description": "generated"}]
    return {"data_layer": {"databases": [{"id": "db", "schemas": [{"id": "s", "name": "silver", "tables": [
                {"id": "t-visit", "name": "visit", "description": "generated", "columns": columns("c-visit")},
                {"id": "t-draft", "name": "draft_visit", "description": "generated", "columns": columns("c-draft")}]}]}]},
            "semantic_layer": {"terms": [
                {"id": "term-visit", "name": "Visit", "description": "generated", "represents": ["t-visit"],
                 "columns_attributes": [{"id": "a-1", "name": "visit id", "description": "generated", "column_id": "c-visit-id"}]},
                {"id": "term-draft", "name": "Draft", "description": "generated", "represents": ["t-draft"],
                 "columns_attributes": [{"id": "a-2", "name": "visit id", "description": "generated", "column_id": "c-draft-id"}]}]}}


def test_a_certified_tables_term_and_attributes_take_the_inventorys_definitions_and_no_other_term_changes():
    original = model()
    fed, _, report = feed.overlay(copy.deepcopy(original), INVENTORY, "silver")

    terms = {t["id"]: t for t in fed["semantic_layer"]["terms"]}
    assert terms["term-visit"]["description"] == "One visit of a patient."
    assert terms["term-visit"]["columns_attributes"][0]["description"] == "The visit's number."
    assert terms["term-draft"] == original["semantic_layer"]["terms"][1]  # an uncertified table's term is left as it is
    assert report["not_certified"] == ["draft_visit"]


def test_a_table_or_column_description_is_a_patch_because_an_import_leaves_it():
    fed, patches, _ = feed.overlay(model(), INVENTORY, "silver")

    assert patches == [{"node_id": "t-visit", "description": "One visit of a patient."},
                       {"node_id": "c-visit-id", "description": "The visit's number."},
                       {"node_id": "c-visit-ward", "description": "Where the patient stayed."}]
    assert fed["data_layer"] == model()["data_layer"]  # the document's tables and columns are as exported


def test_a_description_already_right_gives_no_patch_and_a_second_feed_changes_nothing():
    fed, patches, _ = feed.overlay(model(), INVENTORY, "silver")
    by_id = {patch["node_id"]: patch["description"] for patch in patches}
    for schema in fed["data_layer"]["databases"][0]["schemas"]:  # the stack applied the patches
        for each in schema["tables"]:
            each["description"] = by_id.get(each["id"], each["description"])
            for column in each["columns"]:
                column["description"] = by_id.get(column["id"], column["description"])

    again, more, _ = feed.overlay(copy.deepcopy(fed), INVENTORY, "silver")

    assert more == [] and again == fed


def test_each_gap_is_reported_a_certified_table_not_imported_and_a_column_the_inventory_lacks():
    inventory = [dataset(["visit", "missing_table"], table("visit", "One visit.", visit_id="The number."),
                         table("missing_table", "Not imported."))]
    _, _, report = feed.overlay(model(), inventory, "silver")

    assert report["not_imported"] == ["missing_table"]
    assert report["columns_without_definition"] == {"visit": ["ward"]}


def test_a_latest_view_takes_the_definitions_of_the_tables_it_shows():
    imported = model()
    shown = [{"id": "v-id", "name": "visit_id", "description": "generated"}, {"id": "v-slip", "name": "slip", "description": "generated"}]
    imported["data_layer"]["databases"][0]["schemas"].append(
        {"id": "s2", "name": "silver_shown", "tables": [{"id": "v", "name": "visit_latest", "description": "generated", "columns": shown}]})
    inventory = [dataset(["visit", "slip"], table("visit", "One visit.", visit_id="The visit's number."),
                         table("slip", "One slip.", visit_id="The slip's copy.", slip="The slip it came on."))]
    latest = {"silver.visit_latest": {"of": "silver.visit", "filed_in": "silver.slip"}}

    _, patches, _ = feed.overlay(imported, inventory, "silver", latest)

    said = {patch["node_id"]: patch["description"] for patch in patches}
    assert said["v-id"] == "The visit's number." and said["v-slip"] == "The slip it came on."
    assert "v" not in said  # the view keeps its own description: it is not the table


def test_only_tables_inside_the_ceiling_and_signed_off_are_fed():
    inventory = [dataset(["visit"], table("visit", "One visit."), within_ceiling=False), dataset(None, table("draft_visit", "Draft."))]
    _, patches, report = feed.overlay(model(), inventory, "silver")

    assert patches == [] and report["certified"] == []


def test_an_empty_definition_is_a_gap_never_a_patch_and_a_term_of_several_tables_is_reported():
    inventory = [dataset(["visit"], table("visit", None, visit_id=None, ward="Where the patient stayed."))]
    original = model()
    original["semantic_layer"]["terms"].append({"id": "term-both", "name": "Both", "description": "generated", "represents": ["t-visit", "t-draft"]})
    fed, patches, report = feed.overlay(original, INVENTORY[:0] + inventory, "silver")

    assert patches == [{"node_id": "c-visit-ward", "description": "Where the patient stayed."}]
    assert report["columns_without_definition"] == {"visit": ["visit_id"]}
    assert fed["semantic_layer"]["terms"][0]["description"] == "generated"
    assert report["terms_of_several_tables"] == ["Both"]


def test_a_column_with_more_values_than_the_query_writer_sees_is_reported_until_its_definition_names_them():
    held = model()
    ward = held["data_layer"]["databases"][0]["schemas"][0]["tables"][0]["columns"][1]
    ward["sample_values"] = ["a1", "a2", "a3", "a4", "a5", "a6"]
    named = [dataset(["visit"], table("visit", "One visit.", ward="Ward: a1, a2, a3, a4, a5, a6."))]
    unnamed = [dataset(["visit"], table("visit", "One visit.", ward="The ward."))]

    assert feed.overlay(copy.deepcopy(held), unnamed, "silver")[2]["values_not_in_definition"] == {"visit": ["ward"]}
    assert feed.overlay(copy.deepcopy(held), named, "silver")[2]["values_not_in_definition"] == {}


def test_a_value_inside_a_longer_word_of_the_definition_is_not_named():
    held = model()
    held["data_layer"]["databases"][0]["schemas"][0]["tables"][0]["columns"][1]["sample_values"] = ["a", "b", "c", "d", "e", "f"]
    inside = [dataset(["visit"], table("visit", "One visit.", ward="Ward: abcdef, b, c, d, e, f."))]

    assert feed.overlay(held, inside, "silver")[2]["values_not_in_definition"] == {"visit": ["ward"]}


def test_a_withheld_table_is_fed_through_its_view():
    model = {"data_layer": {"databases": [{"schemas": [
        {"name": "silver", "tables": []},
        {"name": "silver_shown", "tables": [{"id": "t-visit", "name": "visit", "description": "", "columns": [
            {"id": "c-ward", "name": "ward", "description": ""}]}]}]}]}, "semantic_layer": {"terms": []}}
    inventory = [{"name": "visits", "certified": {"tables": ["visit"]}, "exposure": {"within_ceiling": True},
                  "tables": [{"name": "visit", "description": "One visit.", "columns": [
                      {"name": "ward", "definition": "The ward."}, {"name": "badge", "definition": "The badge."}]}]}]

    _, patches, report = feed.overlay(model, inventory, "silver")

    assert patches == [{"node_id": "t-visit", "description": "One visit."}, {"node_id": "c-ward", "description": "The ward."}]
    assert report["not_imported"] == []
