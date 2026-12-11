#!/usr/bin/env python3
"""Check Gold for data issues, read only, counts only: every view the Gold configuration renders exists, each dimension's
entity id is unique, each fact link resolves its declared share of the keys it was given once the keys the Set Aside table
holds back are left out, and no masked identifier is shown.

    uv run --extra mirror python skills/production-support/scripts/check_gold.py [--sample N]

Gold is read as the Gold analysis reader (`gold-analysis-reader.env`), the Set Aside table as the stores' reader
(`reader.env`). No value from the data is printed. Exit 0 when no finding, 1 when any.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "skills/data-operations/scripts"))


def links(config: dict) -> list[dict]:
    """Each fact link: its view, dimension key, the column its source key is shown in, its identifier and declared share."""
    found = []
    for item in config["objects"]:
        for link in item.get("links", []):
            role = link["role"]
            found.append({"view": item["name"].upper(), "key": f"{role}_KEY".upper(), "column": link["column"].upper(),
                          "renamed": f"{role}_SOURCE_KEY".upper(), "identifier": link.get("identifier"),
                          "share": Decimal(str(link["inclusion"])) if link.get("inclusion") is not None else Decimal(1)})
    return found


def resolution(given: int, unresolved: dict[str, int], held_back: set[str], share: Decimal) -> dict:
    """A link's measure: the keys given, those that resolve once the held-back keys leave the count, and whether that
    meets the declared share. `unresolved` is each unresolved key's row count."""
    out = sum(rows for key, rows in unresolved.items() if key in held_back or key.zfill(10) in held_back)
    in_scope = given - out
    resolved = in_scope - (sum(unresolved.values()) - out)
    return {"given": given, "held_back": out, "in_scope": in_scope, "resolved": resolved,
            "meets": in_scope == 0 or Decimal(resolved) >= share * in_scope}


def shown_identifiers(values: list[str], kinds: dict, mask: str) -> dict[str, tuple[int, int]]:
    """For each masked kind, (the tokens of `values` shaped like one, those that also pass its check digit), the mask left
    out. A token of digits only is left out: a nine-digit number (a ZIP+4, a firm number, an amount) is no sign. A check
    digit passes one shaped token in ten by chance, so a column of real identifiers passes nearly all its shaped tokens and
    a column of file names or words about one in ten."""
    counts = {name: [0, 0] for name in kinds}
    for value in values:
        if value is None or value == mask:
            continue
        for token in {value, *re.findall(r"[0-9A-Za-z*@#]+", value)}:
            upper = token.upper()
            if not any(ch.isalpha() for ch in upper) or len(set(upper)) < 2:
                continue
            for name, kind in kinds.items():
                reason = kind.refusal(upper)[1]
                if reason != kind.refusal_reason:  # shaped as the type: kept, or refused only for its check digit
                    counts[name][0] += 1
                    counts[name][1] += reason is None
    return {name: (shaped, valid) for name, (shaped, valid) in counts.items()}


