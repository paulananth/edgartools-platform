"""Save Rust-prepared run checks against authoritative destination observations.

The store's own functions lock one run, recheck its counters, reject forged completion and
store the prepared state. Runtime logins receive EXECUTE only; direct control writes remain forbidden.
"""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from bezalel.control_contract import Blocked


class StaleObservation(Blocked):
    """The run changed after its completion observations were read."""


def execute_ddl(conn, statement):
    """Send compiled DDL verbatim; JSON colons and literal percent signs are SQL."""
    with conn.connection.driver_connection.cursor() as cursor:
        cursor.execute(statement)


def record_run_resume(engine, wire):
    return _record(engine, wire, "resume_run_prepared")


def record_run_checks(engine, wire):
    return _record(engine, wire, "record_run_checks")


def _record(engine, wire, operation):
    try:
        with engine.begin() as conn:
            conn.execute(text(f"SELECT bookkeeping.{operation}(:w)"), {"w": wire})
    except DBAPIError as error:
        contention = getattr(error.orig, "pgcode", None) in {"55P03", "40P01", "40001"}
        if "control_observations_changed" in str(error.orig) or contention:
            raise StaleObservation("Control observations changed; refresh before transition") from None
        raise
