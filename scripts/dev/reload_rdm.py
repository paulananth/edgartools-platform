"""Reload the RDM database from the published code sets.

`rules/reference/published/<set>/<version>/` keeps a version's codes, labels and crosswalk (canonical.jsonl)
and its sha256 (pin.json), but not the code set's own words or where its codes came from. Those are in
WORDS below, each taken from the draft that first made the set (its ticket or draft script), and in
skills/data-operations/SKILL.md ("RDM code sets and their sources").

For each version, in order: draft it from its canonical rows, approve it, publish it into a temporary
folder, and refuse unless the published bytes equal the repository's file and its pin. Nothing is written
into the repository. A version RDM already holds is left alone.

    uv run python scripts/dev/reload_rdm.py            # the loader file's data database URL, never printed

A new version of a published code set is drafted from its newest published rows plus the added codes
(each a row in the published shape: code, label, definition, parent_code, level, properties), for
`bezalel rdm draft --file`; a code already held is refused. Reload first, so the version it
supersedes is in RDM for `rdm diff`:

    uv run python scripts/dev/reload_rdm.py next <code set> <version> --add <codes.yaml> --out <draft.yaml>
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

from bezalel.control_contract import Blocked
from bezalel.database_connections import store_engine
from bezalel.rdm.store import RDM
from bezalel.rules import files

ROOT = Path(__file__).resolve().parents[2]
PUBLISHED = files.ROOT / "reference" / "published"
RELOAD = "load rdm use skills (operator, 2026-11-03, ticket 189)"

# Per code set: the words that never change, and per version who made it, from what, and the words
# the operator first approved it with (None where the ticket records "approved" without them).
WORDS = {
    "sec-place-types": dict(
        name="EDGAR place types",
        definition="The four kinds of place an EDGAR state or country code can be, which a place code "
                   "crosswalks to as a broad match.",
        authority="SEC EDGAR state and country codes", ticket="profiling 02",
        versions={"1": ("claude/data-profiling (profiling ticket 02)",
                        "Ticket 02's last step needs your approval. Approved")}),
    "sec-place-codes": dict(
        name="EDGAR state and country codes",
        definition="The codes a filer writes for its state or country of incorporation and of each address",
        authority="SEC EDGAR state and country codes, as the SEC's submissions carry them", ticket="profiling 02",
        usage=[("mdm", "company", "state_of_incorporation", "upper_trimmed"),
               ("source", "sec.submissions.company", "stateOfIncorporation", "exact"),
               ("source", "sec.submissions.company", "addresses.stateOrCountry", "exact"),
               ("source", "sec.submissions.company", "addresses.countryCode", "exact")],
        hints=[("meaning", "A US state or territory reads as its postal code; X1 is the United States with no state; XX is unknown"),
               ("use_when", "Turning a filer's state or country code into an ISO 3166 jurisdiction (the iso-3166 crosswalk)"),
               ("avoid_when", "Judging a place by its label alone: labels are SEC's own spellings")],
        versions={"1": ("claude/data-profiling (profiling ticket 02)",
                        "Ticket 02's last step needs your approval. Approved")}),
    "sec-ownership-transaction-codes": dict(
        name="Form 4 transaction codes",
        definition="The code an insider writes for the character of each transaction reported on Form 4 "
                   "(Table I column 3, Table II column 4) and Form 5",
        authority="SEC Form 4 General Instruction 8, Transaction Codes (form4.pdf, sha256 275cfc91..., read 2026-10-13)",
        ticket="profiling 07",
        usage=[("source", "sec.ownership", "transactionCoding.transactionCode", "exact")],
        hints=[("meaning", "One letter for the kind of transaction: P a purchase, S a sale, A an award, M an exercise "
                           "of an exempt derivative, F shares withheld for tax, G a gift, J other (described in a footnote)"),
               ("use_when", "Telling trades (P, S) from awards, exercises and gifts in insider transactions"),
               ("avoid_when", "Reading K alone: the SEC asks for K beside the code that describes the transaction (S/K, P/K)")],
        versions={"1": ("claude/data-onboarding (profiling ticket 07)", None)}),
    "openfigi-country-composite": dict(
        name="OpenFIGI country composite codes",
        definition="The countries whose ISINs OpenFIGI answers with the country's own composite exchange code, "
                   "with the share of found ISINs that carry it.",
        authority="OpenFIGI mapping answers, measured on the local OpenFIGI capture", ticket="120",
        versions={"1": ("claude (ticket 120)", "approved in the operator's words (ticket 120)")}),
    "iso-10383-mic": dict(
        name="ISO 10383 market identifier codes",
        definition="Every active ISO 10383 market identifier code: operating MICs and the segments under them, "
                   "with ISO's market name; OpenFIGI's exchange code is a crosswalk where OpenFIGI gave one.",
        authority="ISO 10383 market identifier codes (ISO capture), with OpenFIGI's own exchange-code answers",
        ticket="138",
        versions={"1": ("claude (ticket 138)", "the operator's rulings of 2026-10-26, recorded under the standing "
                                                "rule \"auto merge and not ask for approval\"")}),
    "sec-cover-exchange": dict(
        name="SEC cover exchange wordings",
        definition="Each exchange a registration statement's or prospectus's cover names for a listed class, as written "
                   "(upper case, trimmed), and the ISO 10383 MIC it names.",
        authority="SEC registration statement and prospectus covers (silver registration_offering, prospectus_offering), "
                  "mapped to ISO 10383", ticket="company phase 2, 04",
        usage=[("silver", "registration_offering", "exchange", "upper_trimmed"),
               ("silver", "prospectus_offering", "exchange", "upper_trimmed")],
        hints=[("meaning", "The Trading Venue a cover names: its MIC, and through iso-10383-mic's parent the operating MIC."),
               ("use_when", "Resolving a registration or prospectus ticker among the Securities that share it."),
               ("avoid_when", "A wording this set lacks: the row is Set Aside as exchange not mapped, never guessed.")],
        versions={"1": ("claude (company phase 2, ticket 04)", "yes")}),
    "sec-sic-codes": dict(
        name="SEC SIC codes",
        definition="The Standard Industrial Classification codes the SEC's company submissions carry, each with "
                   "its one description; 0000 is kept invalid: no SIC code assigned.",
        authority="SEC company submissions (captured), SEC's SIC code descriptions", ticket="129",
        versions={"1": ("claude (ticket 129)", "Approve version 1 (Recommended)")}),
    "financial-line-items": dict(
        name="Financial line items",
        definition="The standard line items silver keeps for each company and annual period, each chosen from the "
                   "concepts a filer reports, in the order the line-item map gives.",
        authority="internal", ticket="46",
        usage=[("silver", "company_line_item", "line_item", "exact")],
        hints=[("meaning", "A code's property `period`: duration (a flow over the year) or instant (a balance at its end)."),
               ("use_when", "Naming a standard financial figure of a company and year; its crosswalk names the "
                            "reported concepts it can come from.")],
        versions={"1": ("claude (ticket 46)", "Yes, code set + crosswalk (Recommended)"),
                  "2": ("claude (data-gaps ticket 37)", "auto merge and not ask for approval (operator, 2026-10-17)")}),
    "corporate-tax-rates": dict(
        name="Statutory corporate income tax rates",
        definition="Each jurisdiction's combined central and sub-central statutory corporate income tax rate for "
                   "each year, as the OECD publishes it, in percent of taxable income.",
        authority="OECD Corporate Tax Statistics (dataflow OECD.CTP.TPS, DSD_TAX_CIT@DF_CIT 2.0)", ticket="133",
        usage=[("other", "company measures", "ROIC tax rate", "exact")],
        hints=[("meaning", "A statutory corporate income tax rate: central plus sub-central, before incentives"),
               ("use_when", "ROIC needs a tax rate and the filer's effective rate is not meaningful (pretax income "
                            "zero or negative, or the rate outside 0 to 100 percent)"),
               ("avoid_when", "A filer's own effective rate is meaningful; use that instead")],
        versions={"1": ("Claude (company-financials, ticket 133)", None)}),
    "mdm-relationship-types": dict(
        name="MDM relationship types",
        definition="The relationship types MDM masters, each with the rules it runs by; its capacities are its child codes.",
        authority="internal", ticket="132",
        usage=[("mdm", "relationship", "type", "exact")],
        hints=[("meaning", "A type's properties: from and to (the kinds at each end), from_profile and to_profile, "
                           "hierarchy, cycles, one_parent, one_target, ultimate_parent and ultimate_type, keeps_start, ends_parent_links.")],
        versions={"7": ("claude (data-modeling, hosted-adv-private-fund-ingestion ticket 01)",
                        "Publish v7 as worded (Recommended)")}),
    "iso-4217-currencies": dict(
        name="ISO 4217 currencies",
        definition="The currency and fund codes of ISO 4217, each with its name, numeric code and minor units; the testing "
                   "code and the no-currency code are kept invalid.",
        authority="ISO 4217, as its maintenance agency publishes the current list (list one)", ticket="38",
        usage=[("silver", "any table", "currency", "exact")],
        hints=[("meaning", "A currency or fund code; the two codes XTS and XXX are invalid (testing, no currency)."),
               ("use_when", "Naming the currency of an amount, or the currency a country uses (the iso-3166-countries crosswalk).")],
        versions={"1": ("claude (data-profiling CODE-SETS, tickets 37 and 38)", "Complete the ISO sets (operator, 2026-12-03)")}),
    "iso-3166-countries": dict(
        name="ISO 3166-1 countries and UN M49 regions",
        definition="The ISO 3166-1 alpha-2 country codes, grouped under the UN M49 sub-region and region, each crosswalked to "
                   "the currencies its entry in the ISO 4217 list names.",
        authority="ISO 3166-1 alpha-2 codes as the UN Statistics Division's M49 overview lists them; Taiwan, which that list omits, "
                  "is added and marked", ticket="38",
        usage=[("silver", "any table", "country", "exact")],
        hints=[("meaning", "A country or area by its ISO alpha-2 code; the five regions and 17 sub-regions are its parents; its crosswalk names the currencies it uses."),
               ("avoid_when", "Reading a label as ISO's own spelling: labels are the UN's.")],
        versions={"1": ("claude (data-profiling CODE-SETS, tickets 37 and 38)", "Complete the ISO sets (operator, 2026-12-03)")}),
    "itu-e164-calling-codes": dict(
        name="ITU-T E.164 country calling codes",
        definition="The country calling codes the ITU assigns under Recommendation ITU-T E.164: the digits that follow the plus "
                   "sign of an international telephone number, each crosswalked to the ISO 3166-1 countries and areas that use it.",
        authority="ITU-T Recommendation E.164, list of assigned country codes in numerical order, as the annex to ITU "
                  "Operational Bulletin No. 1114 gives it (position on 15 December 2016)", ticket="phone and date fixes (06)",
        hints=[("meaning", "A calling code of one to three digits. A shared code (1, 7, 39, 599) lists each country that uses it, "
                           "and a global service (800, 808, 870 to 883, 888, 979, 991) names none."),
               ("avoid_when", "Taking a calling code to name one country: four codes are shared. Spare and reserved codes are not held.")],
        versions={"1": ("claude (universal-codes skill)", "Approved don't ask permission for reference data load")}),
    "entity-types": dict(
        name="Entity types",
        definition="The types of entity MDM knows. An entity type that holds golden records has its merge rules; the "
                   "others label held-back records with the entity type they probably are.",
        authority="internal", ticket="data-gaps 23",
        usage=[("mdm", "master", "kind", "exact")],
        hints=[("meaning", "An entity type's property golden_records says whether MDM holds golden records of it.")],
        versions={"1": ("claude (data-gaps ticket 23)", "ref_entity_types (Recommended)")}),
}
# Crosswalk targets must be held before the set that points at them.
ORDER = ["sec-place-types", "sec-place-codes", "sec-ownership-transaction-codes", "openfigi-country-composite",
         "iso-10383-mic", "iso-4217-currencies", "iso-3166-countries", "itu-e164-calling-codes", "sec-cover-exchange", "sec-sic-codes", "financial-line-items", "corporate-tax-rates",
         "entity-types", "mdm-relationship-types"]
CODE_KEYS = ("code", "label", "definition", "parent_code", "valid_from", "valid_to", "status", "invalid_reason",
             "value", "unit", "properties")


def draft_of(code_set: str, version: str, rows: list[dict], supersedes: str | None) -> dict:
    parents = {r["code"]: r["parent_code"] for r in rows}

    def depth(code):
        return 1 if parents[code] is None else 1 + depth(parents[code])

    levels = sorted({(depth(r["code"]), r["level"]) for r in rows if r.get("level")})
    codes = []
    for r in rows:
        code = {k: r[k] for k in CODE_KEYS if k in r}
        for k in ("valid_from", "valid_to"):
            if isinstance(code.get(k), str):
                code[k] = date.fromisoformat(code[k])
        codes.append(code)
    return dict(
        codes=codes,
        levels=[{"depth": d, "name": n} for d, n in levels],
        labels=[{"code": r["code"], "language": lang, "kind": kind, "label": label, "source": "published file"}
                for r in rows for lang, kind, label in r["labels"]],
        crosswalk=[{"from_code": r["code"], "to_set": s, "to_version": v, "to_code": c, "match_type": m}
                   for r in rows for s, v, c, m in r["crosswalk"]])


def next_draft(code_set: str, version: str, added: list[dict]) -> dict:
    """The draft of a new version: the newest published version's rows plus the added codes."""
    previous = max(WORDS[code_set]["versions"], key=int)
    folder = PUBLISHED / code_set / previous
    data = (folder / "canonical.jsonl").read_bytes()
    if hashlib.sha256(data).hexdigest() != json.loads((folder / "pin.json").read_text())["sha256"]:
        raise Blocked(f"{code_set} {previous}: the repository's file is not its pin")
    rows = [json.loads(line) for line in data.decode().splitlines()]
    if refused := sorted({r["code"] for r in added} & {r["code"] for r in rows}):
        raise Blocked(f"already held in {code_set} {previous}: {refused}")
    rows += [{"labels": [["en", "preferred", r["label"]]], "crosswalk": [], "parent_code": None, **r} for r in added]
    words = WORDS[code_set]
    return {"code_set": {"code_set": code_set}, "version": version, "supersedes": previous,
            "created_by": "claude (scripts/dev/reload_rdm.py next)",
            "evidence": {"supersedes": f"rules/reference/published/{code_set}/{previous}",
                         "added": [r["code"] for r in added]},
            "usage": [dict(zip(("store", "object", "field", "match"), u)) for u in words.get("usage", ())],
            "hints": [dict(zip(("kind", "text"), h)) for h in words.get("hints", ())],
            **draft_of(code_set, version, rows, previous)}


