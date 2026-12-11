"""A GLEIF member's Dataset Contract. What a publication must prove is its declaration
(`sources/gleif/publication.yaml`), attested by `publication.attest_publication`."""
from __future__ import annotations

import copy

from edgar_warehouse.rules import files


def dataset_contract(member: str, *, level1_source: str | None = None) -> dict:
    """Governance input, not registration or activation. Field ranks live in policy.

    Each member's mapping is data in `sources/gleif/source.yaml` (rules
    skill ticket 01). A relationship points at the Level 1 source the file
    names, at both ends; `level1_source` replaces it for a caller that
    registers Level 1 under another code.
    """
    for entry in files.source("gleif")["dataset_contracts"].values():
        contract = entry["contract"]
        if contract["adapter"]["native_member"] == member:
            if level1_source is not None:
                contract = copy.deepcopy(contract)
                for relationship in contract["adapter"].get("relationships", []):
                    relationship["target_source"] = level1_source
                    if relationship.get("source_key"):  # a link starts at Level 1 too
                        relationship["source_source"] = level1_source
            return contract
    raise ValueError("Unknown GLEIF member")
