#!/usr/bin/env python3
"""Put the semantic views into a running AutoOntology: each domain's zone, worked query and metrics, the keys and joins the data bears out,
and the rules every answer keeps as one organization instruction.

Run from a checkout with the rules assembled:
  PYTHONPATH=. uv run --no-project --with pyyaml --with sqlalchemy --with 'psycopg[binary]' python <this file> <command> --auto-env <AutoOntology's .env>

  check   change nothing: what AutoOntology lacks, and which declared joins the data refuses
  apply   back up AutoOntology's own database, add what is missing, read it back
  save    back up AutoOntology's own database: everything it holds, enriched context included

A key is the one the store enforces. A join is measured on the store AutoOntology reads: the fewest leading columns of the parent's key that
are unique in the parent and that the child's rows find. Nothing is removed. Prints names and counts, never a value.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import importlib.util
import io
import itertools
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import sqlalchemy as sa

SKILLS = Path(__file__).resolve().parents[2]
BACKUPS = Path.home() / ".local/share/edgartools/auto-ontology-feed"
REACH = Decimal("0.9")  # the profiler's own bar for a link between two parts
COLOR = "#2563eb"


def loaded(name):
    path = SKILLS / f"auto-ontology/scripts/{name}.py"
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def declared(path):
    """The semantic views of every ark, each ark's part an Apache Ossie semantic model: {semantic_rules, semantic_joins, semantic_views}.
    The model's ai_context instructions are a rule every answer keeps; a relationship is a join; a dataset whose source is a query is a
    domain's worked query, with its instructions and its question (the first example); a metric on a table's dataset belongs to the
    domain its one group label names. A model that cannot be read whole is refused, naming its file and what is wrong."""
    import yaml
    from bezalel.rules import files

    rules, joins, views, named = [], [], {}, set()
    for part in files.part_files(path):
        def refuse(why):
            sys.exit(f"{part.name}: {why}")
        model, metrics = yaml.safe_load(part.read_text()), []
        context = model.get("ai_context") or {}
        if instructions := context if isinstance(context, str) else context.get("instructions"):
            rules.append(instructions)
        for each in model.get("relationships", []):
            if each["from_columns"] != each["to_columns"]:
                refuse(f"{each['name']} joins other columns on its two sides")
            joins.append({"child": each["from"], "parent": each["to"], "columns": each["from_columns"]})
        for dataset in model["datasets"]:
            if dataset["name"] in named:
                refuse(f"two datasets are named {dataset['name']}")
            named.add(dataset["name"])
            if isinstance(dataset["source"], str):
                context = dataset.get("ai_context") or {}
                if not context.get("examples"):
                    refuse(f"{dataset['name']} has no question")
                if len(" ".join(dataset["source"].split())) > SHOWN_SQL:
                    refuse(f"{dataset['name']} has a worked query over {SHOWN_SQL} characters, and the rest is never shown")
                views[dataset["name"]] = {"description": dataset["description"], "instructions": context["instructions"],
                                          "question": context["examples"][0], "sql": dataset["source"], "metrics": {}}
            else:
                table = ".".join(dataset["source"]["identifier"])
                metrics += [(metric, table) for metric in dataset.get("metrics", [])]
        for metric, table in metrics:
            labels = (metric.get("extended_metadata") or {}).get("group_labels", [])
            if len(labels) != 1 or labels[0] not in views:
                refuse(f"{metric['name']} names no one domain")
            views[labels[0]]["metrics"][metric["name"]] = {"description": metric["description"], "sql": f"SELECT {metric['expression']['sql']} FROM {table}"}
    return {"semantic_rules": rules, "semantic_joins": joins, "semantic_views": views}


def tables_of(view):
    """The (schema, table) pairs the view's SQL names, each once."""
    texts = [view["sql"], *(metric["sql"] for metric in view["metrics"].values())]
    return sorted({pair for text in texts for pair in re.findall(r"\b(?:FROM|JOIN)\s+(\w+)\.(\w+)", text)})