def held(rdm: RDM, code_set: str, version: str, pin: str) -> bool:
    """Whether the store holds this version published as its pin; a version held any other way stops the reload."""
    try:
        row = rdm.version(code_set, version)
    except Blocked:
        return False
    if row["status"] != "published" or row["sha256"] != pin:
        raise Blocked(f"{code_set} {version} is held but not published as its pin: drop the rdm schema and reload "
                      "(init runbook, step 4)")
    return True


def progress(run_id: str | None):
    """Report each code set's state to a hosted clear run; without one, say nothing."""
    if not run_id:
        return lambda code_set, state: None
    from bezalel.hosted_store_clear_progress import record_unit, set_step_state, set_step_total, snapshot

    set_step_total(run_id, "rdm", len(ORDER))
    set_step_state(run_id, "rdm", "running")

    def report(code_set: str, state: str) -> None:
        # A run started again meets the sets it completed: their record stands, since a completed unit never moves back,
        # and a failure on one is the step's.
        if snapshot(run_id)["steps"]["rdm"]["units"].get(code_set) != "completed":
            record_unit(run_id, "rdm", code_set, state)
        elif state == "failed":
            set_step_state(run_id, "rdm", "failed")

    return report


def main(progress_run_id: str | None = None) -> int:
    report = progress(progress_run_id)
    rdm = RDM(store_engine("rdm"))
    done = []
    for code_set in ORDER:
        report(code_set, "running")
        try:
            done += reload(rdm, code_set)
        except Exception:
            report(code_set, "failed")
            raise
        report(code_set, "completed")
    print(f"{len(done)} versions reloaded")
    return 0


