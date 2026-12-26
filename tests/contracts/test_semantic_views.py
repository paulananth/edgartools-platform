"""The semantic views put into AutoOntology: only a key and a join the data bears out, and each view complete."""
import importlib.util
import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path

import jsonschema
import pytest
import yaml
import sqlalchemy as sa

from bezalel.rules import files, inventory

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("semantic_views", ROOT / "skills/semantic-views/scripts/semantic_views.py")
views = importlib.util.module_from_spec(spec)
spec.loader.exec_module(views)


@pytest.fixture
def store(tmp_path):
    """Invented visits (key: visit, row) and beds whose `row` is the bed's own line."""
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'store.db'}")

    def holding(parents, children):
        with engine.begin() as made:
            made.exec_driver_sql('CREATE TABLE visit (visit TEXT, "row" BIGINT, PRIMARY KEY (visit, "row"))')
            made.exec_driver_sql('CREATE TABLE bed (visit TEXT, "row" BIGINT)')
            for table, rows in (("visit", parents), ("bed", children)):
                for row in rows:
                    made.exec_driver_sql(f"INSERT INTO {table} VALUES (?, ?)", row)
        return views.measure(engine, (None, "bed"), (None, "visit"), ["visit", "row"])
    return holding


def test_a_join_uses_the_column_the_rows_find_and_not_the_childs_own_line_number(store):
    column, why, rows, found = store([("a", 1), ("b", 2), ("c", 3)], [("a", 1), ("a", 7), ("b", 8), ("c", 9)])
    assert (column, why, rows, found) == ("visit", None, 4, 4)


def test_a_join_to_a_column_that_repeats_in_the_parent_is_refused(store):
    column, why, _, _ = store([("a", 1), ("a", 2)], [("a", 5), ("a", 6)])
    assert column is None and "unique" in why


def test_line_numbers_that_match_by_chance_are_no_join(store):
    parents = [("a", 1), ("a", 2), ("b", 3)]  # `row` is unique and found by every child, under another visit
    assert store(parents, [("b", 1), ("b", 2), ("a", 3)])[0] is None


def test_a_child_without_the_parents_leading_column_has_nothing_to_join_on():
    def table(name, key, *columns, parent=None):
        return {"name": name, "key": key, "parent": parent, "columns": [{"name": each} for each in columns]}
    inventory = [{"tables": [table("visit", ["visit", "row"], "visit", "row"), table("bed", ["visit", "row"], "visit", "row", parent="visit"),
                             table("note", ["row"], "row", parent="visit")]}]
    assert views.declared_joins(inventory, []) == [("bed", "visit", ["visit", "row"]), ("note", "visit", [])]


def test_a_join_most_rows_do_not_find_is_refused_with_its_count(store):
    assert store([("a", 1)], [("a", 1)] + [("z", 9)] * 4) == (None, "no part of the parent's key is unique and found", 5, 1)


def test_a_join_of_several_columns_is_refused(store):
    both = [("a", 1), ("a", 2), ("b", 1), ("b", 2)]
    assert store(both, both) == (None, "the join needs several columns, and AutoOntology's link holds one", 4, 4)


def test_an_empty_child_proves_no_join(store):
    assert store([("a", 1)], [])[:2] == (None, "the child holds no row")


def test_a_composite_key_is_read_from_the_store_in_its_order(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'keys.db'}")
    with engine.begin() as made:
        made.exec_driver_sql("CREATE TABLE stay (ward TEXT, night BIGINT, note TEXT, PRIMARY KEY (night, ward))")
        made.exec_driver_sql("CREATE TABLE loose (note TEXT)")
    assert views.keys(engine, [None]) == {(None, "stay"): ["night", "ward"]}


TABLES = {("silver", "visit"): ("t-visit", ["visit"]), ("silver", "bed"): ("t-bed", [])}
COLUMNS = {("silver", "visit", "visit"): ("c-visit", "a-visit"), ("silver", "bed", "visit"): ("c-bed", "a-bed")}