def declared_joins(inventory, extra):
    """[(child, parent, the leading columns of the parent's key the child has)] of the specs' parents and the declaration's own joins."""
    tables = {table["name"]: table for dataset in inventory for table in dataset["tables"]}
    made = [(name, table["parent"], list(itertools.takewhile({each["name"] for each in table["columns"]}.__contains__, tables[table["parent"]]["key"])))
            for name, table in tables.items() if table.get("parent")]
    return sorted(made + [(each["child"], each["parent"], each["columns"]) for each in extra])


def measure(engine, child, parent, columns):
    """The column that joins child to parent, or why none does: (column or None, reason, rows, rows found). A key names its record first and a line
    of it last, so only its leading columns are tried: two tables' line numbers match by chance."""
    one, other = (sa.table(name, *(sa.column(each) for each in columns), schema=schema) for schema, name in (child, parent))
    with engine.connect() as store:
        rows = store.execute(sa.select(sa.func.count()).select_from(one)).scalar_one()
        if not rows:
            return None, "the child holds no row", 0, 0
        best = (None, "no part of the parent's key is unique and found", rows, 0)
        for size in range(1, len(columns) + 1):
            part = columns[:size]
            groups = sa.select(sa.func.count().label("held")).select_from(other).group_by(*(other.c[each] for each in part)).subquery()
            if store.execute(sa.select(sa.func.max(groups.c.held))).scalar() != 1:
                continue
            same = sa.exists().where(*(other.c[each] == one.c[each] for each in part))
            found = store.execute(sa.select(sa.func.count()).select_from(one).where(same)).scalar_one()
            if found >= REACH * rows:
                if size > 1:
                    return None, "the join needs several columns, and AutoOntology's link holds one", rows, found
                return part[0], None, rows, found
            best = (*best[:3], max(best[3], found))
        return best


def located(readable, schema, table):
    """(schema, table) as the login reads it: in `schema`, else wherever it reads a table of that name (a withheld table's view)."""
    return (schema, table) if (schema, table) in readable else next((pair for pair in sorted(readable) if pair[1] == table), (schema, table))


def measured_joins(engine, schema, pairs):
    """[(((schema, child), (schema, parent)), what `measure` answers)] for each declared pair, each table where the login reads it."""
    with engine.connect() as store, store.connection.cursor() as cursor:
        readable = loaded("catalog-readers").readable(cursor)
    placed = [(located(readable, schema, child), located(readable, schema, parent)) for child, parent, _ in pairs]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        return list(zip(placed, pool.map(lambda each: measure(engine, *each[0], each[1][2]), zip(placed, pairs))))


def keyed(enforced, columns, schema):
    """The keys, a view taking the key of the table of its name in `schema` when it holds every column of it."""
    held = {}
    for place, table, column in columns:
        held.setdefault((place, table), set()).add(column)
    return {**{pair: enforced[schema, pair[1]] for pair, names in held.items()
               if (schema, pair[1]) in enforced and set(enforced[schema, pair[1]]) <= names}, **enforced}


def keys(engine, schemas):
    """{(schema, table): its primary key's columns, in order} as the store enforces them."""
    inspector = sa.inspect(engine)
    return {(schema, name): found["constrained_columns"] for schema in schemas
            for (_, name), found in inspector.get_multi_pk_constraint(schema=schema).items() if found["constrained_columns"]}


