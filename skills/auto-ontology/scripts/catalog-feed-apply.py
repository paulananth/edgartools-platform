#!/usr/bin/env python3
"""Write the inventory's definitions into a running AutoOntology, or put a backup back; read back what it holds.

Run from a checkout with the rules assembled: PYTHONPATH=. uv run --no-project --with pyyaml python.

  token     sign in at hidden prompts and save an API token that expires (7 days by default) in a private file
  feed      save a backup, write the definitions `catalog-feed.py` plans, read them back
  restore   write a backup's descriptions back, read them back
  status    read only: what is out of date, and which parent tables the rules declare have no join

A `feed` or `restore` first clears the samples of every text column that holds a CUSIP: an edit sends a column's samples to the
embedding model, and no user sees a CUSIP. The backup file keeps them; a restore does not put them back.

Each description is its own edit, so nothing is added, removed or renamed. An edit saves its text before it refreshes the search
index, and only a table's or column's own index failure is answered as one: a term's, or that of a column's attribute, answers 200.
So a table or column is edited first and last, and when any edit fails every edit of the run stays in a pending file for the next run
to send again. When only a hidden one fails, AutoOntology's log alone shows it, and the same command with `--all` sends
its descriptions again.
An edit marks its term as generated and edited by the token's owner, which a restore does not undo. Prints counts and error types only.
"""

import argparse
import concurrent.futures
import copy
import getpass
import http.cookiejar
import importlib.util
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import yaml

PRIVATE = Path.home() / ".config/bezalel"
TOKEN = PRIVATE / "auto-ontology.token"
STATE = Path.home() / ".local/share/edgartools/auto-ontology-feed"
TRIES, AT_ONCE = 3, 6


class Refused(Exception):
    """AutoOntology did not do what was asked; the message holds no response body."""


def private(path, text, over=True):
    """Write a file only its owner can read. Written `over` another, the old one is whole until the new one is; else an existing one
    is refused."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    made, new = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.")  # this writer's own, its owner's only
    try:
        with os.fdopen(made, "w") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        (os.replace if over else os.link)(new, path)  # a link refuses a name that exists
    finally:
        Path(new).unlink(missing_ok=True)


class Stay(urllib.request.HTTPRedirectHandler):
    """Follow no redirect: the token and the password are for the address given. A redirect is then answered as an HTTP error."""

    def redirect_request(self, *args):
        return None


class Site:
    """The web application's public API, called as the token's owner."""

    def __init__(self, url, token=None):
        self.url, self.headers = url.rstrip("/"), {"Origin": url.rstrip("/")}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"
        self.opener = urllib.request.build_opener(Stay, urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, method, path, body, timeout=300):
        request = urllib.request.Request(self.url + path, json.dumps(body).encode(), {**self.headers, "Content-Type": "application/json"}, method=method)
        try:
            with self.opener.open(request, timeout=timeout) as answer:
                return answer.read().decode()
        except urllib.error.HTTPError as error:
            raise Refused(f"{method} {'/'.join(path.split('/')[:3])}: HTTP {error.code}") from None
        except (OSError, ValueError) as error:
            raise Refused(f"{method} {'/'.join(path.split('/')[:3])}: {type(error).__name__}") from None

    def export(self):
        return yaml.safe_load(self.call("POST", "/api/model/export", {"format": "auto_ontology"}))

    def edit(self, path, body):
        if self.parsed(self.call("PATCH", path, body, timeout=60)) is None:  # a node that is gone answers 200 and null
            raise Refused("PATCH: nothing has that id")

    @staticmethod
    def parsed(text):
        try:
            return json.loads(text)
        except ValueError:
            raise Refused("the answer is not JSON") from None


def descriptions(model):
    """({edit path: description} of the tables and columns, the same of the terms and column attributes) of an exported model."""
    tables = [table for database in model["data_layer"]["databases"] for schema in database["schemas"] for table in schema["tables"]]
    catalog = {f"/api/nodes/{each['id']}": each["description"] or "" for table in tables for each in (table, *table["columns"])}
    semantic = {}
    for term in model["semantic_layer"]["terms"]:
        semantic[f"/api/terms/{term['id']}"] = term["description"] or ""
        for each in term.get("columns_attributes", []):
            semantic[f"/api/terms/{term['id']}/column-attributes/{each['id']}"] = each["description"] or ""
    return catalog, semantic


def loaded(path):
    """The Python file at `path` as a module."""
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cusip_samples(model):
    """The edit path of each text column whose name says CUSIP, or with a sample that holds one or a US or Canadian ISIN, which
    contains one. AutoOntology takes no edit of another type's samples."""
    passes = loaded(Path(__file__).parents[2] / "data-profiling/scripts/profiling/identifiers.py").luhn_letter_values
    held = re.compile(r"(?<![0-9A-Za-z])(?:(?:US|CA)([0-9A-Z]{8}[0-9])[0-9]|([0-9A-Z*@#]{8}[0-9]))(?![0-9A-Za-z])")

    def holds(sample):
        return any(passes(isin or cusip) for isin, cusip in held.findall(str(sample).upper()))

    return [f"/api/nodes/{column['id']}" for database in model["data_layer"]["databases"] for schema in database["schemas"]
            for table in schema["tables"] for column in table["columns"]
            if column.get("sample_values") and re.search("char|text|json|string|variant|xml", column["type"].lower())
            and ("cusip" in column["name"].lower() or any(map(holds, column["sample_values"])))]


