"""Invented Company evidence read through the Company contract."""

import copy
from datetime import UTC, datetime

from edgar_warehouse.mdm.adapters import normalize as _normalize
from edgar_warehouse.rules import files as rules_files


SOURCE_CODE = "sec.company.v1"


CONTRACT = rules_files.mdm_contract("sec.company", SOURCE_CODE)


POLICY = rules_files.policy()


TEST_POLICY = copy.deepcopy(POLICY)


TEST_POLICY["automatic_rules"] = [
    {
        "kind": "company",
        "family": "classification",
        "rule_id": "sec-company-candidate",
        "rule_version": "2026-11-27.operating-investment-and-legal-form-filers",
        "verdict": "company",
    }
]


def normalize(row, **kwargs):
    return _normalize(row, policy=TEST_POLICY, **kwargs)


def source_row(cik, **changes):
    return {
        "cik": cik,
        "entity_name": f"Synthetic Company {cik}",
        "entity_type": "operating",
        "sic": "1234",
        "tickers": ["SYN"],
        "forms": ["10-K"],
        "last_sync_run_id": "capture-1",
        "last_synced_at": datetime(2026, 1, 1, tzinfo=UTC),
        "raw_object_id": f"raw-{cik}",
        **changes,
    }
