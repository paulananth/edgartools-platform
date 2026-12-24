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

Writes `<name>-<flavor>-csv.yaml` per member and `silver-<name>.yaml` per table. The silver column type is
measured over every row of the first member: BIGINT when every value is a whole number, DECIMAL(p,s) when every
value is a number with at most the measured digits, VARCHAR otherwise.

A date is stored as a date, never as text: DATE, or TIMESTAMP with a time, measured over every member. A doubt
(day or month first, a two-digit year) is settled by the column's own values, then by the other dates of the
table, then of the delivery; each one settled from another column is printed. What stays in doubt stops the
draft: `dates: {column_name: "%m/%d/%Y"}` states a format, and `not_dates: [column_name]` says a column holds no
date, each at the top level or on a table.
"""
import argparse
import csv
import datetime as dt
import fnmatch
import io
import re
import sys
import zipfile
from pathlib import Path

import yaml

sys.path.append(str(Path(__file__).resolve().parents[2] / "data-profiling" / "scripts"))
from profiling.date_formats import (ISO_TIME, STAND_INS, candidates, declarable, has_time, named_date, order,  # noqa: E402
                                    real_year, settle)

INTEGER = re.compile(r"^-?\d+$")
DECIMAL = re.compile(r"^-?\d+\.\d+$")


def parsed(value: str, form: str) -> dt.datetime | None:
    try:
        read = dt.datetime.strptime(value, form)
    except ValueError:
        return None
    if "%y" in form:  # the reader's century: 70 to 99 are 1900s
        read = read.replace(year=1900 + read.year % 100 if read.year % 100 >= 70 else 2000 + read.year % 100)
    return read if read.year >= 1000 else None


def iso_instant(value: str) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(value) if ISO_TIME.match(value) else None
    except ValueError:
        return None


def date_column(name: str, values: list[str], declared: str | None) -> dict | None:
    """What a column's values say about it as a date; None when it is not one.

    A date is never stored as text: a column that holds dates this cannot type stops the draft, and the plan says
    what it is under `dates` (its format) or `not_dates`."""
    stands = sorted({v.strip() for v in values if v.strip() in STAND_INS})
    filled = [v.strip() for v in values if v.strip() not in ("", *STAND_INS)]
    named = named_date(name)
    stop = SystemExit(f"{name}: holds dates this cannot type; state its format under `dates` in the plan, "
                      "or list it under `not_dates`")
    if declared:
        if not declarable(declared):
            raise SystemExit(f"{name}: the reader does not take the format {declared}")
        if not all(parsed(v, declared) for v in filled):
            raise SystemExit(f"{name}: not every value is a date written {declared}")
        years = [year for v in filled if real_year(year := parsed(v, declared).year)]
        kind = "TIMESTAMP WITH TIME ZONE" if "%z" in declared else "TIMESTAMP" if has_time(declared) else "DATE"
        return {"kind": kind, "formats": [declared], "orders": [o for o in [order(declared)] if o],
                "years": (min(years), max(years)) if years else None, "stands": stands, "declared": True}
    if not filled:
        if named:
            raise stop
        return None
    instants = [iso_instant(v) for v in filled]
    if all(instants) and len({i.tzinfo is None for i in instants}) == 1:
        years = [i.year for i in instants if real_year(i.year)]
        return {"kind": "TIMESTAMP WITH TIME ZONE" if instants[0].tzinfo else "TIMESTAMP", "formats": [],
                "orders": [], "years": (min(years), max(years)) if years else None, "stands": stands}
    reads = [{f: read for f in candidates(name) if (read := parsed(v, f))} for v in filled]
    if not all(reads):
        if named or any(instants):
            raise stop
        return None  # not every value is a date: an ordinary column
    used = [f for f in candidates(name) if any(f in r for r in reads)]
    zoned = {"%z" in f for r in reads for f in r}
    if any(instants) or len(zoned) > 1:
        raise stop  # one column cannot be both with and without a time zone, or both ISO and another timed spelling
    orders = [o for o in ("DMY", "MDY") if all(any(order(f) in (None, o) for f in r) for r in reads)]
    years = [read.year for r in reads for read in r.values() if real_year(read.year)]
    kind = "TIMESTAMP WITH TIME ZONE" if zoned == {True} else "TIMESTAMP" if any(map(has_time, used)) else "DATE"
    return {"kind": kind, "formats": used, "orders": orders, "years": (min(years), max(years)) if years else None,
            "stands": stands}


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


def reader(table: dict, header: list[str], names: dict[str, str], pattern: str, flavor: str, plan: dict, split_by: str,
           dates: dict[str, dict]) -> dict:
    columns = {plan["parent"]["name"]: {"text": {"path": plan["parent"]["header"], "path_mode": "member"}}}
    split = plan.get("flavor_column")
    if split and split_by:
        columns[split["name"]] = {"const": {"value": split["values"][split_by]}}
    columns["row"] = {"ordinal": {}}
    for head in header:
        if head != plan["parent"]["header"]:
            name = names[head]
            date = dates.get(name)
            if not date or not date["formats"]:  # not a date, or ISO with a time, read as written
                columns[name] = {"text": {"path": head, "path_mode": "member", "null_if": ["", *(date or {}).get("stands", [])]}}
            else:
                formats = date["formats"]
                columns[name] = {"date": {"path": head, "path_mode": "member", "kind": "calendar",
                                          "format": formats[0] if len(formats) == 1 else formats,
                                          **({"null_if": date["stands"]} if date["stands"] else {})}}
    columns["published"] = {"context": {"name": "published"}}
    return {
        "execution": {"profile": "source.read", "workers": 1, "max_artifacts": 512},
        "read": {
            "format": "tsv" if plan.get("delimiter") == "tab" else "csv", "container": "zip", "member": pattern, "encoding": ["utf-8", "windows-1252"],
            "on_wrong_width": "set_aside",
            "context": {"published": {"type": "text", "max_bytes": 64}},
            "tables": {table["name"]: {"each": "record", "key": keys(plan, split_by), "columns": columns}},
        },
        "pass": {"name": f"read_{table['name']}_{flavor}", "files": "*.zip", "units": {"each": "file"},
                 "context": {"published": {"fact": "published"}}},
    }


def spec(table: dict, header: list[str], names: dict[str, str], rows: list[list[str]], plan_wide: dict, flavored: bool,
         dates: dict[str, dict]) -> dict:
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
        if name in dates:
            kind, nullable = dates[name]["kind"], nullable or bool(dates[name]["stands"]) or dates[name]["empty"]
        columns.append({"name": name, "type": kind, "nullable": nullable,
                        "definition": definitions.get(name, f"TODO: {head}"), "source": head, "sensitivity": "none"})
    columns.append({"name": "published", "type": "TIMESTAMP WITH TIME ZONE", "nullable": False,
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


def read_dates(plan: dict, read: dict) -> dict:
    """Every table's date columns, from the values of all its members, each settled by the dates around it."""
    found = {}
    for table in plan["tables"]:
        declared = {**plan.get("dates", {}), **table.get("dates", {})}
        not_dates = {*plan.get("not_dates", []), *table.get("not_dates", [])}
        values: dict[str, list[str]] = {}
        for _, _, header, rows, names in read[table["name"]]:
            for i, head in enumerate(header):
                if head != plan["parent"]["header"]:
                    values.setdefault(names[head], []).extend(r[i] for r in rows)
        found[table["name"]] = {
            name: {**date, "empty": any(v.strip() == "" for v in column)}
            for name, column in values.items()
            if name not in not_dates and (date := date_column(name, column, declared.get(name)))}
    everywhere = [date for dates in found.values() for date in dates.values()]
    settled, unsettled = {}, []
    for table, dates in found.items():
        for name, date in dates.items():
            if date.get("declared") or not date["formats"]:
                continue
            nearby = [other for other in dates.values() if other is not date]
            formats, how, question = settle(date, nearby)
            if question:
                formats, how, question = settle(date, [o for o in everywhere if o is not date])
            if question:
                unsettled.append(f"{table}.{name}: {question}")
            elif how:
                print(f"{table}.{name}: read as {' or '.join(formats)} ({how})")
            settled[table, name] = formats
    if unsettled:
        raise SystemExit("\n".join(unsettled) + "\nState each format under `dates` in the plan.")
    for (table, name), formats in settled.items():
        found[table][name]["formats"] = formats
    return found