def clear(site, held, pending_file):
    """Clear the CUSIP samples the site holds. A column whose edit fails stays pending: its samples are gone, its index is not."""
    paths = cusip_samples(held)
    if paths:
        pending = json.loads(pending_file.read_text()) if pending_file.exists() else []
        private(pending_file, json.dumps(sorted({*pending, *paths})))
    for path in paths:
        site.edit(path, {"sample_values": []})
    if cusip_samples(site.export()):
        raise Refused("CUSIP samples are still held")
    return {"cusip_samples_cleared": len(paths)}


def write(site, wanted, held, pending_file, again=()):
    """Make the site, which holds `held`, hold the `wanted` model's descriptions; what it did and what differs when read back.
    The paths in `again` are sent though unchanged, which refreshes their index."""
    pending = {*again, *(json.loads(pending_file.read_text()) if pending_file.exists() else ())}
    have = descriptions(held)  # a pending item the wanted model lacks keeps its own text and is sent for its index
    want = [{path: text for path, text in holds.items() if path in pending} | part for holds, part in zip(have, descriptions(wanted))]
    everything, holding = want[0] | want[1], have[0] | have[1]
    catalog, semantic = ([path for path in part if path in holding and (part[path] != holding[path] or path in pending)] for part in want)
    if semantic and not catalog:  # terms alone would not show an index failure, so one table is sent as it is
        catalog = [path for path in want[0] if path in holding][:1]
    private(pending_file, json.dumps(catalog + semantic))  # what is not yet known to be written, should this run stop

    def edit(path):
        for _ in range(TRIES):
            try:
                site.edit(path, {"description": everything[path]})
                return None
            except Refused as error:
                refused = str(error)
        return refused

    if catalog and (refused := edit(catalog[0])):
        raise Refused(f"the first edit failed {TRIES} times: {refused}. Run the command again once that is fixed")
    with concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
        failed = {path for path, refused in zip(catalog[1:], pool.map(edit, catalog[1:])) if refused}
        failed |= {path for path, refused in zip(semantic, pool.map(edit, semantic)) if refused}
    if semantic and catalog and edit(catalog[0]):
        failed.add(catalog[0])
    left = {*catalog, *semantic} if failed else set()
    private(pending_file, json.dumps(sorted(left)))
    now = descriptions(site.export())
    read = now[0] | now[1]
    return {"tables_and_columns_edited": len(catalog), "terms_and_attributes_edited": len(semantic), "failed_edits": len(failed),
            "pending": len(left), "not_found": sum(path not in holding for path in everything),
            "differ_when_read_back": sum(read.get(path) != text for path, text in everything.items() if path in holding)}


def fed(model, inventory, schema):
    """The model with the Certified definitions in its terms, attributes, tables and columns; what the plan did not feed."""
    wanted, patches, report = loaded(Path(__file__).with_name("catalog-feed.py")).overlay(copy.deepcopy(model), inventory, schema)
    text = {patch["node_id"]: patch["description"] for patch in patches}
    for database in wanted["data_layer"]["databases"]:
        for one in database["schemas"]:
            for table in one["tables"]:
                for each in (table, *table["columns"]):
                    each["description"] = text.get(each["id"], each["description"])
    return wanted, report


def ours(model, inventory, schema):
    """The edit path of every description the plan feeds, changed or not: what it fills in a model that describes nothing."""
    blank = copy.deepcopy(model)
    tables = [table for database in blank["data_layer"]["databases"] for one in database["schemas"] for table in one["tables"]]
    terms = blank["semantic_layer"]["terms"]
    for each in [*tables, *(column for table in tables for column in table["columns"]), *terms,
                 *(attribute for term in terms for attribute in term.get("columns_attributes", []))]:
        each["description"] = None
    catalog, semantic = descriptions(fed(blank, inventory, schema)[0])
    return {path for path, text in (catalog | semantic).items() if text}


def joins(model):
    """({each (schema, table)}, {(from table, to table) of each join a question may use}) of an exported model. A column's link to another
    table's attribute is a join; AutoOntology keeps some links out of its join paths, and those are none."""
    tables, at = set(), {}
    for schema in (one for database in model["data_layer"]["databases"] for one in database["schemas"]):
        for table in schema["tables"]:
            tables.add((schema["name"], table["name"]))
            at |= {column["id"]: (schema["name"], table["name"]) for column in table["columns"]}
    column_of = {each["id"]: each.get("column_id") for term in model["semantic_layer"]["terms"] for each in term.get("columns_attributes", [])}
    used = [link for link in model["semantic_layer"]["semantic_fks"] if link["use_in_join_paths"]]
    ends = {(at.get(link["column_id"]), at.get(column_of.get(link["column_attribute_id"]))) for link in used}
    return tables, {pair for pair in ends if pair[0] != pair[1] and None not in pair}