def catalog(cursor, database):
    """What AutoOntology holds: {(schema, table): (id, key)}, {(schema, table, column): (column id, its attribute's id)}, the links in its join paths."""
    cursor.execute("SELECT s.name, t.name, t.id, t.pk FROM catalog_table t JOIN catalog_schema s ON s.id = t.schema_id "
                   "JOIN catalog_database d ON d.id = s.database_id WHERE d.name = %s", (database,))
    tables = {(schema, name): (one, list(pk or [])) for schema, name, one, pk in cursor.fetchall()}
    cursor.execute("SELECT c.table_id, c.name, c.id, MIN(h.attribute_id) FROM catalog_column c LEFT JOIN column__has_attribute h ON h.column_id = c.id "
                   "GROUP BY c.table_id, c.name, c.id")
    place = {one: pair for pair, (one, _) in tables.items()}
    columns = {(*place[table], name): (one, attribute) for table, name, one, attribute in cursor.fetchall() if table in place}
    cursor.execute("SELECT column_id, attribute_id FROM column__semantic_fk WHERE use_in_join_paths")
    return tables, columns, set(cursor.fetchall())


def lacking(held, wanted_keys, joins):
    """What to write: ([(table id, key)], [(column id, attribute id)], [what AutoOntology has no place for])."""
    tables, columns, links = held
    new_keys = [(tables[pair][0], key) for pair, key in sorted(wanted_keys.items()) if pair in tables and tables[pair][1] != key]
    new_links, absent = [], []
    for child, parent, column in joins:
        source, target = columns.get((*child, column)), columns.get((*parent, column))
        if not source or not target or not target[1]:
            absent.append(f"{child[1]}.{column} to {parent[1]}")
        elif (source[0], target[1]) not in links:
            new_links.append((source[0], target[1]))
    return new_keys, new_links, absent


def put(connection, new_keys, new_links):
    """Write the keys and links in one transaction."""
    with connection.transaction(), connection.cursor() as cursor:
        cursor.executemany("UPDATE catalog_table SET pk = %s WHERE id = %s", [(key, one) for one, key in new_keys])
        cursor.executemany("INSERT INTO column__semantic_fk (column_id, attribute_id, use_in_join_paths) VALUES (%s, %s, true) "
                           "ON CONFLICT (column_id, attribute_id) DO UPDATE SET use_in_join_paths = true", new_links)


def title(domain):
    return domain.replace("_", " ").capitalize()


def wanted_views(views, held, terms):
    """The zones, worked queries and metrics of the declared views, each as the body its route takes; a metric sits on its table's term."""
    zones, analyses, metrics = {}, {}, {}
    for domain, view in views.items():
        named = tables_of(view)
        if gone := [".".join(pair) for pair in named if pair not in held]:
            raise SystemExit(f"{domain}: AutoOntology holds no {', '.join(gone)}")
        zones[title(domain)] = {"name": title(domain), "description": view["description"], "color": COLOR, "items": [held[pair][0] for pair in named]}
        analyses[view["question"]] = {"name": view["question"], "description": f"{title(domain)}: {view['description']}", "sql": view["sql"]}
        for name, metric in view["metrics"].items():
            if name in metrics:
                raise SystemExit(f"Two views name a metric {name}")
            [(schema, table)] = re.findall(r"\bFROM\s+(\w+)\.(\w+)", metric["sql"])
            if held[schema, table][0] not in terms:
                raise SystemExit(f"{name}: AutoOntology has no term for {schema}.{table}: compile it first")
            metrics[name] = {"name": name, "description": metric["description"], "expression": metric["sql"], "term_id": terms[held[schema, table][0]]}
    return zones, analyses, metrics


def present(cursor):
    """The names AutoOntology holds, with what a view would change: zones {name: (id, description, table ids)}, analyses, metrics."""
    cursor.execute("SELECT z.id, z.name, z.description, array_remove(array_agg(t.table_id), NULL) FROM zone z LEFT JOIN zone_target t ON t.zone_id = z.id GROUP BY z.id")
    zones = {name: (one, text, set(items)) for one, name, text, items in cursor.fetchall()}
    cursor.execute("SELECT a.id, a.name, a.description, q.sql_full_query FROM custom_analysis a LEFT JOIN custom_analysis__sql l ON l.analysis_id = a.id "
                   "LEFT JOIN sql_query q ON q.id = l.sql_query_id")
    analyses = {name: (one, text, sql) for one, name, text, sql in cursor.fetchall()}
    cursor.execute("SELECT a.id, a.name, a.description, a.expression, array_remove(array_agg(t.term_id), NULL) FROM sql_attribute a "
                   "LEFT JOIN sql_attribute__term t ON t.attribute_id = a.id GROUP BY a.id")
    metrics = {name: (one, text, sql, set(terms)) for one, name, text, sql, terms in cursor.fetchall()}
    return zones, analyses, metrics


