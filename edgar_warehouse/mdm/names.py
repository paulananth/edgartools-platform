"""Name, jurisdiction and postal comparisons for a name-matching rule between two sources.

Company mastering ticket 08. Pure functions: no store, clock or network, so a
pinned policy digest reproduces every result. A correction is a new version,
never an edit (`primitives.py`).

**The legal form is kept.** The earlier comparison cut INC, LLC and LP off
both names before comparing, and so matched parents to their subsidiaries:
"Wayvane Inc." to "WAYVANE LLC", "KINDRED EXAMPLE PROPERTIES INC" to "KINDRED
EXAMPLE PROPERTIES LP" (invented names). Here only the *spelling* of a legal form is unified
(CORPORATION is CORP, L.L.C. is LLC), never its presence. Measured on the 883
reviewed development pairs: `.scratch/company-mastering/research/08-draft-rule.md`.
"""

from __future__ import annotations

from typing import Any

from edgar_warehouse.rules import files as rules_files
from edgar_warehouse.rules.source_engine import compare_matching_values
from .catalog import CATALOG


def legal_form_key(name: Any, *, remove_tag: bool = False) -> str:
    """Prepare a name for matching, keeping its legal form; `remove_tag` drops a trailing place tag."""
    return compare_matching_values({"action": "prepare_name", "value": name, "remove_tag": remove_tag})


# Pinned reference data remains under Rules authority; comparisons belong to Rust.
def load_reference_tables(declarations: dict) -> dict[str, dict[str, str]]:
    """Resolve declared crosswalk selectors through Rules' pinned artifacts."""
    tables = {}
    for alias, spec in declarations.items():
        table = {}
        for row in rules_files.pinned_reference(spec["pin"]):
            for to_set, _version, target, match_type in row["crosswalk"]:
                if to_set != spec["target_set"] or match_type != spec["match_type"]:
                    continue
                if row["code"] in table and table[row["code"]] != target:
                    raise ValueError("Ambiguous configured reference crosswalk")
                table[row["code"]] = target
        tables[alias] = table
    return tables


REFERENCE_TABLES = load_reference_tables(CATALOG["reference_tables"])
JURISDICTIONS = REFERENCE_TABLES.get(CATALOG["default_jurisdiction_table"], {})


def reference_code(code: Any, table: str | None = None) -> str | None:
    """A code read through a pinned reference crosswalk (the default jurisdiction table unless one is named)."""
    key = compare_matching_values({"action": "prepare_reference_key", "value": code})
    return (REFERENCE_TABLES[table] if table else JURISDICTIONS).get(key)


def jurisdictions_agree(left: str | None, right: str | None) -> bool:
    return compare_matching_values({"action": "compare_places", "left": left, "right": right})


def jurisdictions_conflict(left: str | None, right: str | None, *, left_country: str | None) -> bool:
    return compare_matching_values({
        "action": "find_place_conflict", "left": left, "right": right, "business_country": left_country,
    })


def postal_codes_agree(left_code: Any, left_country: str | None, right_code: Any, right_country: str | None) -> bool:
    return compare_matching_values({
        "action": "compare_postal_codes", "left": left_code, "left_country": left_country,
        "right": right_code, "right_country": right_country,
    })
