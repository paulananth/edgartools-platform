"""Pure control-envelope primitives shared without importing a runtime owner."""

from __future__ import annotations

import json

# Each database engine's driver, when a URL names none.
DRIVERS = {"postgresql": "postgresql+psycopg2", "mysql": "mysql+pymysql", "mssql": "mssql+pymssql"}


class Blocked(ValueError):
    """Execution cannot safely reconstruct or verify its frozen scope."""


def sets_up(engine, schema: str) -> None:
    """Refuse a setup of a store a group owns by a login that can make roles (the administrator). What it created there
    would not be the group's, so the deployment login could not change it; and it would run the group's triggers and
    functions with the administrator's rights. PostgreSQL only: the other engines have no such group. The engine is
    the caller's, so this module imports no database library."""
    if engine.dialect.name != "postgresql":
        return
    with engine.connect() as conn:
        refused = conn.exec_driver_sql(
            "SELECT NOT o.rolcanlogin AND o.rolname <> current_user AND (me.rolcreaterole OR me.rolsuper) "
            "FROM pg_namespace n JOIN pg_roles o ON o.oid = n.nspowner JOIN pg_roles me ON me.rolname = current_user "
            "WHERE n.nspname = %(schema)s", {"schema": schema}).scalar()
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