def stale(wanted, have):
    """Each kind's bodies to send: {kind: [(id of the one to change or None, body)]}."""
    zones, analyses, metrics = wanted
    return {"zones": [(have[0].get(name, (None,))[0], body) for name, body in zones.items()
                      if have[0].get(name, (None, None, None))[1:] != (body["description"], set(body["items"]))],
            "custom-analyses": [(have[1].get(name, (None,))[0], body) for name, body in analyses.items()
                                if have[1].get(name, (None, None, None))[1:] != (body["description"], body["sql"])],
            "sql-attributes": [(have[2].get(name, (None,))[0], body) for name, body in metrics.items()
                               if have[2].get(name, (None, None, None, None))[1:] != (body["description"], body["expression"], {body["term_id"]})]}


def undeclared(wanted, have):
    """The ids of our worked queries no longer declared: ours, since its description starts with a declared view's name; another's
    is left alone."""
    zones, analyses, _ = wanted
    ours = tuple(f"{name}: " for name in zones)
    return [one for name, (one, text, _) in have[1].items() if name not in analyses and (text or "").startswith(ours)]


def mined(cursor):
    """The ids of the definitions AutoOntology's compile cut from query text: fragments that take a question's few places from the declared metrics."""
    cursor.execute("SELECT id FROM sql_attribute WHERE source = 'sql'")
    return [one for one, in cursor.fetchall()]


def owner(cursor, token):
    """The user id of the token's owner, which creating a zone must name."""
    cursor.execute('SELECT "referenceId" FROM frontend.apikey WHERE enabled AND start <> \'\' AND left(%s, length(start)) = start', (token,))
    found = {one for one, in cursor.fetchall()}
    if len(found) != 1:
        raise SystemExit("AutoOntology does not know the saved token's owner: run `catalog-feed-apply.py token` again")
    return found.pop()


SHOWN_SQL = 500  # the most of a worked query AutoOntology shows the model that writes queries
RULES = "Rules every answer keeps:"
PROMPTS = "/api/custom-prompts"


def filled(rules, engine):
    """The rules with each {schema.table.column} replaced by the values the store holds there: a code list is read, never typed."""
    def held(found):
        schema, table, name = found.groups()
        column = sa.column(name)
        query = sa.select(column).select_from(sa.table(table, column, schema=schema)).where(column.is_not(None)).distinct()
        with engine.connect() as connection:
            values = sorted(str(value) for value in connection.execute(query).scalars())
        if not values:
            sys.exit(f"{schema}.{table}.{name} holds no value: the rule that names it has nothing to say")
        return ", ".join(values)

    return re.sub(r"\{(\w+)\.(\w+)\.(\w+)\}", held, rules)


def unheld(views, engine):
    """One line for each metric that does not run on its table, or compares a column with a value the column does not hold."""
    found = []
    for name, metric in (each for view in views.values() for each in view["metrics"].items()):
        query = metric["sql"]
        table = query.rsplit(" FROM ", 1)[1]
        schema, _, plain = table.rpartition(".")
        try:
            with engine.connect() as connection:  # no row is read: the store checks the columns
                connection.exec_driver_sql(f"{query} WHERE 1 = 0").all()
        except sa.exc.DBAPIError:
            found.append(f"metric {name}: does not run on {table}")
            continue
        for column, one, several in re.findall(r"(\w+) (?:= '([^']*)'|(?:NOT )?IN \(([^)]*)\))", query):
            if column.upper() == "NOT":  # a list negated after a function names no column beside it
                continue
            asked = sa.column(column)
            held_in = sa.select(asked).select_from(sa.table(plain, asked, schema=schema or None)).where(asked.is_not(None)).distinct()
            with engine.connect() as connection:
                held = {str(value) for value in connection.execute(held_in).scalars()}
            found += [f"metric {name}: {table}.{column} holds no '{value}'"
                      for value in (re.findall(r"'([^']*)'", several) or [one]) if value not in held]
    return found


