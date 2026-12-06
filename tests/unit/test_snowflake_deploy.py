import importlib.util
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "skills/data-platform/scripts/snowflake_deploy.py"
SPEC = importlib.util.spec_from_file_location("snowflake_deploy", SCRIPT)
deploy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(deploy)


@pytest.fixture
def private_config(tmp_path):
    key = tmp_path / "deployer.p8"
    key.touch(mode=0o600)
    env = tmp_path / "deployer.env"
    env.touch(mode=0o600)
    env.write_text(f"DEPLOYER_SNOWFLAKE_ACCOUNT=ORG-PRIMARY\n"
                   f"DEPLOYER_SNOWFLAKE_WAREHOUSE=COMPUTE_WH\n"
                   f"DEPLOYER_SNOWFLAKE_PRIVATE_KEY_PATH='{key}'\n")
    return env


@pytest.fixture
def snowflake_session(monkeypatch):
    identity = {"ORG": "ORG", "ACCOUNT": "PRIMARY", "USER_NAME": deploy.USER, "ROLE_NAME": "EDGARTOOLS"}
    statements, connections = [], []

    def execute(sql, **options):
        statements.append((sql, options))
        return cursor

    cursor = SimpleNamespace(execute=execute, fetchone=lambda: identity, fetchall=lambda: [{"status": "created"}])

    def connect(**kwargs):
        connections.append(kwargs)
        return nullcontext(SimpleNamespace(cursor=lambda _: nullcontext(cursor)))

    connector = SimpleNamespace(connect=connect, Error=RuntimeError, DictCursor=object())
    monkeypatch.setitem(sys.modules, "snowflake", SimpleNamespace(connector=connector))
    monkeypatch.setitem(sys.modules, "snowflake.connector", connector)
    return identity, statements, connections


@pytest.mark.parametrize(("field", "value"), [("ACCOUNT", "WRONG"), ("USER_NAME", "OTHER"), ("ROLE_NAME", "OTHER")])
def test_deployment_refuses_an_unexpected_session_before_running_ddl(private_config, snowflake_session, field, value):
    identity, statements, _ = snowflake_session
    identity[field] = value
    with pytest.raises(deploy.DeploymentRefused, match="differs"):
        deploy.execute("CREATE DATABASE EXAMPLE", "ddl", config_path=private_config)
    assert len(statements) == 1


def test_deployment_runs_one_statement_as_the_requested_role(private_config, snowflake_session):
    identity, statements, connections = snowflake_session
    identity["ROLE_NAME"] = "EDGARTOOLS_MIRROR_OPERATOR"
    suspend = "CALL SNOWFLAKE.POSTGRES.SUSPEND_MIRROR('example')"
    assert deploy.execute(suspend, "mirror", config_path=private_config) == [{"status": "created"}]
    assert statements[1:] == [("USE SECONDARY ROLES NONE", {}), (suspend, {"num_statements": 1})]
    assert connections[0]["user"] == deploy.USER
    assert connections[0]["role"] == "EDGARTOOLS_MIRROR_OPERATOR"


def test_deployment_refuses_a_shared_credential_file(private_config, snowflake_session):
    private_config.chmod(0o640)
    with pytest.raises(deploy.DeploymentRefused, match="owner-only"):
        deploy.execute("CREATE DATABASE EXAMPLE", "ddl", config_path=private_config)
    assert snowflake_session[2] == []


def test_gold_build_uses_the_deployer_with_a_private_artifact_directory(private_config, snowflake_session, monkeypatch):
    from edgar_warehouse.gold import views

    identity, _, _ = snowflake_session
    identity["ROLE_NAME"] = "EDGARTOOLS_GOLD_WRITER"
    monkeypatch.setattr(views, "write_project", lambda _: None)
    invoked = {}

    def run(command, **kwargs):
        invoked.update(command=command, **kwargs)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(deploy.subprocess, "run", run)
    deploy.build_gold(private_config)
    assert invoked["command"][:2] == ["dbt", "build"]
    assert invoked["env"]["GOLD_SNOWFLAKE_USER"] == deploy.USER
    assert invoked["env"]["GOLD_SNOWFLAKE_ROLE"] == "EDGARTOOLS_GOLD_WRITER"
    assert Path(invoked["env"]["DBT_LOG_PATH"]).parent.stat().st_mode & 0o077 == 0
