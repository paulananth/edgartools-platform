"""One table of the inventory as an Open Data Contract Standard contract (v3.2.0): an optional view of the inventory.

ODCS cannot hold the whole inventory (it has no place for a certification, lineage, a quality result or the exposure
ceiling), so the inventory stays the contract and this is a standard view of one table: its fields with their
sensitivity as the classification, its quality rules as text checks, and the owner and the rules digest beside them.
"""

from __future__ import annotations

import re

API_VERSION = "v3.2.0"
SEVERITY = {"flag": "warning", "exception": "error"}
LOGICAL = {"BIGINT": "integer", "VARCHAR": "string", "DATE": "date", "TIMESTAMP": "timestamp",
           "TIMESTAMP WITH TIME ZONE": "timestamp", "BOOLEAN": "boolean"}


def export(held: dict, source: str, table: str) -> dict:
    """The contract of `table` of the dataset `source` in the inventory `held`; KeyError when either is not there."""
    dataset = next((item for item in held["datasets"] if item["key"] == source), None)
    found = next((item for item in (dataset or {}).get("tables", []) if item["name"] == table), None)
    if found is None:
        raise KeyError(f"The inventory has no table {table} of dataset {source}")
    properties = [{"name": c["name"], "logicalType": _logical(c["type"]), "physicalType": c["type"],
                   "required": not c["nullable"], "description": c.get("definition") or "",
                   **({"classification": c["sensitivity"]} if c.get("sensitivity") else {})} for c in found["columns"]]
    schema = {"name": table, "physicalName": table, "physicalType": "table", "description": found.get("description") or "",
              "properties": properties,
              **({"quality": [_check(rule) for rule in found["quality_rules"]]} if found["quality_rules"] else {})}
    custom = [{"property": "owner", "value": dataset["owner"]}] if dataset.get("owner") else []
    return {"apiVersion": API_VERSION, "kind": "DataContract", "id": f"{source}.{table}", "version": held["version"],
            "status": "active", "name": table, "description": {"purpose": found.get("description") or ""},
            "schema": [schema], **({"customProperties": custom} if custom else {})}


def _logical(sql: str) -> str:
    if re.match(r"^DECIMAL\(", sql.upper()):
        return "number"
    return LOGICAL.get(sql.upper(), "object" if re.search(r"\[\d*\]$|^(STRUCT|MAP|UNION)\(", sql.upper()) else "string")


def _check(rule: dict) -> dict:
    return {"name": rule["id"], "type": "text", "description": rule["why"],
            "severity": SEVERITY.get(rule["failure_action"], "warning")}