def rules_of(model):
    """The text of the one organization instruction: numbered lines, the rules every answer keeps as section 1 and each domain's own after.
    A declared list's line is `- rule` (1.1), or `  - detail` under it (1.1.1); one line alone is one rule. AutoOntology shows a question
    only the first 160 characters of a worked query's description, and an organization instruction whole."""
    sections = [("every_answer", "\n".join(model["semantic_rules"])), *((domain, view["instructions"]) for domain, view in model["semantic_views"].items())]
    lines = []
    for number, (name, text) in enumerate([each for each in sections if each[1].strip()], 1):
        lines.append(f"{number} {title(name)}")
        given = text.rstrip().split("\n")
        rule = detail = 0
        for line in given if len(given) > 1 or given[0].lstrip().startswith("- ") else [f"- {given[0]}"]:
            if line.startswith("- "):
                rule, detail = rule + 1, 0
                lines.append(f"{number}.{rule} {line[2:]}")
            elif line.startswith("  - ") and rule:
                detail += 1
                lines.append(f"{number}.{rule}.{detail} {line[4:]}")
            else:
                sys.exit(f"{name}: {line.strip()!r} is no rule of the list")
    return "\n".join(lines)


def instruction(rules, held):
    """[(the route to send it to, its text)] that leaves one organization instruction holding the rules every view keeps, as declared:
    the first of ours is changed or made, any other of ours emptied, and ours emptied when no rule is declared. AutoOntology puts every
    organization instruction into each question's prompt, an empty one left out; another's is left alone."""
    ours = [prompt for prompt in held if prompt["content"].startswith(RULES)]
    text = f"{RULES}\n\n{rules}" if rules else ""
    wanted = [text, *[""] * (len(ours) - 1)] if ours else [text] if text else []
    routes = [f"{PROMPTS}/{prompt['id']}" for prompt in ours] or [PROMPTS]
    return [(route, body) for route, body, prompt in zip(routes, wanted, ours or [None]) if prompt is None or prompt["content"] != body]


def send(site, kind, one, body, user):
    """Create it, or change the one held."""
    if one is None:
        site.call("POST", f"/api/{kind}", body | ({"created_by": user} if kind == "zones" else {}))
    else:
        site.call("PATCH" if kind == "zones" else "PUT", f"/api/{kind}/{one}", body)


def backup(env, container):
    """A whole copy of AutoOntology's own database, in a private folder."""
    BACKUPS.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = BACKUPS / f"database-{datetime.now():%Y-%m-%d-%H%M%S}.dump"
    try:
        file = open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600))
    except OSError:
        raise SystemExit("AutoOntology's database could not be backed up; nothing was written") from None
    try:
        with file:
            subprocess.run(["docker", "exec", container, "pg_dump", "-Fc", "-U", env["POSTGRES_USER"], env["POSTGRES_DATABASE"]],
                           stdout=file, stderr=subprocess.DEVNULL, timeout=300, check=True)
    except (OSError, subprocess.SubprocessError):
        path.unlink(missing_ok=True)
        raise SystemExit("AutoOntology's database could not be backed up; nothing was written") from None
    return path


OSSIE_EXPORT = ("semantic_model.yaml", "ontology.yaml", "mapping.yaml")


