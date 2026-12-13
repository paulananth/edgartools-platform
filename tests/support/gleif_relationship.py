"""Invented GLEIF relationship records read through the configured contract."""

from edgar_warehouse.mdm.adapters import normalize
from edgar_warehouse.rules.files import mdm_contract


CHILD, PARENT = "HWUPKR0MPOU8FGXBT394", "5493001KJTIIGC8Y1R12"


PERIOD = {"StartDate": {"$": "2020-01-01T00:00:00Z"}, "PeriodType": {"$": "RELATIONSHIP_PERIOD"}}


ACCOUNTING = {"StartDate": {"$": "2019-01-01T00:00:00Z"}, "PeriodType": {"$": "ACCOUNTING_PERIOD"}}


PUBLICATION = {"publication_key": "p", "revision": 1, "artifact_sha256": "a" * 64, "member": "relationships",
               "effective_at": None}


def record(periods=(PERIOD,), status="ACTIVE", start_type="LEI", deletion=None, start=CHILD):
    found = {"RelationshipRecord": {
        "Relationship": {
            "StartNode": {"NodeID": {"$": start}, "NodeIDType": {"$": start_type}},
            "EndNode": {"NodeID": {"$": PARENT}, "NodeIDType": {"$": "LEI"}},
            "RelationshipType": {"$": "IS_DIRECTLY_CONSOLIDATED_BY"},
            "RelationshipPeriods": {"RelationshipPeriod": list(periods) if isinstance(periods, tuple) else periods},
            "RelationshipStatus": {"$": status}},
        "Registration": {"LastUpdateDate": {"$": "2026-09-01T00:00:00Z"}, "RegistrationStatus": {"$": "PUBLISHED"}}}}
    if deletion is not None:
        found["RelationshipRecord"]["Extension"] = {"gleif:Deletion": deletion}
    return found


def read(row):
    return normalize(row, source_code="gleif.relationships.v1", contract=mdm_contract("gleif", "gleif.relationships.v1"),
                     publication=PUBLICATION)
