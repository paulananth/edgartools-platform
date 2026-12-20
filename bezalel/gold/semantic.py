"""Draft one semantic view per business domain, as an Ossie YAML document, from the rules alone.

`semantic_views` of destination/gold/gold.yaml (and each ark's part) names a domain's Gold facts, the columns a question may use and its
metrics. Everything else is read: a fact's key, masters and times from the Gold configuration, every definition from the inventory. A
master or code set that several domains use is drafted in each of them, so no view depends on another and none covers the platform.

A draft is refused for a fact whose silver table is not Certified, a masked column, and a name nothing declares. Nothing here connects to
a database or creates an object.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from bezalel.rules import files, inventory

from . import views

VERSION, DIALECT = "0.1.1", "SNOWFLAKE"  # the one Ossie version the warehouse takes, and the dialect it reads
MEASURED = ("DECIMAL", "NUMERIC", "NUMBER", "BIGINT")
DATED = ("DATE", "TIMESTAMP")


class Refused(ValueError):
    """The declaration of a semantic view cannot be drafted; the message names what is wrong."""


def expression(text: str) -> dict:
    return {"dialects": [{"dialect": DIALECT, "expression": text}]}


def field(name: str, description: str, dimension: bool = True, time: bool = False) -> dict:
    """A column as a dimension, a time or (no dimension) a fact, under its own name. Quoted, a reserved word is a column."""
    made = {"name": name, "expression": expression(f'"{name.upper()}"'), "description": description}
    return made | ({"dimension": {"is_time": time}} if dimension else {})


def draft(name: str, config: dict, tables: dict, certified: set) -> dict:
    """The Ossie document of one domain; `tables` {silver table: the inventory's table}, `certified` the signed-off ones."""
    view = config["semantic_views"][name]
    ctx = views.Context(config, "snowflake", qualify=True)
    datasets, relationships = {}, []

    def join(source: str, column: str, target: str, key: str) -> None:
        relationships.append({"name": f"{source}_{column}_to_{target}", "from": source, "to": target, "from_columns": [column], "to_columns": [key]})

    for fact, columns in view["facts"].items():
        item = ctx.objects.get(fact)
        if not item or item["kind"] != "fact":
            raise Refused(f"{name}: {fact} is no Gold fact")
        table = item["source"].split(".")[1]
        if table not in certified:
            raise Refused(f"{name}: {table} is not Certified")
        datasets[table] = fact_dataset(name, item, columns, tables, ctx)
        single = [item["parent"]["single_link"]] if item.get("parent") else []
        for link in [*item.get("links", []), *single]:
            for kind, dimension in zip(link["kinds"], link["dimensions"]):
                role = kind if link["role"] == kind else f"{link['role']}_{kind}"  # one master in two roles is two datasets
                datasets[role] = master_dataset(link["role"], ctx.objects[dimension], ctx)
                join(table, ctx.dimension_key(link), role, "entity_id")
    for code in view.get("codes", []):
        table, code_set = code["table"], code["code_set"]
        item = next((each for each in config["objects"] if each.get("code_set") == code_set), None)
        if not item or code["column"] not in names(datasets.get(table)):
            raise Refused(f"{name}: no code set {code_set}, or no column {table}.{code['column']}")
        target = code.get("as") or re.sub(r"\W", "_", code_set)
        datasets[target] = code_dataset(item, ctx)
        join(table, code["column"], target, "code")
    held = {table: names(dataset) for table, dataset in datasets.items()}
    numbers = {(table, each["name"]) for table, dataset in datasets.items() for each in dataset["fields"] if "dimension" not in each}
    for metric, made in view["metrics"].items():
        used = re.findall(r"\b([a-z]\w*)\.([a-z]\w*)\b", made["expression"])
        if not used or any(column not in held.get(table, ()) for table, column in used):
            raise Refused(f"{name}: metric {metric} names a column by its table, and only one the view holds")
        if not made["expression"].startswith("COUNT(") and not numbers & set(used):
            raise Refused(f"{name}: metric {metric} computes over no number")  # a number kept as text
    return {"version": VERSION, "name": name, "description": view["description"],
            "ai_context": {"instructions": view["instructions"], "examples": view["questions"]},
            "datasets": [{"name": table, **dataset} for table, dataset in datasets.items()], "relationships": relationships,
            "metrics": [{"name": metric, "description": made["description"],
                         "expression": expression(made["expression"])}
                        for metric, made in view["metrics"].items()]}


def names(dataset: dict | None) -> set[str]:
    return {each["name"] for each in dataset["fields"]} if dataset else set()


def fact_dataset(view: str, item: dict, columns: list[str], tables: dict, ctx: views.Context) -> dict:
    """The fact with its key, its dimension keys, its times and the columns the view names."""
    table = tables[item["source"].split(".")[1]]
    spec = {each["name"]: each for each in table["columns"]}
    renamed = ctx.source_names(item)
    hidden = {*item.get("masked", []), *ctx.config["masked_identifiers"]}
    if by_kind := item.get("masked_by_kind"):
        hidden.add(by_kind["column"])
    given = {*item.get("measures", []), *item.get("carry", [])}
    for column in columns:
        if column not in given or column in hidden:
            raise Refused(f"{view}: {item['name']}.{column} is " + ("never shown" if column in hidden else "no column of the fact"))
    if hidden & set(item["key"]):
        raise Refused(f"{view}: {item['name']} has a key that is never shown")
    fields = [field(renamed.get(column, column), spec[column]["definition"], time=spec[column]["type"].startswith(DATED)) for column in item["key"]]
    single = item.get("parent")
    for link in [*item.get("links", []), *([single["single_link"]] if single else [])]:
        fields.append(field(ctx.dimension_key(link), f"The {link['role'].replace('_', ' ')}'s master id; joins its name."))
    timed = {each["name"]: each for each in tables[single["source"].split(".")[1]]["columns"]} if single else spec
    seen = set(item["key"]) if not single else set()
    for role, column in (single or item).get("times", {}).items():
        if column in timed and column not in seen:  # one column in two roles, or in the key, is one field
            seen.add(column)
            fields.append(field(f"{role}_date", timed[column]["definition"], time=timed[column]["type"].startswith(DATED)))
    fields += [field(renamed.get(column, column), spec[column]["definition"], dimension=not spec[column]["type"].startswith(MEASURED),
                     time=spec[column]["type"].startswith(DATED)) for column in columns]
    return {"source": ctx.view(item["name"]), "description": f"{table['description']} Grain: {table['grain']}.",
            "primary_key": [renamed.get(column, column) for column in item["key"]], "fields": fields}


def master_dataset(role: str, item: dict, ctx: views.Context) -> dict:
    kind = item["master_kind"].replace("_", " ")
    shown = [each for each in item["identifiers"] if each not in ctx.config["masked_identifiers"]]
    return {"source": ctx.view(item["name"]), "description": f"The mastered {kind} as {role.replace('_', ' ')}.", "primary_key": ["entity_id"],
            "fields": [field("entity_id", f"The {kind}'s master id."), field("name", f"The {kind}'s mastered name."),
                       field("status", "The master's status.")] + [field(each, f"The {kind}'s {each.upper().replace('_', ' ')}.") for each in shown]}


def code_dataset(item: dict, ctx: views.Context) -> dict:
    return {"source": ctx.view(item["name"]), "description": f"The code set {item['code_set']}, version {item['version']}.", "primary_key": ["code"],
            "fields": [field("code", "The code."), field("label", "What the code is called."), field("definition", "What the code means.")]}


def drafts(root: Path | None = None) -> dict[str, dict]:
    """{domain: its Ossie document} of every semantic view the rules declare."""
    config, datasets = views.load(), inventory.build(root)["datasets"]
    tables = {table["name"]: table for dataset in datasets for table in dataset["tables"]}
    certified = {table for dataset in datasets for table in (dataset["certified"] or {}).get("tables", [])}
    return {name: draft(name, config, tables, certified) for name in config.get("semantic_views") or {}}


def write(folder: Path) -> list[str]:
    folder.mkdir(parents=True, exist_ok=True)
    made = drafts()
    for name, document in made.items():
        (folder / f"{name}.yaml").write_text(files.dumps(document))
    return [f"{name}: {len(document['datasets'])} tables, {len(document['relationships'])} joins, {len(document['metrics'])} metrics"
            for name, document in made.items()]


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "write":
        sys.exit("usage: python -m bezalel.gold.semantic write <folder>")
    try:
        print("\n".join(write(Path(sys.argv[2]))))
    except Refused as error:
        sys.exit(f"Refused: {error}")
