"""Pure control-envelope primitives shared without importing a runtime owner."""

from __future__ import annotations

import json

# Each database engine's driver, when a URL names none.
DRIVERS = {"postgresql": "postgresql+psycopg2", "mysql": "mysql+pymysql", "mssql": "mssql+pymssql"}


class Blocked(ValueError):
    """Execution cannot safely reconstruct or verify its frozen scope."""


def sets_up(engine, schema: str) -> None:
    """Refuse a login that can make roles (the administrator) a setup of a store schema where someone else can act as the
    owner of the schema or of anything in it: their trigger, function or table default would run with the
    administrator's rights, and what the administrator created there would not be their group's to change. Someone else
    can act as an owner that has any member, or that logs in and is no superuser; an owner that cannot log in and has
    no member is nobody's to act as. A schema that does not exist yet is the login's to make. PostgreSQL only. The
    engine is the caller's, so this module imports no database library."""
    if engine.dialect.name != "postgresql":
        return
    with engine.connect() as conn:
        refused = conn.exec_driver_sql(
            "SELECT (me.rolcreaterole OR me.rolsuper) AND EXISTS ("
            "  SELECT 1 FROM pg_catalog.pg_namespace n CROSS JOIN LATERAL ("
            "    SELECT n.nspowner AS owner"
            "    UNION ALL SELECT c.relowner FROM pg_catalog.pg_class c WHERE c.relnamespace = n.oid"
            "    UNION ALL SELECT p.proowner FROM pg_catalog.pg_proc p WHERE p.pronamespace = n.oid"
            "    UNION ALL SELECT t.typowner FROM pg_catalog.pg_type t WHERE t.typnamespace = n.oid"
            "    UNION ALL SELECT f.proowner FROM pg_catalog.pg_trigger g JOIN pg_catalog.pg_class c ON c.oid = g.tgrelid"
            "              JOIN pg_catalog.pg_proc f ON f.oid = g.tgfoid WHERE c.relnamespace = n.oid AND NOT g.tgisinternal"
            "  ) x WHERE n.nspname = %(schema)s AND x.owner <> me.oid AND ("
            "    EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m WHERE m.roleid = x.owner) OR"
            "    EXISTS (SELECT 1 FROM pg_catalog.pg_roles r WHERE r.oid = x.owner AND r.rolcanlogin AND NOT r.rolsuper))) "
            "FROM pg_catalog.pg_roles me WHERE me.rolname = current_user", {"schema": schema}).scalar()
    if refused:
        raise Blocked(f"the {schema} store is a group's to change: set it up with the deployment login (deployer.env)")


def canonical(value) -> str:
    import edgar_control
    encoded = json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    try:
        return edgar_control.canonicalize(encoded)
    except UnicodeEncodeError:
        # Opaque processing metadata may contain lone surrogates until unused
        # columns are dropped. Preserve Python code points for native equality;
        # durable UTF-8 hashes and publication retain their existing refusal.
        return edgar_control.canonicalize_opaque(value)


def digest(value) -> str:
    import edgar_control
    return edgar_control.digest_json(json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False))


def source_policy_digest(policy: dict, source: str) -> str:
    """The digest of the part of the merge policy that acts on one source's files (the Rust crate slices it)."""
    import edgar_control
    return edgar_control.source_policy_digest(
        json.dumps(policy, separators=(",", ":"), ensure_ascii=False, allow_nan=False), source)


def reference(value: dict) -> dict:
    import edgar_control
    try:
        edgar_control.check_reference(json.dumps(value, ensure_ascii=False, allow_nan=False))
    except ValueError as error:
        raise Blocked(str(error)) from None
    return value
