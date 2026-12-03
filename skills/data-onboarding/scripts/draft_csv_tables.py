#!/usr/bin/env python3
"""Draft a reader and a silver spec for each CSV table of a ZIP delivery, from its header row and its values.

Configuration only: the output is YAML to review and complete by hand (definitions, names, links). It reads
a plan, never a source's code:

    source: <source code>
    zip: <a captured ZIP>
    delimiter: tab                    # optional: tab-separated members (the readers say `format: tsv`); comma by default
    tables:
    - name: <silver table, meaning of one row>
      definition: <one sentence>
      grain: <one row per ...>
      member: "*_Table_*.csv"          # one pattern; a flavor prefix is a `members` map instead
      members: {ia: "IA_*.csv", era: "ERA_*.csv"}
      names: {"Header As Written": column_name}      # overrides the drafted column name
      definitions: {column_name: "what it is"}       # `names` and `definitions` at the top level apply to every table
      links: [{columns: [fund_id], kinds: [fund_structure], source_code: ..., to_part: fund, source_key: fund_id}]

    draft_csv_tables.py --plan plan.yaml --out <folder>

A top-level `parent: {name, header, definition}` names the column every row carries to say which delivery
record it belongs to (its header in the files, its silver name and meaning).

A top-level `flavor_column: {name, definition, source, values: {ia: ..., era: ...}}` adds a column holding the
member's own value and puts it in the key of every table that has more than one member, since two members of one
parent record each number their rows from 1.

Writes `<name>-<flavor>-csv.yaml` per member and `silver-<name>.yaml` per table. Each value is read as text;
the silver column type is measured over every row of the first member: BIGINT when every value is a whole
number, DECIMAL(p,s) when every value is a number with at most the measured digits, VARCHAR otherwise.
"""
import argparse
import csv
import fnmatch
import io
import re
import zipfile
from pathlib import Path

import yaml

INTEGER = re.compile(r"^-?\d+$")
DECIMAL = re.compile(r"^-?\d+\.\d+$")


def column_name(header: str) -> str:
    """The header's words as a lower-case name: `%` is `percent`, other marks are separators."""
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", header.replace("%", " percent "))
    words = re.sub(r"[^a-z0-9]+", "_", spaced.lower()).strip("_")
    return f"item_{words}" if words[:1].isdigit() else words


def read_member(archive: zipfile.ZipFile, pattern: str, delimiter: str = ",") -> tuple[list[str], list[list[str]]]:
    found = [n for n in archive.namelist() if fnmatch.fnmatch(n, pattern)]
    if len(found) != 1:
        raise SystemExit(f"{pattern}: {len(found)} members match, need one")
    raw = archive.read(found[0])
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("windows-1252")
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    return rows[0], [row for row in rows[1:] if len(row) == len(rows[0])]


def measure(values: list[str]) -> tuple[str, bool]:
    """The silver type of a column's values and whether any is empty."""
    filled = [v.strip() for v in values if v.strip() != ""]
    nullable = len(filled) < len(values)
    if filled and all(INTEGER.match(v) for v in filled):
        return "BIGINT", nullable
    if filled and all(INTEGER.match(v) or DECIMAL.match(v) for v in filled):
        scale = max((len(v.split(".")[1]) for v in filled if "." in v), default=0)
        digits = max(len(v.lstrip("-").split(".")[0]) for v in filled)
        return f"DECIMAL({digits + scale + 4},{scale})", nullable
    return "VARCHAR", nullable


def keys(plan: dict, flavor: str) -> list[str]:
    """A row's place is its file's row number, so two members of one parent record need the flavor in the key."""
    split = plan.get("flavor_column")
    parent = plan["parent"]["name"]
    return [parent, split["name"], "row"] if split and flavor else [parent, "row"]