def snapshot(answer, folder):
    """Writes AutoOntology's Ossie export (a zip of its three documents) into the folder, each over the one before. An answer that is
    not that zip, lacks a document or holds anything else stops it before anything is written; each document is written whole, to a
    file beside it first, so a failure leaves the one before."""
    try:
        with zipfile.ZipFile(io.BytesIO(answer)) as archive:
            documents = {name: archive.read(name) for name in archive.namelist()}
    except zipfile.BadZipFile:
        sys.exit("AutoOntology's answer is not an Ossie export")
    if other := sorted(set(documents) - set(OSSIE_EXPORT)):
        sys.exit(f"AutoOntology's export holds {', '.join(other)}: a member is not one Ossie document")
    if lacking := [name for name in OSSIE_EXPORT if name not in documents]:
        sys.exit(f"AutoOntology's export lacks {', '.join(lacking)}")
    folder.mkdir(parents=True, exist_ok=True)
    for name in OSSIE_EXPORT:
        part = folder / f".{name}.part"
        part.write_bytes(documents[name])
        part.replace(folder / name)
    return [folder / name for name in OSSIE_EXPORT]


def exported(site):
    """AutoOntology's model as Apache Ossie, with its terms as an ontology and their mapping: the zip its export answers. Sent through
    the feed's site, which follows no redirect, so the token goes to the address given and nowhere else."""
    request = urllib.request.Request(f"{site.url}/api/model/export", json.dumps({"format": "ossie", "include_ontology": True}).encode(),
                                     {**site.headers, "Content-Type": "application/json"}, method="POST")
    try:
        with site.opener.open(request, timeout=300) as answer:
            return answer.read()
    except urllib.error.HTTPError as error:
        try:
            why = json.loads(error.read() or b"{}").get("detail") if error.code == 422 else None
        except (ValueError, AttributeError):
            why = None
        sys.exit(f"AutoOntology's model was not exported as Ossie: {why if isinstance(why, str) else f'HTTP {error.code}'}")
    except (OSError, ValueError) as error:
        sys.exit(f"AutoOntology's model was not exported as Ossie ({type(error).__name__})")
def placed(model, table, column, term, definition):
    """AutoOntology's native model with the column given its own attribute in the named term of its table, described by the rules'
    definition; the model given is left as it is. A table with no such term or column, or a column a term of it holds already, is
    refused by name: a column sits in one term of its table."""
    import copy
    import uuid

    schema, name = table.split(".", 1)
    held = {each["name"]: each for database in model["data_layer"]["databases"] for space in database["schemas"]
            if space["name"] == schema for each in space["tables"] if each["name"] == name}
    if name not in held:
        sys.exit(f"AutoOntology holds no table {table}")
    columns = {each["name"]: each["id"] for each in held[name]["columns"]}
    if column not in columns:
        sys.exit(f"{table} has no column {column}")
    made = copy.deepcopy(model)
    terms = [each for each in made["semantic_layer"]["terms"] if held[name]["id"] in each.get("represents", [])]
    for each in terms:
        if any(attribute["column_id"] == columns[column] for attribute in each.get("columns_attributes", [])):
            sys.exit(f"{column} is in the term {each['name']} already")
    [chosen] = [each for each in terms if each["name"] == term] or [None]
    if chosen is None:
        sys.exit(f"{table} has no term named {term}")
    chosen.setdefault("columns_attributes", []).append({
        "id": str(uuid.uuid4()), "name": " ".join(word.upper() if word == "id" else word.capitalize() for word in column.split("_")),
        "description": definition, "column_id": columns[column]})
    return made


