"""`rules deploy` puts one merge policy into the Rules Database's policy table and writes nothing else."""
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from edgar_warehouse.rules import files, frozen
from edgar_warehouse.rules.db import migrate


@pytest.fixture
def root(tmp_path) -> Path:
    folder = tmp_path / "rules-root"
    (tmp_path / "sources").mkdir()
    files.write_policy({"version": 1, "required_consumers": ["export", "graph"], "automatic_rules": []}, folder)
    return folder


@pytest.fixture
def engine():
    store = create_engine("sqlite://")
    migrate(store)
    return store


def counts(engine) -> dict:
    with engine.connect() as conn:
        return {table: conn.scalar(text(f"SELECT count(*) FROM {table}")) for table in ("policy", "dataset_reading")}


def test_deploying_adds_the_one_policy_and_no_dataset_reading(engine, root):
    with engine.begin() as conn:
        receipt = frozen.deploy(conn, root)
    assert set(receipt) == {"policy_digest"} and len(receipt["policy_digest"]) == 64
    assert counts(engine) == {"policy": 1, "dataset_reading": 0}


def test_deploying_the_same_rules_again_changes_nothing(engine, root):
    with engine.begin() as conn:
        first = frozen.deploy(conn, root)
    with engine.begin() as conn:
        assert frozen.deploy(conn, root) == first
    assert counts(engine) == {"policy": 1, "dataset_reading": 0}


def test_a_changed_rule_is_a_second_policy_under_its_own_digest_and_the_first_stays(engine, root):
    with engine.begin() as conn:
        first = frozen.deploy(conn, root)
    files.write_policy({"version": 1, "required_consumers": ["export"], "automatic_rules": []}, root)
    with engine.begin() as conn:
        second = frozen.deploy(conn, root)
    assert first != second and counts(engine)["policy"] == 2


def test_a_run_whose_rules_were_not_deployed_stops_and_one_whose_rules_were_deployed_reads_them(engine, root):
    from edgar_warehouse.workers import mastering_merge
    from edgar_warehouse.mdm.store import digest

    body = frozen.export("merge", "platform", root)["body"]
    manifest = {"policy_digest": digest(body), "as_of": "2026-12-07T00:00:00+00:00"}
    with pytest.raises(ValueError, match="not deployed"):
        mastering_merge._settings(engine, manifest, "company")
    with engine.begin() as conn:
        frozen.deploy(conn, root)
    assert mastering_merge._settings(engine, manifest, "company").policy == body


def test_the_check_says_no_until_the_policy_is_deployed_and_writes_nothing(engine, root):
    with engine.begin() as conn:
        asked = frozen.is_deployed(conn, root)
    assert asked["deployed"] is False and counts(engine)["policy"] == 0
    with engine.begin() as conn:
        deployed = frozen.deploy(conn, root)
    with engine.begin() as conn:
        assert frozen.is_deployed(conn, root) == {"policy_digest": deployed["policy_digest"], "deployed": True}


def test_registering_without_the_policy_leaves_the_policy_table_empty_and_registering_with_it_fills_it(engine, root):
    with engine.begin() as conn:
        receipt = frozen.register(conn, [], root, policy=False)
    assert counts(engine)["policy"] == 0 and len(receipt["policy_digest"]) == 64
    with engine.begin() as conn:
        assert frozen.register(conn, [], root)["policy_digest"] == receipt["policy_digest"]
    assert counts(engine)["policy"] == 1


def test_the_deploy_command_deploys_and_its_check_only_reads(root, tmp_path, monkeypatch, capsys):
    import json
    from argparse import Namespace

    from edgar_warehouse.rules import cli, db

    path = f"sqlite:///{tmp_path / 'rules.db'}"
    migrate(create_engine(path))
    monkeypatch.setattr(db, "get_engine", lambda *a, **k: create_engine(path))  # the command disposes its engine

    def run(check):
        cli._handle(Namespace(rules_command="deploy", root=str(root), check=check))
        return json.loads(capsys.readouterr().out)

    def stored():
        with create_engine(path).connect() as conn:
            return conn.scalar(text("SELECT count(*) FROM policy"))

    assert run(check=True)["deployed"] is False and stored() == 0
    assert set(run(check=False)) == {"policy_digest"} and stored() == 1
    assert run(check=True)["deployed"] is True and stored() == 1
