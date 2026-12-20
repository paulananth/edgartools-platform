"""A source's Certified entry: the rules' sign-off of its silver tables, refused unless each holds all five parts of a
Governed Dataset (CONTEXT.md): a business description, an owner, a sensitivity label on each field, lineage from its
source, and quality rules; and unless the table is inside the exposure ceiling.

    certified:
      date: "2026-12-14"
      tables: [the silver tables signed off]
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from bezalel.silver_writer import spec as spec_module

from . import files

ENTRY = {"date", "tables"}
CEILING = Path("destination") / "authorised_data_sharing.yaml"


def refusals(body: dict, folder: Path, root: Path | None = None) -> list[str]:
    """Why the source's Certified entry is refused; none when it has no entry or the entry holds."""
    entry = body.get("certified")
    if entry is None:
        return []
    reasons = _form(entry)
    if reasons:
        return reasons
    if not body.get("owner"):
        reasons.append("certified needs an owner entry")
    reasons += _ceiling(root or files.ROOT)
    specs = silver_specs(folder)
    lands = landed(body)
    for table in entry["tables"]:
        spec = specs.get(table)
        if spec is None:
            reasons.append(f"{table} is outside the exposure ceiling: it is no valid silver table of this source "
                           "(or its silver spec is itself refused: run `rules check` on the spec)")
            continue
        reasons += _parts(table, spec, lands)
    return reasons


def tables(body: dict) -> list[str]:
    """The silver tables a source's Certified entry signs off."""
    entry = body.get("certified")
    return list(entry["tables"]) if isinstance(entry, dict) and isinstance(entry.get("tables"), list) else []


def _form(entry) -> list[str]:
    if not isinstance(entry, dict) or set(entry) != ENTRY:
        return [f"certified holds {', '.join(sorted(ENTRY))} only"]
    reasons = []
    try:
        date.fromisoformat(entry["date"])
    except (TypeError, ValueError):
        reasons.append("certified date is a day as YYYY-MM-DD")
    names = entry["tables"]
    if not isinstance(names, list) or not names or not all(isinstance(t, str) and t for t in names):
        reasons.append("certified tables name the silver tables signed off, at least one")
    return reasons


def ceiling_layers(root: Path) -> set[str] | None:
    """The layers the exposure ceiling lets leave the stores, or none when the file is missing or unreadable."""
    try:
        return set((files.load(Path(root).parent / CEILING) or {}).get("layers") or {})
    except (OSError, files.RulesFileError):
        return None


def _ceiling(root: Path) -> list[str]:
    layers = ceiling_layers(root)
    if layers is None:
        return ["the exposure ceiling file is missing or unreadable"]
    return [] if "silver" in layers else ["silver is outside the exposure ceiling"]


def silver_specs(folder: Path, strict: bool = False) -> dict[str, dict]:
    """A source's silver specs by table name. A spec file its own check refuses is left out, or with `strict` raised."""
    from bezalel.control_contract import Blocked
    from bezalel.silver_writer.cli import spec_file

    found = {}
    for path in sorted(folder.glob("silver-*.yaml")):
        try:
            spec = spec_file(path, None)
        except (Blocked, files.RulesFileError, KeyError, ValueError):
            if strict:
                raise
            continue  # a refused spec file is refused by its own check
        found[spec["table"]] = spec
    return found


def landed(value) -> set[str]:
    """The silver tables a source's targets land, wherever they sit in its steps: a `land: {silver: <table>}` entry as written, a
    `derive: {reads: <table>, silver: <table>}` entry that builds one from another table, or either as
    the loader reads it, a `silver.land` or `silver.derive` step (`input.keys.silver`)."""
    found: set[str] = set()
    if isinstance(value, dict):
        for entry in (value.get("land"), value.get("derive")):
            if isinstance(entry, dict) and isinstance(entry.get("silver"), str):
                found.add(entry["silver"])
        keys = (value.get("input") or {}).get("keys") if isinstance(value.get("input"), dict) else None
        if value.get("operation") in ("silver.land", "silver.derive") and isinstance(keys, dict) and isinstance(keys.get("silver"), str):
            found.add(keys["silver"])
        for inner in value.values():
            found |= landed(inner)
    elif isinstance(value, list):
        for inner in value:
            found |= landed(inner)
    return found


def _parts(table: str, spec: dict, landed: set[str]) -> list[str]:
    reasons = []
    if not str(spec.get("definition") or "").strip():
        reasons.append(f"{table} has no business description")
    for column in spec["columns"]:
        if not str(column.get("definition") or "").strip():
            reasons.append(f"{table}.{column['name']} has no business description")
        if not column.get("sensitivity"):
            reasons.append(f"{table}.{column['name']} has no sensitivity label")
    if table not in landed:
        reasons.append(f"{table} has no lineage: no target of this source lands it")
    if spec.get("dq_review") is not None:
        reasons += [f"{table}: {problem}" for problem in spec_module.review_problems(spec["dq_review"])]
    elif not spec.get("dq_checks"):
        reasons.append(f"{table} has no quality rule: state a check, or a review of its profile (dq_review)")
    return reasons
