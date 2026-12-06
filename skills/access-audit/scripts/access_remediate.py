#!/usr/bin/env python3
"""Close access findings as code: bootstrap the access-admin identity, plan, apply with a recorded approval, then re-audit.

Usage: access_remediate.py bootstrap | deployer-config | plan | apply --words "<the operator's words>" [--allow-destroy]

The Terraform root is infra/terraform/access/snowflake/accounts/prod. It runs as a dedicated key-pair service identity
(ACCESS_ADMIN_USER, ACCESS_ADMIN_ROLE, ACCESS_ADMIN_PRIVATE_KEY_FILE, SNOWFLAKE_ORGANIZATION, SNOWFLAKE_ACCOUNT_NAME), never as a
person's account. Each one not set is read from the account the owner's connection names (`~/.snowflake/connections.toml`, the
connection named by OWNER_CONNECTION, default `edgartools-prod`), the access-admin key file and the service users' public keys; the
Terraform state key carries the account, so a new account starts a new state. A plan that would touch the operator's own administrator account, or destroy anything, is refused.
`bootstrap` prints the one-time SQL that creates that identity (its public key only) for an administrator to run once.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

PROTECTED_USERS = {"ANANP11"}
ROOT = Path("infra/terraform/access/snowflake/accounts/prod")
ADMIN_ROLE = "EDGARTOOLS_PROD_ACCESS_ADMIN"
KEY = Path.home() / ".snowflake" / "keys" / "edgartools_access_admin.p8"
DEPLOYER_PUBLIC_KEY = Path.home() / ".config" / "edgartools" / "deployer" / "deployer.pub"
PUBLIC_KEYS = {"TF_VAR_deployer_public_key": DEPLOYER_PUBLIC_KEY,
               "TF_VAR_log_reader_public_key": Path.home() / ".snowflake" / "keys" / "edgartools_log_reader.pub",
               "TF_VAR_auditor_public_key": Path.home() / ".snowflake" / "keys" / "edgartools_auditor.pub",
               "TF_VAR_mirror_operator_public_key": Path.home() / ".config" / "edgartools" / "mirror-operator" / "mirror-operator.pub",
               "TF_VAR_gold_writer_public_key": Path.home() / ".config" / "edgartools" / "gold-writer" / "gold-writer.pub",
               "TF_VAR_gold_analysis_reader_public_key": Path.home() / ".config" / "edgartools" / "gold-analysis-reader" / "gold-analysis-reader.pub"}


def bootstrap_sql(public_key: str) -> str:
    """The least privilege the Terraform root needs: create roles and users, grant them, attach policies. Not ACCOUNTADMIN."""
    return f"""-- One-time setup of the access-admin identity. Run once, as an administrator, by whoever owns the account.
create warehouse if not exists COMPUTE_WH warehouse_size = XSMALL auto_suspend = 60 auto_resume = true initially_suspended = true;
create role if not exists {ADMIN_ROLE} comment = 'Applies the access controls in Terraform; not an administrator';
grant create role, create user, create database, manage grants, apply password policy, apply authentication policy, create network policy on account to role {ADMIN_ROLE};
grant monitor usage on account to role {ADMIN_ROLE} with grant option;
grant application role snowflake.events_viewer to role {ADMIN_ROLE};
grant application role snowflake.postgres_mirror_admin to role {ADMIN_ROLE};
grant usage on warehouse COMPUTE_WH to role {ADMIN_ROLE};
create user if not exists {ADMIN_ROLE} type = service default_role = {ADMIN_ROLE} default_warehouse = COMPUTE_WH rsa_public_key = '{public_key}'
  statement_timeout_in_seconds = 900 comment = 'Terraform access controls';
grant role {ADMIN_ROLE} to user {ADMIN_ROLE};
"""


def owner_sql(owner_role: str, monitor: str = "EDGARTOOLS_PROD_MONITOR", quota: int = 10, timeout: int = 7200) -> str:
    """What only the account owner can do: the account guards (Snowflake lets only the owner create a resource monitor or set an account
    parameter) and holding the roles that own the platform's objects. Terraform imports the guards afterwards; the values match
    `monthly_credit_quota` and `account_statement_timeout_seconds` in the root's variables."""
    return f"""-- Owner-only objects. Run once as the account owner, after the first `apply` made {owner_role}.
create resource monitor if not exists {monitor} with credit_quota = {quota} frequency = monthly start_timestamp = immediately
  triggers on 75 percent do notify on 100 percent do suspend;
alter account set statement_timeout_in_seconds = {timeout};
grant modify, monitor on resource monitor {monitor} to role {ADMIN_ROLE};
grant role {ADMIN_ROLE} to role ACCOUNTADMIN;
grant role {owner_role} to role ACCOUNTADMIN;
-- Then: terraform import snowflake_resource_monitor.prod {monitor}; terraform import snowflake_account_parameter.statement_timeout STATEMENT_TIMEOUT_IN_SECONDS
"""


