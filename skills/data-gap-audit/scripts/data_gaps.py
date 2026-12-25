#!/usr/bin/env python3
"""Find missing and doubtful data: questions made from the rules, measured on the store, then asked of AutoOntology.

Run from a checkout with the rules assembled, in its environment:
  PYTHONPATH=. uv run python <this file> --captures <folder or s3://bucket/prefix> ... [--ask <AutoOntology's address>]

The sourced duty file is a read-only login to the data store, on any database the platform serves; `AUTO_ONTOLOGY_TOKEN` is the token `--ask` uses.
No address, folder or login is assumed.

Every question comes from the rules: a table with no row, a column never filled, a parent row with no detail, a key no master holds, a date after the
day it was recorded, a declared input no load takes, a captured folder one place lacks, and a due period a place lacks. `--ask` puts each gap the rules do not allow to AutoOntology and says whether its answer agrees.
Changes nothing. Prints names and counts, never a value.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import importlib.util
import json
import os
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import sqlalchemy as sa

SKILLS = Path(__file__).resolve().parents[2]


sys.path.insert(0, str(SKILLS / "data-operations/scripts"))  # the coverage reading imports the folder reading beside it


def loaded(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem.replace("-", "_"), SKILLS / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rows_of(schema, table, columns):
    """Every row counted, and each column's filled ones."""
    held = sa.table(table, *(sa.column(each) for each in columns), schema=schema)
    return sa.select(sa.func.count(), *(sa.func.count(held.c[each]) for each in columns)).select_from(held)


def detail_of(schema, child, parent, column):
    """The parent's rows, and those with a row in the child."""
    one, other = sa.table(child, sa.column(column), schema=schema), sa.table(parent, sa.column(column), schema=schema)
    return sa.select(sa.func.count(), sa.func.count(sa.case((sa.exists().where(one.c[column] == other.c[column]), 1)))).select_from(other)


def order_of(schema, table, business, recorded):
    """The rows with both dates, and those whose business date is not after the day it was recorded."""
    held = sa.table(table, sa.column(business), sa.column(recorded), schema=schema)
    both = sa.and_(held.c[business].is_not(None), held.c[recorded].is_not(None))
    return sa.select(sa.func.count(sa.case((both, 1))), sa.func.count(sa.case((held.c[business] <= held.c[recorded], 1)))).select_from(held)


def gap(kind, name, question, counted, share=1):
    """A finding when fewer of the counted rows are right than the rules declare, else None."""
    every, right = counted
    if every == right:
        return None
    return {"kind": kind, "name": name, "question": question, "rows": every, "missing": every - right,
            "within_declared_share": right >= Decimal(str(share)) * every and Decimal(str(share)) < 1}


def row_gaps(schema, table, columns, counts):
    """A table's own gaps: it holds no row, or columns nothing fills."""
    if not counts[0]:
        return [{"kind": "empty table", "name": table, "question": f"How many rows does {schema}.{table} hold?", "rows": 0, "missing": 0}]
    empty = [column for column, filled in zip(columns, counts[1:], strict=True) if not filled]
    return [{"kind": "empty columns", "name": f"{table}: {', '.join(empty)}", "rows": counts[0], "missing": counts[0]}] if empty else []


def complete(folders, place, named):
    """The complete folders `named` gives in a place: a pattern's every match, or the one folder itself."""
    if folders.GLOB & set(named):
        return folders.complete(place, named)
    return [named] if folders.RECEIPTS in folders.located(place).files(named) else []


def listed(every):
    """{place: {folder or pattern: its complete folders}} of the places that could be listed, and a finding for each that could not."""
    held, unlisted = {}, []
    for place, named in every.items():
        try:
            held[place] = {each: folders.result() for each, folders in named.items()}
        except Exception as error:  # a message can hold an address
            unlisted.append({"kind": "not measured", "name": f"captures in {place} ({type(error).__name__})", "missing": 0})
    return held, unlisted