def reader(table: dict, header: list[str], names: dict[str, str], pattern: str, flavor: str, plan: dict, split_by: str) -> dict:
    columns = {plan["parent"]["name"]: {"text": {"path": plan["parent"]["header"], "path_mode": "member"}}}
    split = plan.get("flavor_column")
    if split and split_by:
        columns[split["name"]] = {"const": {"value": split["values"][split_by]}}
    columns["row"] = {"ordinal": {}}
    for head in header:
        if head != plan["parent"]["header"]:
            columns[names[head]] = {"text": {"path": head, "path_mode": "member", "null_if": [""]}}
    columns["published"] = {"context": {"name": "published"}}
    return {
        "execution": {"profile": "source.read", "workers": 1, "max_artifacts": 512},
        "read": {
            "format": "tsv" if plan.get("delimiter") == "tab" else "csv", "container": "zip", "member": pattern, "encoding": ["utf-8", "windows-1252"],
            "on_wrong_width": "set_aside",
            "limits": {"max_bytes": 33554432, "max_member_bytes": 33554432, "max_records": 100000},
            "context": {"published": {"type": "text", "max_bytes": 64}},
            "tables": {table["name"]: {"each": "record", "key": keys(plan, split_by), "columns": columns}},
        },
        "pass": {"name": f"read_{table['name']}_{flavor}", "files": "*.zip", "units": {"each": "file"},
                 "context": {"published": {"fact": "published"}}},
    }


def spec(table: dict, header: list[str], names: dict[str, str], rows: list[list[str]], plan_wide: dict, flavored: bool) -> dict:
    definitions = {**plan_wide.get("definitions", {}), **table.get("definitions", {})}
    columns = [
        {"name": plan_wide["parent"]["name"], "type": "VARCHAR", "nullable": False,
         "definition": plan_wide["parent"]["definition"], "source": plan_wide["parent"]["header"], "sensitivity": "none"},
        {"name": "row", "type": "BIGINT", "nullable": False,
         "definition": "The row's place among the file's rows, from 1.", "source": "the row's order in the file",
         "sensitivity": "none"},
    ]
    if plan_wide.get("flavor_column") and flavored:
        split = plan_wide["flavor_column"]
        columns.insert(1, {"name": split["name"], "type": "VARCHAR", "nullable": False,
                           "definition": split["definition"], "source": split["source"], "sensitivity": "none"})
    for index, head in enumerate(header):
        if head == plan_wide["parent"]["header"]:
            continue
        kind, nullable = measure([r[index] for r in rows])
        name = names[head]
        columns.append({"name": name, "type": kind, "nullable": nullable,
                        "definition": definitions.get(name, f"TODO: {head}"), "source": head, "sensitivity": "none"})
    columns.append({"name": "published", "type": "VARCHAR", "nullable": False,
                    "definition": "The end of the month the bulk file covers, from the run (an ISO 8601 instant).",
                    "source": "the run's published fact", "sensitivity": "none"})
    return {
        "table": table["name"], "definition": table["definition"], "grain": table["grain"], "columns": columns,
        "key": keys(plan_wide, "x" if flavored else ""),
        "links": [{"columns": [plan_wide["parent"]["name"]], "kinds": table["parent_kinds"],
                   "source_code": table["parent_source_code"], "to_part": table["parent_part"], "source_key": plan_wide["parent"]["name"]},
                  *table.get("links", [])],
        "time": {"as_of": "published", "as_at": "published", "event_time": None},
        "partition": ["published"],
        "load_mode": "upsert",
        "why": table["why"],
    }


def draft(plan: dict, out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    written = []
    with zipfile.ZipFile(plan["zip"]) as archive:
        for table in plan["tables"]:
            members = table.get("members") or {"": table["member"]}
            first = True
            for flavor, pattern in members.items():
                header, rows = read_member(archive, pattern, "\t" if plan.get("delimiter") == "tab" else ",")
                names = {h: {**plan.get("names", {}), **table.get("names", {})}.get(h, column_name(h)) for h in header}
                suffix = f"-{flavor}" if flavor else ""
                path = out / f"{table['name']}{suffix}-csv.yaml"
                path.write_text(yaml.safe_dump(reader(table, header, names, pattern, flavor, plan, flavor if len(members) > 1 else ""), sort_keys=False, width=120))
                written.append(path.name)
                if first:
                    path = out / f"silver-{table['name']}.yaml"
                    path.write_text(yaml.safe_dump(spec(table, header, names, rows, plan, len(members) > 1), sort_keys=False, width=120))
                    written.append(path.name)
                    first = False
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--plan", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    for name in draft(yaml.safe_load(Path(args.plan).read_text()), Path(args.out)):
        print(name)


if __name__ == "__main__":
    main()