def ensure_keys(public_keys) -> list[str]:
    """Each service identity's key pair beside its public key file: a missing private key is made (owner-only), a missing public
    key is derived from it. No existing key is replaced. Returns the names of the files made."""
    made = []
    for public in public_keys:
        private = public.with_suffix(".p8")
        if not private.exists():
            private.parent.mkdir(parents=True, exist_ok=True)
            private.touch(mode=0o600)
            subprocess.run(f"openssl genrsa 2048 2>/dev/null | openssl pkcs8 -topk8 -nocrypt -inform PEM -out '{private}'", shell=True, check=True)
            private.chmod(0o600)
            made.append(private.name)
        if not public.exists():
            derived = subprocess.run(["openssl", "rsa", "-in", str(private), "-pubout"], capture_output=True, text=True, check=True)
            public.write_text(derived.stdout)
            made.append(public.name)
    return made


def summarize(plan: dict, allow_destroy: bool = False) -> dict:
    changes = plan.get("resource_changes", [])
    counts = {"create": 0, "update": 0, "delete": 0}
    for change in changes:
        actions = change["change"]["actions"]
        counts["create"] += "create" in actions
        counts["update"] += "update" in actions
        counts["delete"] += "delete" in actions
    touched = [c["address"] for c in changes if c["change"]["actions"] != ["no-op"]
               and any(user in json.dumps(c["change"], default=str).upper() for user in PROTECTED_USERS)]
    if touched:
        sys.exit(f"the plan touches the operator's own administrator account ({len(touched)} resources): refused")
    if counts["delete"] and not allow_destroy:
        sys.exit(f"the plan would destroy {counts['delete']} resources: refused without --allow-destroy and the operator's words")
    return counts


def terraform(*args: str, env=None) -> subprocess.CompletedProcess:
    return subprocess.run(["terraform", f"-chdir={ROOT}", *args], capture_output=True, text=True, env=env, check=False)


def account_of_owner_connection() -> tuple[str, str]:
    """The organization and account name the owner's connection reaches (`ORG-ACCOUNT`), upper case."""
    name = os.environ.get("OWNER_CONNECTION", "edgartools-prod")
    with (Path.home() / ".snowflake" / "connections.toml").open("rb") as handle:
        account = tomllib.load(handle)[name]["account"]
    organization, _, account_name = account.partition("-")
    return organization.upper(), account_name.upper()


def state_backend(organization: str, account_name: str) -> str:
    """A backend config file: the committed bucket settings with the state key naming the account."""
    if not (ROOT / "backend.hcl").exists():
        sys.exit(f"{ROOT}/backend.hcl (the state bucket's settings, kept outside Git) or TF_BACKEND_CONFIG is missing")
    text = (ROOT / "backend.hcl").read_text()
    key = f"access/snowflake/prod-{organization}-{account_name}/terraform.tfstate".lower()
    handle = tempfile.NamedTemporaryFile("w", suffix=".hcl", delete=False)
    handle.write(re.sub(r'(?m)^key\s*=.*$', f'key    = "{key}"', text))
    handle.close()
    return handle.name


def tf_env() -> dict:
    env = dict(os.environ)
    organization, account_name = account_of_owner_connection() if not (env.get("SNOWFLAKE_ORGANIZATION") and env.get("SNOWFLAKE_ACCOUNT_NAME")) else ("", "")
    for name, value in (("SNOWFLAKE_ORGANIZATION", organization), ("SNOWFLAKE_ACCOUNT_NAME", account_name), ("ACCESS_ADMIN_USER", ADMIN_ROLE),
                        ("ACCESS_ADMIN_ROLE", ADMIN_ROLE), ("ACCESS_ADMIN_PRIVATE_KEY_FILE", str(KEY))):
        env.setdefault(name, value)
    for name, path in PUBLIC_KEYS.items():
        if path.exists():
            env.setdefault(name, "".join(line for line in path.read_text().splitlines() if "-----" not in line))
    if not env.get("TF_BACKEND_CONFIG"):
        env["TF_BACKEND_CONFIG"] = state_backend(env["SNOWFLAKE_ORGANIZATION"], env["SNOWFLAKE_ACCOUNT_NAME"])
    for source, target in (("SNOWFLAKE_ORGANIZATION", "TF_VAR_organization_name"), ("SNOWFLAKE_ACCOUNT_NAME", "TF_VAR_account_name"),
                           ("ACCESS_ADMIN_USER", "TF_VAR_access_admin_user"), ("ACCESS_ADMIN_ROLE", "TF_VAR_access_admin_role"),
                           ("ACCESS_ADMIN_PRIVATE_KEY_FILE", "TF_VAR_access_admin_private_key_file")):
        if not env.get(source):
            sys.exit(f"{source} is not set: run `bootstrap`, then export the access-admin identity")
        env[target] = env[source]
    if env["ACCESS_ADMIN_USER"].upper() in PROTECTED_USERS:
        sys.exit("the operator's overall administrator account is never the access admin")
    return env