def test_only_the_missing_key_and_link_are_written():
    key = {("silver", "visit"): ["visit"], ("silver", "bed"): ["visit", "row"], ("silver", "not_imported"): ["x"]}
    join = [(("silver", "bed"), ("silver", "visit"), "visit")]
    assert views.lacking((TABLES, COLUMNS, set()), key, join) == ([("t-bed", ["visit", "row"])], [("c-bed", "a-visit")], [])
    assert views.lacking((TABLES, COLUMNS, {("c-bed", "a-visit")}), key, join)[1] == []


def test_a_join_to_a_column_no_attribute_stands_for_is_named():
    columns = COLUMNS | {("silver", "visit", "visit"): ("c-visit", None)}
    assert views.lacking((TABLES, columns, set()), {}, [(("silver", "bed"), ("silver", "visit"), "visit")]) == ([], [], ["bed.visit to visit"])


DECLARED = {"ward_stays": {"description": "Stays.", "instructions": "Filter one night.", "question": "Which wards are full?",
                           "sql": "SELECT 1 FROM silver.bed b JOIN silver.visit v ON v.visit = b.visit",
                           "metrics": {"beds": {"description": "Beds.", "sql": "SELECT COUNT(*) FROM silver.bed"}}}}


OSSIE = """
version: 0.3.0.dev0
name: wards
ai_context: {instructions: Count a bed once.}
datasets:
- name: bed
  source: {kind: table, identifier: [silver, bed]}
  metrics:
  - name: beds
    description: Beds.
    expression: {sql: COUNT(*)}
    extended_metadata: {group_labels: [ward_stays]}
- name: visit
  source: {kind: table, identifier: [silver, visit]}
- name: ward_stays
  source: SELECT 1 FROM silver.bed b JOIN silver.visit v ON v.visit = b.visit
  description: Stays.
  ai_context: {instructions: Filter one night., examples: ["Which wards are full?"]}
relationships:
- {name: bed_visit, from: bed, to: visit, from_columns: [visit], to_columns: [visit]}
"""


def test_an_ossie_model_reads_as_the_rules_the_joins_and_the_views(tmp_path):
    (tmp_path / "semantic-views.wards.yaml").write_text(OSSIE)
    assert views.declared(tmp_path / "semantic-views.yaml") == {
        "semantic_rules": ["Count a bed once."],
        "semantic_joins": [{"child": "bed", "parent": "visit", "columns": ["visit"]}],
        "semantic_views": DECLARED}


@pytest.mark.parametrize(("change", "named"), [
    (lambda text: text.replace("examples: [\"Which wards are full?\"]", "examples: []"), "ward_stays has no question"),
    (lambda text: text.replace("group_labels: [ward_stays]", "group_labels: []"), "beds names no one domain"),
    (lambda text: text.replace("group_labels: [ward_stays]", "group_labels: [wards_gone]"), "beds names no one domain"),
    (lambda text: text.replace("to_columns: [visit]", "to_columns: [row]"), "bed_visit joins other columns on its two sides"),
    (lambda text: text.replace("- name: visit\n", "- name: bed\n"), "two datasets are named bed"),
    (lambda text: text.replace("SELECT 1 FROM", "SELECT " + "1, " * 160 + "1 FROM"), "ward_stays has a worked query over 500 characters"),
])
def test_a_model_that_cannot_be_read_whole_is_refused_by_name(tmp_path, change, named):
    (tmp_path / "semantic-views.wards.yaml").write_text(change(OSSIE))
    with pytest.raises(SystemExit, match=f"semantic-views.wards.yaml: {named}"):
        views.declared(tmp_path / "semantic-views.yaml")


def test_two_arks_are_two_models_and_a_domain_both_name_is_refused(tmp_path):
    (tmp_path / "semantic-views.wards.yaml").write_text(OSSIE)
    (tmp_path / "semantic-views.clinics.yaml").write_text(OSSIE.replace("name: wards", "name: clinics").replace("bed", "cot").replace("visit", "call").replace("beds", "cots"))
    with pytest.raises(SystemExit, match="semantic-views.wards.yaml: two datasets are named ward_stays"):
        views.declared(tmp_path / "semantic-views.yaml")