def imported(site, document):
    """Imports a native model into AutoOntology adding what it lacks and replacing nothing; AutoOntology's answer."""
    import yaml

    request = urllib.request.Request(f"{site.url}/api/model/import?replace=false", yaml.safe_dump(document, sort_keys=False).encode(),
                                     {**site.headers, "Content-Type": "application/x-yaml"}, method="POST")
    try:
        with site.opener.open(request, timeout=600) as answer:
            return json.loads(answer.read() or b"{}")
    except urllib.error.HTTPError as error:
        try:
            detail = json.loads(error.read() or b"{}").get("detail") if error.code == 409 else None
            kinds = sorted({each["kind"] for each in detail["conflicts"]}) if isinstance(detail, dict) else []
        except (ValueError, AttributeError, KeyError, TypeError):
            kinds = []
        why = f"it already holds {', '.join(kinds)}" if kinds else f"HTTP {error.code}"
        sys.exit(f"AutoOntology refused the import ({why}); a refusal after the import committed leaves the attribute in: export and read it")
    except (OSError, ValueError) as error:
        sys.exit(f"AutoOntology's import did not answer ({type(error).__name__}): export and read whether the attribute is in")


def attributes(model):
    """Every column attribute of the model's terms, as (term, column id)."""
    return sorted((term["name"], each["column_id"]) for term in model["semantic_layer"]["terms"] for each in term.get("columns_attributes", []))


def placed_only(before, after, term, column_id):
    """Whether the model after a placement differs from the one before by that one attribute and nothing else among its attributes."""
    return set(attributes(after)) - set(attributes(before)) == {(term, column_id)} and set(attributes(before)) <= set(attributes(after))


