"""Access audit grades real disposable PostgreSQL evidence without changing it."""

from __future__ import annotations

from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys

import psycopg2
import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "skills" / "access-audit" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from audit_platforms import postgres  # noqa: E402
from tests.support.pg16 import server


def test_public_schema_audit_ignores_extension_objects_and_flags_application_objects():
    with server() as instance:
        admin = psycopg2.connect(instance.url(driver="postgresql"))
        admin.autocommit = True
        try:
            with admin.cursor() as cursor:
                for database in ("data", "control", "config"):
                    cursor.execute(f"CREATE DATABASE {database}")
        finally:
            admin.close()

        env = {"DATA_URL": instance.url("data", driver="postgresql")}

        def schema_result():
            evidence = postgres.collect(env)
            return next(control for control in postgres.controls(evidence) if control["id"] == "SCH.postgres")

        assert schema_result()["result"] == "PASS"

        for database in ("data", "control", "config"):
            with psycopg2.connect(instance.url(database, driver="postgresql")) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("CREATE EXTENSION pg_stat_statements")

        extension_only = schema_result()
        assert extension_only["result"] == "PASS"
        assert extension_only["evidence"]["public_objects"] == {"data": 0, "control": 0, "config": 0}

        for database in ("data", "control", "config"):
            with psycopg2.connect(instance.url(database, driver="postgresql")) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("CREATE TABLE public.application_table (id bigint)")
                    cursor.execute("CREATE VIEW public.application_view AS SELECT id FROM public.application_table")
                    cursor.execute("CREATE SEQUENCE public.application_sequence")
                    cursor.execute(
                        "CREATE FUNCTION public.application_function() RETURNS bigint "
                        "LANGUAGE sql IMMUTABLE AS 'SELECT 1::bigint'"
                    )

        application_objects = schema_result()
        assert application_objects["result"] == "FAIL"
        assert all(count > 0 for count in application_objects["evidence"]["public_objects"].values())


def _read_audited_state(instance):
    """Read the fixture's roles, memberships, database ACLs and table ACLs as its owner."""
    with closing(psycopg2.connect(instance.url(driver="postgresql"))) as owner, owner.cursor() as cur:
        cur.execute(
            "SELECT rolname, rolcanlogin, rolsuper, rolcreaterole, rolcreatedb, rolreplication, "
            "rolbypassrls, rolconnlimit FROM pg_roles WHERE rolname LIKE 'audit_fixture_%' ORDER BY rolname"
        )
        roles = cur.fetchall()
        cur.execute(
            "SELECT member.rolname, granted.rolname, m.admin_option FROM pg_auth_members m "
            "JOIN pg_roles member ON member.oid = m.member JOIN pg_roles granted ON granted.oid = m.roleid "
            "WHERE member.rolname LIKE 'audit_fixture_%' ORDER BY 1, 2"
        )
        memberships = cur.fetchall()
        cur.execute("SELECT datname, datacl FROM pg_database WHERE datname IN ('data', 'control', 'config') ORDER BY 1")
        access = cur.fetchall()
    objects = {}
    for database in ("data", "control", "config"):
        with closing(psycopg2.connect(instance.url(database, driver="postgresql"))) as owner, owner.cursor() as cur:
            cur.execute(
                "SELECT n.nspname, n.nspacl, c.relname, c.relacl FROM pg_namespace n "
                "LEFT JOIN pg_class c ON c.relnamespace = n.oid "
                "WHERE n.nspname IN ('public', 'audit_fixture') ORDER BY 1, 3"
            )
            objects[database] = cur.fetchall()
    return roles, memberships, access, objects


def test_read_only_audit_distinguishes_pass_missing_evidence_and_excess_privilege(tmp_path):
    with server() as instance, closing(psycopg2.connect(instance.url(driver="postgresql"))) as owner:
        owner.autocommit = True
        with owner.cursor() as cur:
            for database in ("data", "control", "config"):
                cur.execute(f"CREATE DATABASE {database}")
            cur.execute("CREATE ROLE audit_fixture_runtime LOGIN CONNECTION LIMIT 2")
            cur.execute("CREATE ROLE audit_fixture_reader LOGIN PASSWORD 'test' CONNECTION LIMIT 3")
            cur.execute("GRANT pg_monitor TO audit_fixture_reader")
            cur.execute("REVOKE CONNECT ON DATABASE control FROM PUBLIC")
            cur.execute("GRANT CONNECT ON DATABASE control TO audit_fixture_reader")
        with closing(psycopg2.connect(instance.url("data", driver="postgresql"))) as data, data:
            with data.cursor() as cur:
                cur.execute("CREATE SCHEMA audit_fixture")
                cur.execute("CREATE TABLE audit_fixture.sample (id BIGINT)")
                cur.execute("GRANT USAGE ON SCHEMA audit_fixture TO audit_fixture_runtime")
                cur.execute("GRANT SELECT ON audit_fixture.sample TO audit_fixture_runtime")

        def audit():
            before = _read_audited_state(instance)
            run = subprocess.run(
                [sys.executable, str(SCRIPTS / "access_audit.py"), "--repo", str(REPO), "--platform", "postgres", "--json"],
                env={
                    "DATA_URL": instance.url("data", "audit_fixture_reader", driver="postgresql"),
                    "PYTHONPATH": str(REPO),
                    "HOME": str(tmp_path),
                },
                capture_output=True,
                text=True,
                timeout=20,
            )
            assert _read_audited_state(instance) == before
            return {row["id"]: row for row in json.loads(run.stdout)}

        clean = audit()
        for objective in ("IND", "CST", "SCH", "LPR"):
            assert clean[f"{objective}.postgres"]["result"] == "PASS"

        with owner.cursor() as cur:
            cur.execute("REVOKE CONNECT ON DATABASE control FROM audit_fixture_reader")
            cur.execute("SELECT has_database_privilege('audit_fixture_reader', 'control', 'CONNECT')")
            assert cur.fetchone() == (False,)
        with pytest.raises(psycopg2.OperationalError):
            with closing(psycopg2.connect(instance.url("control", "audit_fixture_reader", driver="postgresql"))):
                pass
        denied = audit()
        assert denied["SCH.postgres"]["result"] == "NOT_TESTED"
        assert denied["SCH.postgres"]["evidence"]["public_objects"] == {"data": 0, "control": None, "config": 0}
        for objective in ("IND", "CST", "LPR"):
            assert denied[f"{objective}.postgres"]["result"] == "PASS"

        with owner.cursor() as cur:
            cur.execute("GRANT CONNECT ON DATABASE control TO audit_fixture_reader")
            cur.execute("CREATE ROLE audit_fixture_excess LOGIN SUPERUSER CONNECTION LIMIT 1")
        excess = audit()
        assert excess["LPR.postgres"]["result"] == "FAIL"
        assert "audit_fixture_excess" in excess["LPR.postgres"]["evidence"]["superusers"]
        assert excess["IND.postgres"]["result"] == "PASS"
        assert excess["SCH.postgres"]["result"] == "PASS"
