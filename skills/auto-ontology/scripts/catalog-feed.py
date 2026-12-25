#!/usr/bin/env python3
"""Feed AutoOntology the inventory's definitions of the Certified tables; plan with no request.

Run from a checkout with the rules assembled: PYTHONPATH=. uv run --no-project --with pyyaml --with sqlalchemy --with 'psycopg[binary]' python.

AutoOntology writes its own term and column descriptions with a model unless it is given them, so its export is the document to
feed: `overlay` takes the exported native model file and the inventory and returns the model with each Certified table's term and
column attributes set to the inventory's definitions (a replacing import carries these), the node patches for the table and column
descriptions (an import leaves those as they were; `PATCH /api/nodes/{id}` writes them), and a report of what it did not feed.
Nothing is sent: the import and the patches are the caller's, in a declared scope.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

SHOWN = 5  # the most values of a column AutoOntology shows the model that writes its queries


def certified(inventory):
    """{table name: the inventory's table} of each table a Certified entry signs off, inside the exposure ceiling."""
    found = {}
    for dataset in inventory:
        if dataset["certified"] and dataset["exposure"]["within_ceiling"]:
            signed = set(dataset["certified"]["tables"])
            found.update({each["name"]: each for each in dataset["tables"] if each["name"] in signed})
    return found


def reference_datasets(views, held, comments):
    """The reference views as inventory datasets, said by what RDM holds: each code set's own words and RDM's column comments."""
    datasets = []
    for view in views:
        words = held.get(view["code_set"]) or {}
        if not all(str(words.get(each) or "").strip() for each in ("name", "definition", "authority")):
            sys.exit(f"RDM does not say what code set {view['code_set']} is: give it its name, definition and authority there")
        datasets.append({
            "name": view["code_set"], "certified": {"tables": [view["name"]]}, "exposure": {"within_ceiling": True},
            "tables": [{"name": view["name"],
                        "description": f"The {words['name']} code list (code set {view['code_set']}). {words['definition']} "
                                       f"One row for each code. Source: {words['authority']}.",
                        "columns": [{"name": each, "definition": comments.get(each) or ""} for each in view["columns"]]}]})
    return datasets


def described(rules, schema):
    """The datasets whose words describe `schema`: the reference views' from RDM, any other's from the inventory."""
    from bezalel.rdm.reference import SCHEMA

    if schema != SCHEMA:
        from bezalel.rules import inventory

        return inventory.build(rules)["datasets"]
    import sqlalchemy as sa

    from bezalel.database_connections import store_engine
    from bezalel.gold.views import CONFIG, code_set_views
    from bezalel.rdm.store import RDM
    from bezalel.rules import files

    try:
        engine = store_engine("rdm")
        rdm = RDM(engine)
        held = {row["code_set"]: row for row in rdm.code_sets()}
        comments = rdm.published_comments()
    except sa.exc.SQLAlchemyError as error:  # its message quotes the address
        sys.exit(f"RDM could not be read: {type(error).__name__}")
    return reference_datasets(code_set_views(files.combined(CONFIG), rules), held, comments)


def _names(definition, value):
    """Whether the definition holds the value as a word of its own, not inside another."""
    return re.search(rf"(?<![\w-]){re.escape(value)}(?![\w-])", definition) is not None


def latest_views(config=Path("infra/catalog-sources.json")):
    """The `latest` views the catalog sources make: each is defined by the tables it shows."""
    return {view: shown for source in json.loads(config.read_text())["sources"] for view, shown in source.get("latest", {}).items()}


def with_views(held, latest):
    """`held` and each `latest` view of the catalog sources, defined by the tables whose columns it shows."""
    held = dict(held)
    for view, shown in latest.items():
        tables = [held.get(name.split(".")[1]) for name in (shown.get("filed_in"), shown["of"]) if name]
        if all(tables):  # the view keeps its own description
            held[view.split(".")[1]] = {"description": None, "columns": [column for table in tables for column in table["columns"]]}
    return held


def overlay(model, inventory, schema, latest=None):
    """(the model fed, the node patches, the report) for the tables of `schema` in an exported native model file."""
    held = with_views(certified(inventory), latest or {})
    # a withheld table is imported as its view, under the table's own name in the `<schema>_shown` schema
    tables = {each["name"]: each for database in model["data_layer"]["databases"]
              for one in sorted(database["schemas"], key=lambda one: one["name"] == schema)
              if one["name"] in (schema, f"{schema}_shown") for each in one["tables"]}
    patches, without_definition, several = [], {}, []
    for name in sorted(set(held) & set(tables)):
        table, imported = held[name], tables[name]
        if table["description"] and imported["description"] != table["description"]:
            patches.append({"node_id": imported["id"], "description": table["description"]})
        definitions = {column["name"]: column["definition"] for column in table["columns"] if column["definition"]}
        for column in imported["columns"]:
            if column["name"] not in definitions:
                without_definition.setdefault(name, []).append(column["name"])
            elif column["description"] != definitions[column["name"]]:
                patches.append({"node_id": column["id"], "description": definitions[column["name"]]})
    # a column id -> (its table, its column name), for each column of a Certified table
    column_of = {column["id"]: (name, column["name"]) for name in set(held) & set(tables) for column in tables[name]["columns"]}
    table_of = {each["id"]: name for name, each in tables.items()}
    for term in model["semantic_layer"]["terms"]:
        represented = [table_of.get(identifier) for identifier in term.get("represents", [])]
        if len(represented) > 1 and set(represented) & set(held):
            several.append(term["name"])
        elif len(represented) == 1 and represented[0] in held and held[represented[0]]["description"]:
            term["description"] = held[represented[0]]["description"]
        for attribute in term.get("columns_attributes", []):
            place = column_of.get(attribute.get("column_id"))
            definitions = {column["name"]: column["definition"] for column in held[place[0]]["columns"] if column["definition"]} if place else {}
            if place and place[1] in definitions:
                attribute["description"] = definitions[place[1]]
    unnamed = {}
    for name in sorted(set(held) & set(tables)):
        said = {column["name"]: column["definition"] or "" for column in held[name]["columns"]}
        for column in tables[name]["columns"]:
            values = [str(each) for each in column.get("sample_values") or [] if not str(each).startswith("[")]
            if len(values) > SHOWN and not all(_names(said.get(column["name"], ""), each) for each in values):
                unnamed.setdefault(name, []).append(column["name"])
    report = {"certified": sorted(held), "not_imported": sorted(set(held) - set(tables)),
              "not_certified": sorted(set(tables) - set(held)), "columns_without_definition": without_definition, "terms_of_several_tables": sorted(several), "patches": len(patches), "values_not_in_definition": unnamed}
    return model, patches, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path, help="AutoOntology's native model export of the catalog database (YAML or JSON)")
    parser.add_argument("--schema", required=True, help="The schema the Certified tables are imported under")
    parser.add_argument("--rules", type=Path, default=Path("install/rules"))
    parser.add_argument("--out", type=Path, required=True, help="Folder for model.yaml and patches.json")
    args = parser.parse_args()
    fed, patches, report = overlay(yaml.safe_load(args.model.read_text()), described(args.rules, args.schema), args.schema, latest_views())
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "model.yaml").write_text(yaml.safe_dump(fed, sort_keys=False))
    (args.out / "patches.json").write_text(json.dumps(patches, indent=2))
    json.dump(report, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
