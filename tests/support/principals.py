"""Test principals: a separate login per isolated test store, on PostgreSQL."""
import re

from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError


class AdapterError(ValueError):
    pass


def provision_runtime(engine, *, runtime_role: str, password: str) -> dict:
    """Provision a separate local-test principal without changing an existing password."""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", runtime_role) or not password:
        raise AdapterError(
            "A valid runtime principal and private password are required"
        )
    role = engine.dialect.identifier_preparer.quote(runtime_role)
    created = False
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        if conn.scalar(text("SELECT current_user=:r"), {"r": runtime_role}):
            raise AdapterError("Migration owner and runtime principal must differ")
        if not conn.scalar(
            text("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=:r)"),
            {"r": runtime_role},
        ):
            conn.execute(
                text(
                    f"CREATE ROLE {role} LOGIN PASSWORD :password NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION"
                ),
                {"password": password},
            )
            created = True
    candidate = create_engine(engine.url.set(username=runtime_role, password=password), hide_parameters=True)
    try:
        with candidate.connect() as conn:
            if conn.scalar(text("SELECT 1")) != 1:
                raise AdapterError("Runtime credential validation failed")
    except DBAPIError:
        raise AdapterError(
            "Runtime credential validation failed; existing passwords were not changed"
        ) from None
    finally:
        candidate.dispose()
    return {"created": created}