def test_each_domains_instructions_reach_every_question_whole():
    """AutoOntology shows a worked query's description cut to 160 characters, and an organization instruction whole."""
    long = "Filter one night" + ", or one ward" * 20
    model = {"semantic_rules": ["- Count a bed once\n  - by its number\n  - never by its ward\n- Name a ward by its sign"],
             "semantic_views": {"ward_stays": {"instructions": long}, "bed_costs": {"instructions": "- Never add currencies"}}}
    assert views.rules_of(model) == "\n".join([
        "1 Every answer", "1.1 Count a bed once", "1.1.1 by its number", "1.1.2 never by its ward", "1.2 Name a ward by its sign",
        "2 Ward stays", f"2.1 {long}", "3 Bed costs", "3.1 Never add currencies"])


@pytest.mark.parametrize("text", ["  - by its number", "- Count a bed once\n    - by its number", "- Count a bed once\nby its number"])
def test_a_rule_that_is_no_line_of_the_list_is_refused(text):
    with pytest.raises(SystemExit, match="bed_costs: .* is no rule of the list"):
        views.rules_of({"semantic_rules": [], "semantic_views": {"bed_costs": {"instructions": text}}})


def test_instructions_given_as_text_are_the_models_rule(tmp_path):
    (tmp_path / "semantic-views.wards.yaml").write_text(OSSIE.replace("ai_context: {instructions: Count a bed once.}", "ai_context: Count a bed once."))
    assert views.declared(tmp_path / "semantic-views.yaml")["semantic_rules"] == ["Count a bed once."]


def test_each_arks_semantic_model_is_a_valid_ossie_document():
    schema = jsonschema.Draft202012Validator(json.loads((ROOT / "tests/fixtures/ossie/ossie-schema.json").read_text()))
    parts = files.part_files(files.ROOT.parent / "destination/ontology/semantic-views.yaml")
    assert parts
    for part in parts:
        assert [error.message for error in schema.iter_errors(yaml.safe_load(part.read_text()))] == [], part.name


def test_a_view_is_a_zone_of_its_tables_a_worked_query_and_metrics_on_their_tables_term():
    zones, analyses, metrics = wanted = views.wanted_views(DECLARED, TABLES, {"t-bed": "term-bed"})
    assert zones["Ward stays"]["items"] == ["t-bed", "t-visit"]
    assert analyses["Which wards are full?"]["description"] == "Ward stays: Stays."
    assert metrics["beds"]["term_id"] == "term-bed"
    sent = views.stale(wanted, ({}, {}, {}))
    assert {kind: [one for one, _ in each] for kind, each in sent.items()} == {"zones": [None], "custom-analyses": [None], "sql-attributes": [None]}


def test_the_rules_every_view_keeps_are_one_organization_instruction_and_anothers_is_left_alone():
    theirs = {"id": uuid.UUID(int=1), "content": "Answer in French."}
    wanted = "Rules every answer keeps:\n\nName a ward by its sign.\n\nCount a bed once."
    ours = {"id": uuid.UUID(int=2), "content": wanted}
    route = "/api/custom-prompts/00000000-0000-0000-0000-000000000002"
    assert views.instruction("Name a ward by its sign.\n\nCount a bed once.", [theirs]) == [("/api/custom-prompts", wanted)]
    assert views.instruction("Name a ward by its sign.\n\nCount a bed once.", [theirs, ours]) == []
    assert views.instruction("Count a bed once.", [theirs, ours]) == [(route, "Rules every answer keeps:\n\nCount a bed once.")]
    assert views.instruction("", [theirs]) == []


def test_rules_taken_out_of_the_declaration_leave_no_instruction_and_a_second_of_ours_is_emptied():
    ours = {"id": uuid.UUID(int=2), "content": "Rules every answer keeps:\n\nCount a bed once."}
    again = {"id": uuid.UUID(int=3), "content": "Rules every answer keeps:\n\nCount a bed twice."}
    assert views.instruction("", [ours]) == [("/api/custom-prompts/00000000-0000-0000-0000-000000000002", "")]
    assert views.instruction("Count a bed once.", [ours, again]) == [("/api/custom-prompts/00000000-0000-0000-0000-000000000003", "")]