def folder_gaps(inputs, held, every_place=True):
    """inputs {folder or pattern: the sources that read it}, held {place: {folder or pattern: its complete folders}}: what no place holds, said only when every place was listed, and what each place lacks, by delivery."""
    found, lacking = [], {}
    for named, sources in sorted(inputs.items()):
        every = {folder for each in held.values() for folder in each[named]}
        if not every and every_place:
            found.append({"kind": "no captured folder", "name": f"{named} ({', '.join(sorted(sources))})", "missing": 1})
        for place, each in held.items():
            for folder in every - set(each[named]):
                lacking.setdefault((place, folder.rpartition("/")[0]), set()).add(folder.rpartition("/")[2])
    return found + [{"kind": "folder not in every place", "name": f"{place} lacks {delivery}", "missing": len(lacks), "folders": sorted(lacks)}
                    for (place, delivery), lacks in sorted(lacking.items())]


def unread_inputs(declared, jobs):
    """declared {source: {input: its entry}}, jobs [a subpipeline]: each declared input no subpipeline takes. One that names no input takes them all."""
    taken = {source: set() for source in declared}
    for job in jobs:
        if job.get("source") in declared:
            names = job.get("input") or list(declared[job["source"]])
            taken[job["source"]] |= {names} if isinstance(names, str) else set(names)
    return [{"kind": "input no load takes", "name": f"{source}: {name}", "missing": 1} for source, names in sorted(declared.items()) for name in sorted(set(names) - taken[source])]


def readers(declared):
    """{folder or pattern: the sources that read it}, from declared {source: {input: its entry}}."""
    read = {}
    for source, entries in declared.items():
        for each in entries.values():
            read.setdefault(each.get("folders") or each["folder"], set()).add(source)
    return read


def agrees(answer, finding):
    """Whether one of the answer's numbers is the rows missing or their share in percent. A number is a whole token: a digit
    inside a name (ward3, ward-3) or an exponent's (1e-03) is no count."""
    numbers = {Decimal(each) for each in re.findall(r"(?<![\w.+-])[+-]?\d+(?:\.\d+)?(?!\w|\.\d)", answer or "")}
    rows, missing = finding["rows"], finding["missing"]
    return missing in numbers or (rows > 0 and any(abs(each - Decimal(100 * missing) / rows) < Decimal("0.01") for each in numbers))


def uncaptured(place, missing):
    """The due periods a place lacks, from the coverage each captured family declares, with the ticket that holds them."""
    coverage = loaded("data-operations/scripts/capture_coverage.py")
    return [{"kind": "period not captured", "name": f"{each['folders']}, not in {place}: {each['periods']}", "missing": each["count"],
             **({"ticket": each["ticket"]} if each["ticket"] else {})}
            for each in sorted(coverage.told(missing), key=lambda each: -each["count"])]


def answer_of(text):
    """(the SQL, the result) of a chat answer's last event that holds them, or (None, None)."""
    def find(node, key):
        if isinstance(node, dict) and node.get(key):
            return node[key]
        for each in node.values() if isinstance(node, dict) else node if isinstance(node, list) else ():
            if (held := find(each, key)) is not None:
                return held
        return None
    events = [line[5:] for line in text.splitlines() if line.startswith("data:") and "sql_code" in line]
    if not events:
        return None, None
    last = json.loads(events[-1])
    return find(last, "sql_code"), str(find(last, "sql_response_from_db"))


def asked(site, finding, refused):
    """The finding with AutoOntology's verdict: agrees, differs (with its SQL), or no answer."""
    try:
        sql, result = answer_of(site.call("POST", "/api/chat/completions", {"question": finding["question"]}, timeout=500))
    except (refused, json.JSONDecodeError):
        sql = None
    if sql is None:
        return finding | {"autoontology": "no answer"}
    return finding | ({"autoontology": "agrees"} if agrees(result, finding) else {"autoontology": "differs", "sql": sql})


