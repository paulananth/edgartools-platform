"""A deployed contract or matching rule cannot change identity in place."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/dev/rules_change_guard.py"
_spec = importlib.util.spec_from_file_location("rules_change_guard", SCRIPT)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)


def source_body(name: str, *, record_key: str = "id") -> dict:
    return {
        "source": name,
        "dataset_contracts": {
            f"{name}.v1": {
                "contract": {
                    "record_key": record_key,
                    "publication_key": "filing",
                    "adapter": {
                        "record_key": record_key,
                        "record_key_format": "text",
                        "identifiers": ["issuer_id"],
                    },
                }
            }
        },
    }



def test_changed_contract_identity_is_refused_with_replacement_guidance():
    before = {code: entry["contract"] for code, entry in source_body("sample")["dataset_contracts"].items()}
    after = {code: entry["contract"] for code, entry in source_body("sample", record_key="accession")[
        "dataset_contracts"].items()}

    problems = guard.contract_identity_problems("sample", before, after)

    assert len(problems) == 1
    assert "sample.v1" in problems[0]
    assert "new source code" in problems[0]


def test_merge_rule_steps_require_a_new_version_when_existing_rule_changes():
    before = {"kinds": {"company": {"rules": [
        {"rule_id": "name-match", "version": "company-name-v1", "steps": [{"field": "name"}]}
    ]}}}
    changed = {"kinds": {"company": {"rules": [
        {"rule_id": "name-match", "version": "company-name-v1", "steps": [{"field": "address"}]}
    ]}}}
    versioned = {"kinds": {"company": {"rules": [
        {"rule_id": "name-match", "version": "company-name-v2", "steps": [{"field": "address"}]}
    ]}}}

    problems = guard.merge_identity_problems(before, changed)

    assert problems == ["company/name-match@company-name-v1: rule changed under the same version; use a new version"]
    assert guard.merge_identity_problems(before, versioned) == []