def test_what_autoontology_holds_is_not_sent_again_and_a_changed_metric_replaces_its_own():
    wanted = views.wanted_views(DECLARED, TABLES, {"t-bed": "term-bed"})
    held = ({"Ward stays": ("z", "Stays.", {"t-bed", "t-visit"})},
            {"Which wards are full?": ("q", "Ward stays: Stays.", DECLARED["ward_stays"]["sql"])},
            {"beds": ("m", "Beds.", "SELECT COUNT(ward) FROM silver.bed", {"term-bed"})})
    sent = views.stale(wanted, held)
    assert (sent["zones"], sent["custom-analyses"], [one for one, _ in sent["sql-attributes"]]) == ([], [], ["m"])


def test_a_metric_held_under_another_term_is_sent_again():
    wanted = views.wanted_views(DECLARED, TABLES, {"t-bed": "term-bed"})
    for terms, sent in (({"term-bed"}, []), ({"term-visit"}, ["m"]), (set(), ["m"])):
        held = ({}, {}, {"beds": ("m", "Beds.", "SELECT COUNT(*) FROM silver.bed", terms)})
        assert [one for one, _ in views.stale(wanted, held)["sql-attributes"]] == sent


def test_a_view_of_a_table_autoontology_does_not_hold_is_refused():
    with pytest.raises(SystemExit, match="silver.visit"):
        views.wanted_views(DECLARED, {("silver", "bed"): ("t-bed", [])}, {"t-bed": "term-bed"})


class Keys:
    """AutoOntology's own database, answering the owners of the tokens that start as asked."""

    def __init__(self, *owners):
        self.owners = owners

    def execute(self, statement, values):
        pass

    def fetchall(self):
        return [(each,) for each in self.owners]


@pytest.mark.parametrize("owners", [(), ("ann", "bo")])
def test_a_token_without_one_owner_stops_the_run(owners):
    assert views.owner(Keys("ann", "ann"), "invented") == "ann"
    with pytest.raises(SystemExit, match="owner"):
        views.owner(Keys(*owners), "invented")


def test_only_a_new_zone_names_its_creator_and_a_held_one_is_changed_in_place():
    sent = []
    site = type("Site", (), {"call": lambda self, *each: sent.append(each)})()
    for kind, one in (("zones", None), ("zones", "z"), ("sql-attributes", None), ("sql-attributes", "m")):
        views.send(site, kind, one, {"name": "n"}, "ann")
    assert sent == [("POST", "/api/zones", {"name": "n", "created_by": "ann"}), ("PATCH", "/api/zones/z", {"name": "n"}),
                    ("POST", "/api/sql-attributes", {"name": "n"}), ("PUT", "/api/sql-attributes/m", {"name": "n"})]


def test_a_backup_that_fails_leaves_no_file_and_stops(tmp_path, monkeypatch):
    monkeypatch.setattr(views, "BACKUPS", tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))  # no container engine to ask
    with pytest.raises(SystemExit, match="nothing was written"):
        views.backup({"POSTGRES_USER": "u", "POSTGRES_DATABASE": "d"}, "none")
    assert list(tmp_path.iterdir()) == []


def test_a_backup_is_private_while_it_is_written_and_leaves_anothers_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(views, "BACKUPS", tmp_path)
    monkeypatch.setattr(views, "datetime", type("Clock", (), {"now": staticmethod(lambda: datetime(2026, 1, 2, 3, 4, 5))}))
    monkeypatch.setattr(views.Path, "chmod", lambda *_: None)  # a mode set after the file exists comes too late
    monkeypatch.setattr(views.subprocess, "run", lambda *_, stdout, **__: stdout.write(b"dump"))
    old = os.umask(0)
    try:
        path = views.backup({"POSTGRES_USER": "u", "POSTGRES_DATABASE": "d"}, "none")
    finally:
        os.umask(old)
    assert path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(SystemExit, match="nothing was written"):
        views.backup({"POSTGRES_USER": "u", "POSTGRES_DATABASE": "d"}, "none")
    assert path.read_bytes() == b"dump"


