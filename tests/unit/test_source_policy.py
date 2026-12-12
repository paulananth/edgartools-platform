"""Each source holds its own part of the Mastering Policy; the policy read assembles the parts by rank."""

import pytest

from edgar_warehouse.rules import files


def _layout(tmp_path, alpha_rank=10, beta_rank=20, beta_dataset="beta.v1"):
    rules = tmp_path / "rules"
    (rules / "merge" / "kinds").mkdir(parents=True)
    (rules / "merge" / "policy.yaml").write_text("version: 1\nrequired_consumers: [export]\n")
    (rules / "merge" / "kinds" / "company.yaml").write_text(
        "version: k1\n"
        "defaults: {allow_unknown_effective: true}\n"
        "identifiers:\n  lei: {authority: GLEIF}\n")
    for folder, dataset, rank, rule in (("alpha", "alpha.v1", alpha_rank, "alpha-lei"),
                                        ("beta", beta_dataset, beta_rank, "beta-lei")):
        source = tmp_path / "sources" / folder
        source.mkdir(parents=True)
        (source / "source.yaml").write_text(f"source: {folder}\ndataset_contracts:\n  {folder}.v1: {{}}\n")
        (source / "merge.yaml").write_text(
            "company:\n"
            f"  rank: {{{dataset}: {rank}}}\n"
            f"  identifiers: {{lei: [{dataset}]}}\n"
            f"  rules:\n  - {{rule_id: {rule}, source: {dataset}, family: binding}}\n"
            f"  automatic:\n  - {{family: binding, rule_id: {rule}, rule_version: '1', verdict: bind}}\n")
    return rules


def test_the_policy_takes_each_sources_part_in_rank_order(tmp_path):
    company = files.policy(_layout(tmp_path, alpha_rank=30, beta_rank=10))
    kind = company["kinds"]["company"]

    assert kind["defaults"]["sources"] == ["beta.v1", "alpha.v1"]
    assert kind["identifiers"]["lei"]["sources"] == ["beta.v1", "alpha.v1"]
    assert [rule["rule_id"] for rule in kind["rules"]] == ["beta-lei", "alpha-lei"]
    assert [(entry["kind"], entry["rule_id"]) for entry in company["automatic_rules"]] == [
        ("company", "beta-lei"), ("company", "alpha-lei")]


def test_two_datasets_of_one_rank_for_a_kind_are_refused(tmp_path):
    with pytest.raises(files.RulesFileError, match="share a rank"):
        files.policy(_layout(tmp_path, alpha_rank=10, beta_rank=10))


def test_the_installs_ranking_overrides_a_sources_rank(tmp_path):
    rules = _layout(tmp_path, alpha_rank=10, beta_rank=20)
    (rules / "ranking.yaml").write_text("company: {beta.v1: 5}\n")

    assert files.policy(rules)["kinds"]["company"]["defaults"]["sources"] == ["beta.v1", "alpha.v1"]


def test_a_source_that_ranks_another_folders_dataset_is_refused(tmp_path):
    with pytest.raises(files.RulesFileError, match="does not declare"):
        files.policy(_layout(tmp_path, beta_dataset="alpha.v1", alpha_rank=10, beta_rank=20))


def test_a_source_part_with_no_source_beside_it_is_refused(tmp_path):
    rules = _layout(tmp_path)
    stray = tmp_path / "sources" / "typo"
    stray.mkdir()
    (stray / "merge.yaml").write_text("company: {rank: {typo.v1: 30}}\n")

    with pytest.raises(files.RulesFileError, match="no source.yaml"):
        files.policy(rules)


def test_an_exported_policy_reads_back_equal(tmp_path):
    export = tmp_path / "export" / "rules"
    files.write_policy(files.policy(), export)

    assert files.policy(export) == files.policy()


def test_a_sources_part_of_the_policy_counts_through_the_policy_not_its_rules():
    from edgar_warehouse.mdm import changed_files

    rules = changed_files.source_rules("sec.company")

    assert "source.yaml" in rules and files.SOURCE_POLICY not in rules
