"""Execute an explicitly requested Snowflake deployment using the deployer service user."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import yaml

from bezalel.config_home import config_home

ROOT = Path(__file__).resolve().parents[3]
CONFIG = config_home() / "deployer" / "deployer.env"
USER = "EDGARTOOLS_PROD_DEPLOYER"
ROLES = {"mirror": "EDGARTOOLS_MIRROR_OPERATOR", "gold": "EDGARTOOLS_GOLD_WRITER"}
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))


class DeploymentRefused(Exception):
    """A deployment error safe to report without printing connection details."""


def settings(path: Path) -> dict:
    from load_jobs import load_env

    try:
        config = load_env(path)
        account = config["DEPLOYER_SNOWFLAKE_ACCOUNT"]
        warehouse = config["DEPLOYER_SNOWFLAKE_WAREHOUSE"]
        key = Path(config["DEPLOYER_SNOWFLAKE_PRIVATE_KEY_PATH"])
        if not re.fullmatch(r"[A-Za-z0-9_]+-[A-Za-z0-9_]+", account):
            raise ValueError
        if not re.fullmatch(r"[A-Za-z0-9_]+", warehouse) or not key.is_absolute():
            raise ValueError
        if not path.is_file() or not key.is_file() or (path.stat().st_mode | key.stat().st_mode) & 0o077:
            raise ValueError
    except (OSError, KeyError, ValueError, IndexError):
        raise DeploymentRefused("Check deployer.env and its private key. Use owner-only files and an organization-account identifier.") from None
    return {"account": account, "warehouse": warehouse, "private_key_file": str(key)}


def role_for(operation: str) -> str:
    if operation == "ddl":
        return yaml.safe_load((ROOT / "rules" / "snowflake.yaml").read_text())["owner"]
    return ROLES[operation]


@contextmanager
def verified_cursor(config: dict, role: str):
    import snowflake.connector

    try:
        with snowflake.connector.connect(**config, user=USER, role=role, authenticator="SNOWFLAKE_JWT",
                                         login_timeout=30, query_timeout=120) as connection:
            with connection.cursor(snowflake.connector.DictCursor) as cursor:
                organization, account = config["account"].upper().split("-", 1)
                actual = cursor.execute(
                    "SELECT CURRENT_ORGANIZATION_NAME() AS ORG, CURRENT_ACCOUNT_NAME() AS ACCOUNT, "
                    "CURRENT_USER() AS USER_NAME, CURRENT_ROLE() AS ROLE_NAME"
                ).fetchone()
                if not actual or tuple(actual[field] for field in ("ORG", "ACCOUNT", "USER_NAME", "ROLE_NAME")) != (
                    organization, account, USER, role.upper()
                ):
                    raise DeploymentRefused("Snowflake session account, user, or role differs from the deployment target.")
                cursor.execute("USE SECONDARY ROLES NONE")
                yield cursor
    except snowflake.connector.Error as error:
        raise DeploymentRefused(f"Snowflake refused the operation (error {error.errno}).") from None


def execute(sql: str, operation: str, *, config_path: Path = CONFIG) -> list[dict]:
    with verified_cursor(settings(config_path), role_for(operation)) as cursor:
        return cursor.execute(sql, num_statements=1).fetchall()


def build_gold(config_path: Path) -> None:
    config, role = settings(config_path), role_for("gold")
    with verified_cursor(config, role):
        pass
    project = ROOT / "infra" / "dbt" / "gold"
    from bezalel.gold.views import write_project

    write_project(project)
    artifacts = Path(tempfile.mkdtemp(prefix="gold-", dir=config_path.parent))
    env = {**os.environ, "DBT_LOG_PATH": str(artifacts / "logs"), "DBT_TARGET_PATH": str(artifacts / "target"),
           "GOLD_SNOWFLAKE_ACCOUNT": config["account"], "GOLD_SNOWFLAKE_USER": USER,
           "GOLD_SNOWFLAKE_ROLE": role, "GOLD_SNOWFLAKE_WAREHOUSE": config["warehouse"],
           "GOLD_SNOWFLAKE_PRIVATE_KEY_PATH": config["private_key_file"]}
    try:
        result = subprocess.run(["dbt", "build", "--project-dir", str(project), "--profiles-dir", str(project)],
                                env=env, capture_output=True, umask=0o077, check=False)
    except FileNotFoundError:
        raise DeploymentRefused("Install dbt with the Snowflake adapter before building Gold.") from None
    if result.returncode:
        raise DeploymentRefused(f"dbt build failed (exit {result.returncode}). Review the private log in {artifacts.name}/logs.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("ddl", "gold"))
    parser.add_argument("--env", type=Path, default=CONFIG)
    parser.add_argument("--sql-file", type=Path, help="One reviewed Snowflake DDL statement")
    args = parser.parse_args(argv)
    if (args.operation == "ddl") != bool(args.sql_file):
        parser.error("ddl requires --sql-file. Gold takes its configuration from the repository.")
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        if args.operation == "ddl":
            rows = execute(args.sql_file.read_text(), "ddl", config_path=args.env)
            print(json.dumps(rows, default=str))
        else:
            build_gold(args.env)
        print(f"{args.operation} succeeded from {commit}")
    except (DeploymentRefused, OSError) as error:
        print(str(error) if isinstance(error, DeploymentRefused) else "Could not read the deployment inputs.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