def draft(plan: dict, out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    written = []
    read: dict[str, list] = {}
    with zipfile.ZipFile(plan["zip"]) as archive:
        for table in plan["tables"]:
            for flavor, pattern in (table.get("members") or {"": table["member"]}).items():
                header, rows = read_member(archive, pattern, "\t" if plan.get("delimiter") == "tab" else ",")
                names = {h: {**plan.get("names", {}), **table.get("names", {})}.get(h, column_name(h)) for h in header}
                read.setdefault(table["name"], []).append((flavor, pattern, header, rows, names))
    all_dates = read_dates(plan, read)
    for table in plan["tables"]:
        dates, members = all_dates[table["name"]], read[table["name"]]
        for index, (flavor, pattern, header, rows, names) in enumerate(members):
            suffix = f"-{flavor}" if flavor else ""
            path = out / f"{table['name']}{suffix}-csv.yaml"
            path.write_text(yaml.safe_dump(reader(table, header, names, pattern, flavor, plan, flavor if len(members) > 1 else "", dates), sort_keys=False, width=120))
            written.append(path.name)
            if index == 0:
                path = out / f"silver-{table['name']}.yaml"
                path.write_text(yaml.safe_dump(spec(table, header, names, rows, plan, len(members) > 1, dates), sort_keys=False, width=120))
                written.append(path.name)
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