def record(path: Path, words: str, counts: dict) -> None:
    stamp = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M ET")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        handle.write(json.dumps({"at": stamp, "words": words, "plan": counts}) + "\n")


def configure_deployer(warehouse: str) -> None:
    organization, account_name = account_of_owner_connection()
    if not all(re.fullmatch(r"[A-Za-z0-9_]+", value) for value in (organization, account_name, warehouse)):
        sys.exit("Expected a Snowflake organization-account identifier and warehouse name.")
    config = DEPLOYER_PUBLIC_KEY.with_suffix(".env")
    config.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    values = {"ACCOUNT": f"{organization}-{account_name}", "WAREHOUSE": warehouse,
              "PRIVATE_KEY_PATH": str(DEPLOYER_PUBLIC_KEY.with_suffix(".p8"))}
    contents = "".join(f"DEPLOYER_SNOWFLAKE_{name}={shlex.quote(value)}\n" for name, value in values.items())
    if config.exists() and config.read_text() != contents:
        sys.exit("Existing deployer.env differs. Review it before changing its account or warehouse.")
    ensure_keys([DEPLOYER_PUBLIC_KEY])
    if not config.exists():
        with os.fdopen(os.open(config, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as handle:
            handle.write(contents)
    print("Snowflake deployer environment and key pair are ready for the access plan.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["bootstrap", "deployer-config", "plan", "apply"])
    parser.add_argument("--words", help="apply: the operator's exact words approving this plan")
    parser.add_argument("--allow-destroy", action="store_true")
    parser.add_argument("--approvals", default=".scratch/access-audit/approvals.jsonl")
    parser.add_argument("--warehouse", default="COMPUTE_WH", help="warehouse for deployer-config")
    args = parser.parse_args(argv)
    if args.command == "deployer-config":
        configure_deployer(args.warehouse)
        return 0
    if args.command == "bootstrap":
        if made := ensure_keys(PUBLIC_KEYS.values()):
            print(f"-- key files made: {', '.join(made)}")
        if not KEY.exists():
            KEY.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(f"openssl genrsa 2048 2>/dev/null | openssl pkcs8 -topk8 -nocrypt -inform PEM -out {KEY}", shell=True, check=True)
            KEY.chmod(0o600)
        pub = subprocess.run(["openssl", "rsa", "-in", str(KEY), "-pubout"], capture_output=True, text=True, check=True).stdout
        print(bootstrap_sql("".join(line for line in pub.splitlines() if "-----" not in line)))
        print(owner_sql(yaml.safe_load(Path("rules/snowflake.yaml").read_text())["owner"]))
        return 0
    env = tf_env()
    for step in (["init", "-input=false", "-reconfigure", "-backend-config=" + env["TF_BACKEND_CONFIG"]], ["plan", "-input=false", "-out=access.plan"]):
        done = terraform(*step, env=env)
        if done.returncode:
            sys.exit(f"terraform {step[0]} failed (its output can name the account, so it is not shown)")
    counts = summarize(json.loads(terraform("show", "-json", "access.plan", env=env).stdout), args.allow_destroy)
    print(f"plan: {counts['create']} to create, {counts['update']} to update, {counts['delete']} to destroy")
    if args.command == "apply":
        if not args.words:
            sys.exit("apply needs --words: the operator's exact words approving this plan")
        record(Path(args.approvals), args.words, counts)
        if terraform("apply", "-input=false", "access.plan", env=env).returncode:
            sys.exit("terraform apply failed (its output can name the account, so it is not shown)")
        print("applied; run access_audit.py to re-audit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
