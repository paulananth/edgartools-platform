#!/usr/bin/env python3
"""Candidate pairs for `mdm steward join`: Securities only Form 4 records state that may be another Security of the company.

    PYTHONPATH=. python form4_duplicates.py --rules <Form 4 security reading> --positions <Form 4 silver spec> --out <private file>

A candidate is not proof. A pair is listed only where every record of the Security is a Form 4; its company has no other
Security made by Form 4 and exactly one other named Security, a common stock; every title its filings state names common
stock as `stock_of` in the reading tests it (no other instrument, no class or series); and the other Security names no
class. Source the read-only login's file first, so `DATA_URL` is never typed. It prints counts only."""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

FORM4 = "sec.ownership.security.v2"
CLASS = re.compile(r"\b(?:CLASS|CL|SERIES|SER)\b[\s.\-]*[A-Z0-9]\b|\s-\s*[A-Z]$", re.IGNORECASE)


def title_test(reading: dict):
    """Whether one title names common stock, by the substitutions the reading's `stock_of` makes."""
    def find(node):
        if isinstance(node, dict):
            if "stock_of" in node:
                return node["stock_of"]["choose"]["condition"]["equal"]["left"]["transform"]["transforms"]
            node = list(node.values())
        for child in node if isinstance(node, list) else []:
            if found := find(child):
                return found
        return None

    steps = find(reading)
    if not steps:
        raise ValueError("The reading states no stock_of")
    subs = [(re.compile(s["regex_replace"]["pattern"]), s["regex_replace"]["with"]) for s in steps if "regex_replace" in s]

    def names_stock(title: str) -> bool:
        said = (title or "").upper()
        for pattern, replacement in subs:
            said = pattern.sub(replacement, said)
        return said == "STOCK"

    return names_stock


def pick(held: dict, company_of: dict, issued: dict, securities: dict, titles: dict, names_stock) -> tuple[list, dict]:
    """`held`: {master: [(source, accession, cik)]} for every Security holding a Form 4; `issued`: {company: securities};
    `securities`: {master: (name, security type, title of class)}; `titles`: {accession: filed titles}."""
    form4_only = {m for m, records in held.items() if all(source == FORM4 for source, _, _ in records)}
    pairs, why = [], Counter()
    made = Counter(company_of.get(cik) for m in form4_only for cik in {cik for _, _, cik in held[m]})
    for master in sorted(form4_only):
        records = held[master]
        companies = {company_of.get(cik) for _, _, cik in records}
        if len(companies) != 1 or None in companies:
            why["no one company"] += 1
            continue
        if made[next(iter(companies))] > 1:  # two symbols may be two classes
            why["company has several Securities made by Form 4"] += 1
            continue
        others = [s for s in issued.get(next(iter(companies)), ())
                  if s not in form4_only and (securities.get(s, ("",))[0] or "").strip()]
        if len(others) != 1:
            why["company has no other named Security" if not others else "company has several other Securities"] += 1
            continue
        name, security_type, title = securities[others[0]]
        filed = [t for _, accession, _ in records for t in titles.get(accession, ())]
        if not (security_type == "Common Stock" or names_stock(title)):
            why["the other is not a common stock"] += 1
        elif any(CLASS.search((said or "").strip()) for said in (name, title)):
            why["the other names a class"] += 1
        elif not filed or not all(names_stock(t) and not CLASS.search(t) for t in filed):
            why["a filed title is not plain common stock"] += 1
        else:
            pairs.append([others[0], master])
    return pairs, {"securities made by Form 4 alone": len(form4_only), "pairs": len(pairs), "held out": dict(why)}


def read(positions_table: str) -> tuple:
    """What `pick` asks of the store, through the platform's own readers, under the login `DATA_URL` names."""
    from sqlalchemy import bindparam, text

    from bezalel.database_connections import store_engine
    from bezalel.mastering import links, reads
    from bezalel.mastering.store import blocks, open_store

    engine, silver_engine = store_engine("mdm"), store_engine("silver")
    store = open_store(engine)
    try:
        held = {master: [(source, *(json.loads(key)[:2] if source == FORM4 else (None, None))) for source, key in records]
                for master, records in reads.held_by(store, FORM4).items()}
        # Only the Securities made by Form 4 alone are asked about: their companies and their filed titles.
        alone = [records for records in held.values() if all(source == FORM4 for source, _, _ in records)]
        ciks = {cik for records in alone for _, _, cik in records}
        found = store.holders({"cik": ciks})
        companies = {e for e, kind in store.entity_types({e for _, _, e in found}).items() if kind == "company"}
        company_of = {value: str(entity) for _, value, entity in found if entity in companies}
        issued = defaultdict(set)
        with silver_engine.connect() as silver:
            for some in blocks(sorted(set(company_of.values()))):
                for link in links.around(silver, some, "ISSUED_BY"):
                    if any(period["valid_to"] is None for period in link["periods"]):
                        issued[link["target_id"].strip()].add(link["source_id"].strip())
            silver.rollback()  # no transaction stays open over a long read of the other store
            store.rollback()
            securities = {}
            for master, body in store.master_bodies(sorted({s for found in issued.values() for s in found})).items():
                if body.get("status") != "alias":
                    securities[str(master)] = tuple((body["fields"].get(n) or {}).get("value")
                                                    for n in ("name_of_issuer", "security_type", "title_of_class"))
            titles = defaultdict(set)
            wanted = text(f"select distinct accession_number, security_title from silver.{positions_table} "
                          "where line_table like 'non_derivative%' and accession_number in :ids"
                          ).bindparams(bindparam("ids", expanding=True))
            accessions = sorted({accession for records in alone for _, accession, _ in records})
            for some in [accessions[at:at + 200] for at in range(0, len(accessions), 200)]:  # by key, never a scan
                for accession, title in silver.execute(wanted, {"ids": some}):
                    titles[accession].add(title or "")
                silver.rollback()
    finally:
        store.close()
        engine.dispose()
        silver_engine.dispose()
    return held, company_of, issued, securities, titles


def main() -> int:
    from bezalel.rules import files

    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--rules", required=True, help="The assembled Form 4 security reading (ownership-security-sgml.yaml)")
    args.add_argument("--positions", required=True, help="The silver spec of the Form 4 lines (silver-line.yaml)")
    args.add_argument("--out", required=True, help="A private file for the pairs; never committed")
    args = args.parse_args()
    try:
        found = read(files.load(Path(args.positions))["table"])
    except Exception as error:  # a driver's message quotes the address, password included
        print(f"could not read the store: {type(error).__name__}")
        return 1
    pairs, report = pick(*found, title_test(files.load(Path(args.rules))))
    Path(args.out).write_text(json.dumps(pairs))
    Path(args.out).chmod(0o600)
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