def reader_url(path):
    [url] = [value for key, value in loaded("catalog-readers").load_env(path.expanduser()).items() if key.endswith("_DATABASE_URL")]
    return url


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "apply", "save", "place"))
    parser.add_argument("--auto-env", required=True, type=Path)
    parser.add_argument("--reader-env", required=True, type=Path, help="The reader login file the sources' URLs are in")
    parser.add_argument("--schema", default="silver", help="The schema the silver tables are imported under")
    parser.add_argument("--url", default=os.environ.get("AUTO_ONTOLOGY_URL"), help="AutoOntology's web address (AUTO_ONTOLOGY_URL)")
    parser.add_argument("--container", default="postgres", help="The container of AutoOntology's own database")
    parser.add_argument("--snapshot", type=Path, help="save: the folder AutoOntology's Ossie export is written into")
    parser.add_argument("--table", help="place: the table, schema.table")
    parser.add_argument("--column", help="place: the column to put in a term")
    parser.add_argument("--term", help="place: the term of that table the column belongs to")
    args = parser.parse_args(argv)
    if not args.url:
        parser.error("AutoOntology's address is not given: set AUTO_ONTOLOGY_URL or pass --url")
    from bezalel.rules import files, inventory

    feed, readers, verify = loaded("catalog-feed-apply"), loaded("catalog-readers"), loaded("catalog-auto-verify")
    try:
        model = declared(files.ROOT.parent / "destination/ontology/semantic-views.yaml")
        env = readers.load_env(args.auto_env.expanduser())
        if args.command == "save":
            print(f"Saved: {backup(env, args.container)}")
            if args.snapshot:
                if not feed.TOKEN.exists():
                    sys.exit("No token: run `catalog-feed-apply.py token` in your own terminal first")
                for path in snapshot(exported(feed.Site(args.url, feed.TOKEN.read_text().strip())), args.snapshot):
                    print(f"Written: {path}")
            return 0
        if args.command == "place":
            if not (args.table and "." in args.table and args.column and args.term):
                parser.error("place needs --table schema.table, --column and --term")
            if not feed.TOKEN.exists():
                sys.exit("No token: run `catalog-feed-apply.py token` in your own terminal first")
            name = args.table.split(".", 1)[1]
            defined = {each["name"]: each.get("definition") for dataset in inventory.build()["datasets"] for table in dataset["tables"]
                       if table["name"] == name for each in table["columns"]}
            if not defined.get(args.column):
                sys.exit(f"The rules define no column {args.column} of {name}")
            site = feed.Site(args.url, feed.TOKEN.read_text().strip())
            before = site.export()
            wanted = placed(before, args.table, args.column, args.term, defined[args.column])
            print(f"Backup: {backup(env, args.container)}", file=sys.stderr)
            imported(site, wanted)
            [column_id] = {each["column_id"] for term in wanted["semantic_layer"]["terms"] if term["name"] == args.term
                           for each in term["columns_attributes"]} - {column for term, column in attributes(before) if term == args.term}
            if placed_only(before, site.export(), args.term, column_id):
                print(f"Placed: {args.column} of {args.table} in {args.term}; no other attribute changed")
                return 0
            sys.exit(f"AutoOntology's attributes after the import differ from one {args.column} gained in {args.term}: restore the backup")
        url = reader_url(args.reader_env)
        engine = sa.create_engine(sa.make_url(url).set(drivername="postgresql+psycopg"), pool_size=8, max_overflow=0)
        pairs = declared_joins(inventory.build()["datasets"], model["semantic_joins"])
        measured = measured_joins(engine, args.schema, pairs)
        joins = [(child, parent, found[0]) for (child, parent), found in measured if found[0]]
        refused = [f"{child[1]} to {parent[1]}: {why} ({hits} of {rows} rows)" for (child, parent), (column, why, rows, hits) in measured if not column]

        if wrong := unheld(model["semantic_views"], engine):
            sys.exit("\n".join(wrong))

        def state():
            with verify.application(env) as own, own.cursor() as cursor:
                held = catalog(cursor, engine.url.database)
                enforced = keyed(keys(engine, sorted({schema for schema, _ in held[0]} | {args.schema})), held[1], args.schema)
                cursor.execute("SELECT c.table_id, MIN(r.term_id) FROM catalog_column c JOIN column__has_attribute h ON h.column_id = c.id "
                               "JOIN column_attribute__term r ON r.attribute_id = h.attribute_id GROUP BY c.table_id")
                wanted = wanted_views(model["semantic_views"], held[0], dict(cursor.fetchall()))
                cursor.execute("SELECT id, content FROM frontend.prompts")
                prompts = [{"id": one, "content": content or ""} for one, content in cursor.fetchall()]
                have = present(cursor)
                return (lacking(held, enforced, joins), stale(wanted, have), instruction(filled(rules_of(model), engine), prompts),
                        undeclared(wanted, have), mined(cursor))

        (new_keys, new_links, absent), bodies, rules, gone, cut = state()
        if args.command == "apply":
            if not feed.TOKEN.exists():
                sys.exit("No token: run `catalog-feed-apply.py token` in your own terminal first")
            token = feed.TOKEN.read_text().strip()
            site = feed.Site(args.url, token)
            with verify.application(env) as own, own.cursor() as cursor:
                user = owner(cursor, token)
            print(f"Backup: {backup(env, args.container)}", file=sys.stderr)
            with verify.application(env, writes=True) as own:
                put(own, new_keys, new_links)
            for kind, each in bodies.items():
                for one, body in each:
                    send(site, kind, one, body, user)
            for route, body in rules:
                site.call("POST" if route == PROMPTS else "PATCH", route, {"content": body})
            for one in gone:
                site.call("DELETE", f"/api/custom-analyses/{one}", {})
            for one in cut:
                site.call("DELETE", f"/api/sql-attributes/{one}", {})
            (new_keys, new_links, absent), bodies, rules, gone, cut = state()
    except feed.Refused as error:
        sys.exit(f"Stopped: {error}")
    except Exception as error:  # a driver's message can hold the address
        sys.exit(f"Stopped ({type(error).__name__})")
    left = {"keys_missing": len(new_keys), "joins_borne_out": len(joins), "joins_missing": len(new_links) + len(absent), "joins_refused": refused,
            **{f"{kind.replace('-', '_')}_missing": len(each) for kind, each in bodies.items()}, "instructions_missing": len(rules),
            "custom_analyses_not_declared": len(gone), "sql_attributes_cut_from_queries": len(cut)}
    print(json.dumps(left, indent=2))
    return 1 if any(left[each] for each in left if each.endswith("_missing")) else 0


if __name__ == "__main__":
    sys.exit(main())