def counted(engine, made):
    """The findings of one question; a question the store refuses is a finding, never a question left out in silence."""
    name, statement, findings = made
    try:
        with engine.connect() as store:
            return [each for each in findings(tuple(store.execute(statement).one())) if each]
    except sa.exc.SQLAlchemyError as error:  # its message can hold the address
        return [{"kind": "not measured", "name": f"{name} ({type(error).__name__})", "missing": 0}]


def ordered(types, times):
    """Whether both of a fact's times are dates, so one can be after the other."""
    both = [times.get("business"), times.get("recorded")]
    return all(both) and both[0] != both[1] and all(types.get(each, "").startswith(("DATE", "TIMESTAMP")) for each in both)


def no_master_question(table, column, kinds):
    from bezalel.mastering.links import HELD_BACK

    return (f"How many rows of {table} have a {column} that no single {kinds} master holds (no master, or more than one), "
            f"leaving out the values listed in the {HELD_BACK} table?")


def located(source, schema):
    """(schema, table) of a layer's table on the store: silver in the schema given, every other layer in its schema of the same name."""
    layer, table = source.split(".")
    return (schema if layer == "silver" else layer), table


class OnTheStore:
    """Gold's link counts read where the store keeps each layer, never the mirror's database."""

    def __init__(self, context, schema):
        self.context, self.schema = context, schema

    def __getattr__(self, name):
        return getattr(self.context, name)

    def mirror(self, source):
        return ".".join('"' + part.replace('"', '""') + '"' for part in located(source, self.schema))  # standard SQL, as views quotes every column


def measured(semantic, engine, schema, pair):
    """The join the store bears out for one declared pair, or why none: a refused probe is a reason, never a stopped audit."""
    try:
        child, parent, columns = pair
        return semantic.measure(engine, (schema, child), (schema, parent), columns)
    except sa.exc.SQLAlchemyError as error:  # its message can hold the address
        return None, f"refused: {type(error).__name__}", 0, 0


def joined(pairs, found):
    """(child, parent, column) of each declared join one column measures, and a finding naming why for each it does not."""
    joins = [(child, parent, each[0]) for (child, parent, _), each in zip(pairs, found, strict=True) if each[0]]
    return joins, [{"kind": "not measured", "name": f"{parent} without {child} ({each[1]})", "missing": 0}
                   for (child, parent, _), each in zip(pairs, found, strict=True) if not each[0]]