def status(model, inventory, schema, pending):
    """What an exported model lacks: definitions, index refreshes, cleared samples, and the join of each table to the parent the rules declare."""
    wanted, report = fed(model, inventory, schema)
    have, want = (catalog | semantic for catalog, semantic in (descriptions(model), descriptions(wanted)))
    tables, joined = joins(model)
    declared = {(schema, table["name"]): (schema, table["parent"]) for dataset in inventory for table in dataset["tables"] if table.get("parent")}
    return {"definitions_out_of_date": sum(have[path] != text for path, text in want.items()), "not_imported": len(report["not_imported"]),
            "pending": len(pending), "cusip_samples": len(cusip_samples(model)), "joins_declared": len(declared),
            "joins_missing": sorted(child[1] for child, parent in declared.items() if (child, parent) not in joined),
            "tables": len(tables), "tables_no_join_reaches": len(tables - set().union(*joined))}


def mint(url, days):
    site = Site(url)
    email, password = input("AutoOntology email: ").strip(), getpass.getpass("Password (hidden): ")
    site.call("POST", "/api/auth/sign-in/email", {"email": email, "password": password})
    made = site.parsed(site.call("POST", "/api/api-tokens", {"name": "catalog-feed", "expires_in_days": days}))
    if not (isinstance(made, dict) and made.get("token")):
        raise Refused("the answer holds no token")
    private(TOKEN, made["token"])
    print(f"Token saved in {TOKEN}; it expires in {days} days")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://127.0.0.1:3000")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("token").add_argument("--days", type=int, default=7)
    feeding = commands.add_parser("feed")
    feeding.add_argument("--schema", required=True, help="The schema the Certified tables are imported under")
    feeding.add_argument("--all", action="store_true", help="Send every definition of ours, changed or not, which refreshes its search index")
    feeding.add_argument("--rules", type=Path, default=Path("install/rules"))
    reading = commands.add_parser("status")
    reading.add_argument("--schema", required=True, help="The schema the Certified tables are imported under")
    reading.add_argument("--rules", type=Path, default=Path("install/rules"))
    restoring = commands.add_parser("restore")
    restoring.add_argument("backup", type=Path)
    restoring.add_argument("--all", action="store_true", help="Send every description of the backup, changed or not, which refreshes its search index")
    args = parser.parse_args(argv)
    try:
        if args.command == "token":
            mint(args.url, args.days)
            return 0
        if not TOKEN.exists():
            sys.exit("No token: run `token` in your own terminal first")
        site, place = Site(args.url, TOKEN.read_text().strip()), urlsplit(args.url).netloc.replace(":", "-")
        wanted = json.loads(args.backup.read_text()) if args.command == "restore" else None
        held = site.export()
        pending_file = STATE / f"pending-{place}.json"
        if args.command == "status":
            from bezalel.rules import inventory

            found = status(held, inventory.build(args.rules)["datasets"], args.schema,
                           json.loads(pending_file.read_text()) if pending_file.exists() else [])
            print(json.dumps(found, indent=2))
            return 1 if any(found[each] for each in ("definitions_out_of_date", "not_imported", "pending", "cusip_samples", "joins_missing")) else 0
        backup = STATE / f"backup-{place}-{datetime.now():%Y-%m-%d-%H%M%S-%f}.json"
        private(backup, json.dumps(held), over=False)
        print(f"Backup: {backup}", file=sys.stderr)
        done, again = {}, ()
        if args.command == "restore" and args.all:
            catalog, semantic = descriptions(wanted)
            again = {*catalog, *semantic}
        if args.command == "feed":
            from bezalel.rules import inventory

            datasets = inventory.build(args.rules)["datasets"]
            wanted, report = fed(held, datasets, args.schema)
            again = ours(held, datasets, args.schema) if args.all else ()
            done = {"certified": len(report["certified"]), "not_imported": len(report["not_imported"]),
                    "not_certified": len(report["not_certified"])}
        done |= clear(site, held, pending_file)
        done |= write(site, wanted, held, pending_file, again)
    except Refused as error:
        sys.exit(f"Stopped: {error}")
    print(json.dumps(done, indent=2))
    if done["terms_and_attributes_edited"]:
        print("Not complete until AutoOntology's log since this run began holds no `Failed to refresh` line", file=sys.stderr)
    return 1 if any(done.get(each) for each in ("pending", "not_imported", "not_found", "differ_when_read_back")) else 0


if __name__ == "__main__":
    sys.exit(main())