def test_a_metric_on_a_table_with_no_term_is_named():
    with pytest.raises(SystemExit, match="no term for silver.bed"):
        views.wanted_views(DECLARED, TABLES, {})


def test_each_declared_view_reads_only_certified_silver_and_no_masked_column():
    declared = views.declared(files.ROOT.parent / "destination/ontology/semantic-views.yaml")["semantic_views"]
    datasets = inventory.build()["datasets"]
    certified = {table for dataset in datasets for table in (dataset["certified"] or {}).get("tables", [])}
    masked = {(table["name"], column["name"]) for dataset in datasets for table in dataset["tables"] for column in table["columns"]
              if column["sensitivity"] != "none"}
    assert declared and ("thirteenf_holding", "cusip") in masked
    for view in declared.values():
        silver = {table for schema, table in views.tables_of(view) if schema in ("silver", "silver_shown")}
        assert silver - {"master_binding"} <= certified  # the binding is the engine's own table
        texts = " ".join([view["sql"], *(metric["sql"] for metric in view["metrics"].values())])
        assert not [column for table, column in masked if table in silver and re.search(rf"\b{column}\b", texts, re.IGNORECASE)]


def ossie_zip(**documents):
    made = __import__("io").BytesIO()
    with __import__("zipfile").ZipFile(made, "w") as archive:
        for name, text in documents.items():
            archive.writestr(name, text)
    return made.getvalue()


def test_the_ossie_export_is_written_as_the_snapshot_and_replaces_the_one_before(tmp_path):
    (tmp_path / "semantic_model.yaml").write_text("version: old\n")
    written = views.snapshot(ossie_zip(**{"semantic_model.yaml": "version: 0.3.0.dev0\n", "ontology.yaml": "o: 1\n",
                                          "mapping.yaml": "m: 1\n"}), tmp_path)
    assert sorted(path.name for path in written) == ["mapping.yaml", "ontology.yaml", "semantic_model.yaml"]
    assert (tmp_path / "semantic_model.yaml").read_text() == "version: 0.3.0.dev0\n"