def measures(schema, config, inventory, joins):
    """[(name, statement, function making the findings of its counts)] of every question the rules hold."""
    from bezalel.gold import views

    types = {table["name"]: {column["name"]: column["type"] for column in table["columns"]} for dataset in inventory for table in dataset["tables"]}
    made = []
    for name, columns in types.items():
        columns = list(columns)
        made.append((name, rows_of(schema, name, columns), lambda counts, name=name, columns=columns: row_gaps(schema, name, columns, counts)))
    for child, parent, column in joins:
        question = f"How many rows of {parent} have no row in {child} with the same {column}, and how many rows of {parent} are there?"
        made.append((f"{parent} without {child}", detail_of(schema, child, parent, column), lambda counts, at=(child, parent), question=question: [gap("missing detail", f"{at[1]} without {at[0]}", question, counts)]))
    context = OnTheStore(views.Context(config, "sqlite", False, False), schema)  # standard SQL: double-quoted names, CAST, no dialect function
    for item in config["objects"]:
        for source, link in views.link_pairs(item):
            if views.link_type(link) == "venue":  # its wording lookup is written for Gold's database: Gold's own link test measures it
                continue
            share, count = views.resolution(link, source, context)
            table, kinds = source.split(".")[1], " or ".join(link["kinds"])
            question = no_master_question(table, link["column"], kinds)
            name = f"{table}.{link['column']} to {kinds}"
            made.append((name, sa.text(count), lambda counts, name=name, question=question, share=share: [gap("no master", name, question, counts, share)]))
        times, (layer, table) = item.get("times") or {}, located(item["source"], schema) if item["kind"] == "fact" else (None, None)
        if ordered(types.get(table, {}), times):
            question = f"How many rows of {table} have a {times['business']} later than their {times['recorded']}?"
            made.append((table, order_of(layer, table, times["business"], times["recorded"]), lambda counts, table=table, question=question: [gap("date after it was recorded", table, question, counts)]))
    return made


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--schema", default="silver", help="The schema the silver tables are in")
    parser.add_argument("--captures", action="append", default=[], help="A place captures are held; name each place, to compare them")
    parser.add_argument("--ask", metavar="ADDRESS", help="Put each gap to the AutoOntology at this address")
    parser.add_argument("--at-once", type=int, default=2, help="Questions asked at the same time")
    args = parser.parse_args(argv)
    import yaml
    from bezalel.database_connections import configured, store_engine, url_variable
    from bezalel.gold import views
    from bezalel.rules import files, inventory

    lacking = [*([] if configured("silver") else [url_variable("silver")]), *(["AUTO_ONTOLOGY_TOKEN"] if args.ask and not os.environ.get("AUTO_ONTOLOGY_TOKEN") else [])]
    if lacking:
        sys.exit(f"Set {' and '.join(lacking)} first")
    semantic, feed = loaded("semantic-views/scripts/semantic_views.py"), loaded("auto-ontology/scripts/catalog-feed-apply.py")
    folders = loaded("data-operations/scripts/capture_folders.py")
    try:
        engine = store_engine("silver")
        datasets = inventory.build()["datasets"]
        declared = semantic.declared(files.ROOT.parent / "destination/ontology/semantic-views.yaml")["semantic_joins"]

        declared_inputs = {path.parent.name: (yaml.safe_load(path.read_text()) or {}).get("inputs", {}) for path in (files.ROOT.parent / "sources").glob("*/inputs.yaml")}
        inputs = readers(declared_inputs) if args.captures else {}
        with concurrent.futures.ThreadPoolExecutor(6) as pool, concurrent.futures.ThreadPoolExecutor(16) as disk:
            held = {place: {named: disk.submit(complete, folders, place, named) for named in inputs} for place in args.captures}
            pairs = semantic.declared_joins(datasets, declared)
            joins, unmeasured = joined(pairs, list(pool.map(lambda each: measured(semantic, engine, args.schema, each), pairs)))
            found = unmeasured + [each for made in pool.map(lambda each: counted(engine, each), measures(args.schema, views.load(), datasets, joins)) for each in made]
        held, unlisted = listed(held)
        found += unlisted + (folder_gaps(inputs, held, not unlisted) if held else [])
        coverage = loaded("data-operations/scripts/capture_coverage.py")
        expected = coverage.families(files.ROOT.parent / "sources") if held else {}
        found += [each for place in held for each in uncaptured(place, coverage.missing(place, expected, datetime.now(timezone.utc)))]
        found += unread_inputs(declared_inputs, files.combined(files.ROOT / "load-jobs.yaml")["subpipelines"])
        if args.ask:
            site = feed.Site(args.ask, os.environ["AUTO_ONTOLOGY_TOKEN"])
            with concurrent.futures.ThreadPoolExecutor(args.at_once) as pool:
                found = list(pool.map(lambda each: asked(site, each, feed.Refused) if "question" in each and not each.get("within_declared_share") else each, found))
    except feed.Refused as error:
        sys.exit(f"Stopped: {error}")
    except Exception as error:  # a driver's message can hold the address
        sys.exit(f"Stopped ({type(error).__name__})")
    print(json.dumps(sorted(found, key=lambda each: (each["kind"], -each["missing"])), indent=1))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
