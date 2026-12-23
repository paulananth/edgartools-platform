"""A deployed contract or matching rule cannot change identity in place."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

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


def test_a_changed_path_in_an_ark_is_read_at_its_place_in_the_install():
    assert guard.installed_path("arks/finance/sources/gleif/source.yaml") == "sources/gleif/source.yaml"
    assert guard.installed_path("arks/finance/rules/merge/entity_types/company.yaml") == "rules/merge/entity_types/company.yaml"
    assert guard.installed_path("sources/managed-mirror.yaml") == "sources/managed-mirror.yaml"


def _commit(repo: Path, files: dict[str, str]) -> str:
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "c"],
                   cwd=repo, check=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True,
                          check=True).stdout.strip()


@pytest.mark.parametrize("layout", ["core", "ark"])
def test_the_base_revision_is_read_as_an_install_in_either_layout(tmp_path, monkeypatch, layout):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    source = "source: invented.one\n"
    files = ({"rules/merge/policy.yaml": "version: 1\n", "sources/invented.one/source.yaml": source}
             if layout == "core" else
             {"rules/merge/policy.yaml": "version: 1\n",
              "arks/invented/ark.yaml": "name: invented\nversion: 1\nlayer: domain\nneeds: []\n",
              "arks/invented/sources/invented.one/source.yaml": source})
    base = _commit(repo, files)
    monkeypatch.chdir(repo)

    rules = guard._base_rules(base, tmp_path / "base")

    assert (rules / "merge" / "policy.yaml").read_text() == "version: 1\n"
    assert (rules.parent / "sources" / "invented.one" / "source.yaml").read_text() == source