def shown(shaped: int, valid: int) -> bool:
    """Identifiers shown, not chance: most of the shaped tokens pass the check digit."""
    return valid > 0 and valid * 2 > shaped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sample", type=int, default=20000, help="rows sampled from each text column for the identifier scan; a column the sample flags is read whole")
    args = parser.parse_args(argv)

    import load_jobs
    import readiness
    import snowflake.connector
    from sqlalchemy import text

    from edgar_warehouse.database_connections import store_engine

    from edgar_warehouse.gold import views
    from edgar_warehouse.mdm import identifier_types

    config = views.load()
    destination, mask = config["destination"], config["mask"]
    schema = f"{destination['database']}.{destination['schema']}"
    env = load_jobs.load_env(readiness.GOLD_READER)
    connection = snowflake.connector.connect(
        account=env["SNOWFLAKE_ACCOUNT"], user=env["SNOWFLAKE_USER"], authenticator="SNOWFLAKE_JWT",
        private_key_file=env["SNOWFLAKE_PRIVATE_KEY_FILE"], role=env["SNOWFLAKE_ROLE"], warehouse=env["SNOWFLAKE_WAREHOUSE"],
        login_timeout=60)
    findings, report = [], {}
    try:
        cur = connection.cursor()
        expected = {name.removesuffix(".sql").upper() for name in views.render_models(config)}
        present = {row[1].upper() for row in cur.execute(f"SHOW VIEWS IN SCHEMA {schema}").fetchall()}
        report["views"] = {"expected": len(expected), "present": len(present & expected), "missing": len(expected - present)}
        if expected - present:
            findings.append(f"{len(expected - present)} views missing")
        columns: dict[str, dict[str, str]] = {}
        for table, column, kind in cur.execute(
                f"select table_name, column_name, data_type from {destination['database']}.information_schema.columns "
                f"where table_schema = '{destination['schema'].upper()}'").fetchall():
            columns.setdefault(table, {})[column] = kind

        # Each dimension's entity id is one row.
        for view in sorted(v for v in present & expected if v.startswith("DIM_") and "ENTITY_ID" in columns.get(v, {})):
            repeated = cur.execute(f"select count(*) - count(distinct ENTITY_ID) from {schema}.{view}").fetchone()[0]
            if repeated:
                findings.append(f"{view}: {repeated} repeated entity ids")

        # Each link resolves its declared share of the keys given, the held-back keys left out.
        with store_engine("silver").connect() as store:
            held = {}
            for namespace, value in store.execute(text("select namespace, value from silver.set_aside")):
                held.setdefault(namespace, set()).add(value)
        report["links"] = {}
        for link in links(config):
            view_columns = columns.get(link["view"], {})
            column = link["column"] if link["column"] in view_columns and link["column"] != link["key"] else link["renamed"]
            if link["key"] not in view_columns or column not in view_columns:
                continue
            given = cur.execute(f"select count(*) from {schema}.{link['view']} where {column} is not null").fetchone()[0]
            unresolved = dict(cur.execute(
                f"select {column}, count(*) from {schema}.{link['view']} where {column} is not null "
                f"and {link['key']} = '{config['members']['unknown']}' group by 1").fetchall())
            measure = resolution(given, {str(k): n for k, n in unresolved.items()}, held.get(link["identifier"] or "", set()),
                                 link["share"])
            report["links"][f"{link['view']}.{link['key']}"] = {**measure, "share": str(link["share"])}
            if not measure["meets"]:
                findings.append(f"{link['view']}.{link['key']}: {measure['resolved']} of {measure['in_scope']} keys in scope "
                                f"resolve, declared {link['share']}")

        # No masked identifier is shown, in any text column or inside one.
        kinds = {name: kind for name, kind in identifier_types.load().items() if name in config["masked_identifiers"]}
        report["shown_identifiers"] = {}
        for view in sorted(present & expected):
            for column, kind in columns.get(view, {}).items():
                if kind != "TEXT":
                    continue
                read = f"select {column} from {schema}.{view} {{}}where {column} is not null"
                found = shown_identifiers([row[0] for row in cur.execute(
                    read.format(f"sample ({args.sample} rows) ")).fetchall()], kinds, mask)
                if any(shown(*counts) for counts in found.values()):
                    # A few shaped tokens in a sample can pass by chance: the whole column decides.
                    found = shown_identifiers([row[0] for row in cur.execute(read.format("")).fetchall()], kinds, mask)
                for name, (shaped, valid) in found.items():
                    if not valid:
                        continue
                    report["shown_identifiers"][f"{view}.{column}.{name}"] = {"shaped": shaped, "valid": valid,
                                                                               "shown": shown(shaped, valid)}
                    if shown(shaped, valid):
                        findings.append(f"{view}.{column}: {valid} of {shaped} {name}-shaped tokens pass its check digit")
    finally:
        connection.close()
    print(json.dumps({"findings": findings, **report}, indent=1, default=str))
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