@pytest.mark.parametrize("name", ["../outside.yaml", "nested/semantic_model.yaml", "semantic_model.json"])
def test_an_export_member_that_is_not_a_document_of_the_folder_is_refused_and_nothing_is_written(tmp_path, name):
    with pytest.raises(SystemExit, match="not one Ossie document"):
        views.snapshot(ossie_zip(**{"semantic_model.yaml": "v: 1\n", name: "x\n"}), tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(("answer", "why"), [(b"<html>sign in</html>", "not an Ossie export"),
                                             (ossie_zip(**{"semantic_model.yaml": "v: 1\n"}), "lacks ontology.yaml, mapping.yaml")],
                         ids=["a sign-in page", "a zip lacking two documents"])
def test_an_answer_that_is_not_the_whole_ossie_export_is_refused_and_nothing_is_written(tmp_path, answer, why):
    with pytest.raises(SystemExit, match=why):
        views.snapshot(answer, tmp_path)
    assert list(tmp_path.iterdir()) == []


class Refusing:
    """A site whose export answers one HTTP error with the given body; it keeps the request it was sent."""

    def __init__(self, body, code=422):
        self.url, self.headers, self.body, self.sent, self.code = "http://127.0.0.1:1", {"Origin": "http://127.0.0.1:1"}, body, [], code

    @property
    def opener(self):
        return self

    def open(self, request, timeout):
        self.sent.append(request)
        raise __import__("urllib.error").error.HTTPError(request.full_url, self.code, "Refused", {}, __import__("io").BytesIO(self.body))


@pytest.mark.parametrize(("body", "said"), [(b'{"detail": "Cannot express this model"}', "Cannot express this model"),
                                            (b"<html>gateway</html>", "HTTP 422"), (b'{"detail": [{"loc": ["body"]}]}', "HTTP 422")])
def test_a_refused_export_names_autoontologys_reason_or_only_its_status(body, said):
    site = Refusing(body)
    with pytest.raises(SystemExit, match=f"not exported as Ossie: {said}$"):
        views.exported(site)
    assert site.sent[0].get_header("Origin") == "http://127.0.0.1:1"
NATIVE = {"data_layer": {"databases": [{"schemas": [{"name": "silver", "tables": [{"id": "t-bed", "name": "bed", "columns": [
    {"id": "c-ward", "name": "ward"}, {"id": "c-visit", "name": "visit"}]}]}]}]},
    "semantic_layer": {"terms": [{"id": "term-stay", "name": "Stay", "represents": ["t-bed"], "columns_attributes": [
        {"id": "a-visit", "name": "Visit", "description": "The visit.", "column_id": "c-visit"}]},
        {"id": "term-bed", "name": "Bed", "represents": ["t-bed"], "columns_attributes": []}]}}


def test_a_column_is_placed_in_the_term_it_belongs_to_with_its_rules_definition():
    placed = views.placed(NATIVE, "silver.bed", "ward", "Stay", "The ward the bed is in.")
    [stay] = [term for term in placed["semantic_layer"]["terms"] if term["name"] == "Stay"]
    assert [(each["name"], each["description"], each["column_id"]) for each in stay["columns_attributes"]] == [
        ("Visit", "The visit.", "c-visit"), ("Ward", "The ward the bed is in.", "c-ward")]
    assert NATIVE["semantic_layer"]["terms"][0]["columns_attributes"] == [
        {"id": "a-visit", "name": "Visit", "description": "The visit.", "column_id": "c-visit"}]


@pytest.mark.parametrize(("table", "column", "term", "why"), [
    ("silver.bed", "ward", "Ward", "silver.bed has no term named Ward"),
    ("silver.bed", "floor", "Stay", "silver.bed has no column floor"),
    ("silver.bed", "visit", "Bed", "visit is in the term Stay already")])
def test_a_column_that_cannot_be_placed_is_refused_by_name(table, column, term, why):
    with pytest.raises(SystemExit, match=why):
        views.placed(NATIVE, table, column, term, "A definition.")


@pytest.mark.parametrize(("after", "only"), [
    ([("Stay", "c-visit"), ("Stay", "c-ward")], True),
    ([("Stay", "c-visit")], False),
    ([("Stay", "c-ward")], False),
    ([("Stay", "c-visit"), ("Stay", "c-ward"), ("Bed", "c-ward")], False),
    ([("Stay", "c-visit"), ("Bed", "c-ward")], False)])
def test_a_placement_is_proved_only_by_that_one_attribute_gained_and_none_lost(after, only):
    model = lambda pairs: {"semantic_layer": {"terms": [{"name": term, "columns_attributes": [{"column_id": column}]} for term, column in pairs]}}
    assert views.placed_only(model([("Stay", "c-visit")]), model(after), "Stay", "c-ward") is only


@pytest.mark.parametrize(("code", "body", "said"), [
    (409, b'{"detail": {"conflicts": [{"kind": "natural_name_conflict"}, {"kind": "ambiguous_id"}]}}', r"\(it already holds ambiguous_id, natural_name_conflict\)"),
    (409, b"<html>gateway</html>", r"\(HTTP 409\)"), (500, b'{"detail": "embedding failed"}', r"\(HTTP 500\)")])
def test_a_refused_import_names_what_autoontology_holds_or_only_its_status_and_that_the_attribute_may_be_in(code, body, said):
    with pytest.raises(SystemExit, match=said + r"; a refusal after the import committed leaves the attribute in"):
        views.imported(Refusing(body, code), {"semantic_layer": {"terms": []}})


def test_a_worked_query_of_ours_no_longer_declared_is_removed_and_anothers_is_left_alone():
    wanted = views.wanted_views(DECLARED, TABLES, {"t-bed": "term-bed"})
    held = ({}, {"Which wards are full?": ("q", "Ward stays: Stays.", DECLARED["ward_stays"]["sql"]),
                 "Which ward was full last night?": ("old", "Ward stays: Stays.", "SELECT 1"),
                 "Which nurse is on call?": ("theirs", "Rotas: who works when.", "SELECT 2")}, {})
    assert views.undeclared(wanted, held) == ["old"]


@pytest.mark.parametrize("path", sorted(ROOT.glob("arks/*/destination/ontology/semantic-views.*.yaml")), ids=lambda path: path.name)
def test_every_declared_rule_can_be_numbered_for_autoontology(path):
    """A line nested deeper than a detail is refused at apply time, so no rule reaches any question."""
    numbered = views.rules_of(views.declared(path))
    assert numbered.startswith("1 ")


def test_a_rule_that_names_a_code_column_is_given_the_values_the_store_holds():
    store = sa.create_engine("sqlite://")
    with store.begin() as connection:
        connection.execute(sa.text("CREATE TABLE ward (kind TEXT)"))
        connection.execute(sa.text("INSERT INTO ward VALUES ('day'), ('night'), ('day'), (NULL)"))
    rule = "- ward kinds (day = short stay): {main.ward.kind}"

    assert views.filled(rule, store) == "- ward kinds (day = short stay): day, night"
    with store.begin() as connection:
        connection.execute(sa.text("DELETE FROM ward"))
    with pytest.raises(SystemExit, match="main.ward.kind holds no value"):
        views.filled(rule, store)


def test_a_withheld_table_is_joined_and_keyed_through_its_view():
    readable = {("silver", "visit"), ("silver_shown", "bed")}
    assert views.located(readable, "silver", "bed") == ("silver_shown", "bed")
    assert views.located(readable, "silver", "visit") == ("silver", "visit")

    enforced = {("silver", "bed"): ["visit", "row"], ("silver", "note"): ["badge"]}
    columns = {("silver_shown", "bed", "visit"): 1, ("silver_shown", "bed", "row"): 2, ("silver_shown", "note", "row"): 3}
    found = views.keyed(enforced, columns, "silver")
    assert found[("silver_shown", "bed")] == ["visit", "row"]
    assert ("silver_shown", "note") not in found  # its key is a withheld column


def test_no_declared_query_names_a_table_the_reader_is_not_granted():
    [source] = json.loads((ROOT / "infra/catalog-sources.json").read_text())["sources"]
    withheld = {tuple(name.split(".")) for name in source["withheld"]}
    declared = views.declared(files.ROOT.parent / "destination/ontology/semantic-views.yaml")["semantic_views"]

    named = {pair for view in declared.values() for pair in views.tables_of(view)}

    assert not named & withheld
    assert all((schema.removesuffix("_shown"), table) in withheld for schema, table in named if schema.endswith("_shown"))


def test_a_metric_that_names_a_value_or_column_the_store_lacks_is_found(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'metrics.db'}")
    with engine.begin() as made:
        made.exec_driver_sql("CREATE TABLE stay (ward TEXT, kind TEXT, nights BIGINT)")
        made.exec_driver_sql("INSERT INTO stay VALUES ('A', 'planned', 2), ('B', 'urgent', 3)")

    def metric(sql):
        return {"sql": f"SELECT {sql} FROM stay"}

    domains = {"wards": {"metrics": {"planned nights": metric("SUM(nights) FILTER (WHERE kind = 'planned')"),
                                    "day nights": metric("SUM(nights) FILTER (WHERE kind IN ('urgent', 'day'))"),
                                    "beds": metric("COUNT(beds)"),
                                    "other nights": metric("SUM(nights) FILTER (WHERE COALESCE(kind, '') NOT IN ('urgent'))")}}}
    assert views.unheld(domains, engine) == ["metric day nights: stay.kind holds no 'day'", "metric beds: does not run on stay"]


def test_definitions_the_service_cut_from_our_queries_are_named_and_the_declared_ones_are_not():
    import sqlite3

    cursor = sqlite3.connect(":memory:").cursor()
    cursor.execute("CREATE TABLE sql_attribute (id TEXT, source TEXT)")
    cursor.executemany("INSERT INTO sql_attribute VALUES (?, ?)", [("declared", "manual"), ("cut", "sql"), ("imported", "import")])
    assert views.mined(cursor) == ["cut"]