def reload(rdm, code_set: str) -> list[tuple]:
    """Draft, approve and publish each version of one code set that the store does not hold."""
    words = WORDS[code_set]
    done = []
    previous = None
    versions = sorted(words["versions"], key=int)
    pins = {v: json.loads((PUBLISHED / code_set / v / "pin.json").read_text())["sha256"] for v in versions}
    newest_held = next((v for v in reversed(versions) if held(rdm, code_set, v, pins[v])), None)
    if newest_held:  # publishing a version removes the one before it, so none before the newest held is drafted again
        previous, versions = newest_held, versions[versions.index(newest_held) + 1:]
    for version in versions:
        folder = PUBLISHED / code_set / version
        data = (folder / "canonical.jsonl").read_bytes()
        pin = pins[version]
        if hashlib.sha256(data).hexdigest() != pin:
            raise Blocked(f"{code_set} {version}: the repository's file is not its pin")
        created_by, first_words = words["versions"][version]
        rows = [json.loads(line) for line in data.decode().splitlines()]
        body = draft_of(code_set, version, rows, previous)
        rdm.draft({"code_set": code_set, "name": words["name"], "definition": words["definition"],
                   "authority": words["authority"], "steward": "operator"},
                  version, body.pop("codes"), created_by=created_by, supersedes=previous,
                  evidence={"reloaded_from": f"rules/reference/published/{code_set}/{version}",
                            "sha256": pin, "ticket": words["ticket"], "codes": len(rows),
                            "first_approved": first_words or "recorded in the ticket"},
                  usage=[dict(zip(("store", "object", "field", "match"), u)) for u in words.get("usage", ())],
                  hints=[dict(zip(("kind", "text"), h)) for h in words.get("hints", ())], **body)
        rdm.approve(code_set, version, by="operator", words=RELOAD)
        with tempfile.TemporaryDirectory() as scratch:
            published = rdm.publish(code_set, version, out=Path(scratch))
            again = (Path(scratch) / code_set / version / "canonical.jsonl").read_bytes()
        if again != data or published["sha256"] != pin:
            raise Blocked(f"{code_set} {version} reloaded to other bytes than its pin; stopped")
        done.append((code_set, version, len(rows)))
        previous = version
        print(f"{code_set} {version}: {len(rows)} codes, sha256 equals its pin")
    return done


if __name__ == "__main__":
    if sys.argv[1:2] == ["next"]:
        import argparse

        import yaml

        parser = argparse.ArgumentParser(prog="reload_rdm.py next")
        parser.add_argument("code_set")
        parser.add_argument("version")
        parser.add_argument("--add", required=True, type=Path)
        parser.add_argument("--out", required=True, type=Path)
        args = parser.parse_args(sys.argv[2:])
        body = next_draft(args.code_set, args.version, yaml.safe_load(args.add.read_text()) or [])
        args.out.write_text(yaml.safe_dump(body, sort_keys=False, allow_unicode=True), encoding="utf-8")
        print(f"{args.out}: {args.code_set} {args.version} supersedes {body['supersedes']}, {len(body['codes'])} codes")
        sys.exit(0)
    import argparse

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--progress-run-id", help="Publish code-set progress to a hosted clear run")
    from sqlalchemy.exc import SQLAlchemyError

    run_id = parser.parse_args().progress_run_id
    try:
        sys.exit(main(run_id))
    except SQLAlchemyError as error:  # its message quotes the address
        sys.exit(f"RDM could not be reloaded: {type(error).__name__}")
