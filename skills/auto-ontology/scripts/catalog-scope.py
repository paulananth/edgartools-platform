#!/usr/bin/env python3
"""Make AutoOntology import only the stores' tables: save each source's connection in it with a pattern of the tables to skip.

Run by `catalog-services.sh sync-auto` before the ingestion service starts. A database's extensions hold relations every login can read,
which the owner login cannot revoke, and only a saved connection can skip a table (one in CONNECTION_STRINGS cannot). The next import
removes the skipped tables it holds. AutoOntology stores the reader's password unencrypted in its own database, which the
operator accepted for a SELECT-only login and a database only this machine reaches. Prints counts and error types only.
"""

import argparse
import importlib.util
import json
import re
import socket
import struct
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

import psycopg

spec = importlib.util.spec_from_file_location("readers", Path(__file__).with_name("catalog-readers.py"))
readers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readers)


def skipped(stores, readable):
    """The names to skip, sorted: every readable (schema, table) outside the stores. AutoOntology matches a table's name without its
    schema, so a name a store also uses is refused: skipping it would drop the store's table."""
    outside = {table for schema, table in readable if schema not in stores}
    if outside & {table for schema, table in readable if schema in stores}:
        raise ValueError("A table outside the stores has the name of a store's table")
    return sorted(outside)


def connection(url, names):
    """AutoOntology's saved form of the reader's URL, skipping exactly these table names."""
    parsed = urlsplit(url)
    return {"type": "postgresql", "host": parsed.hostname, "port": str(parsed.port or 5432), "user": unquote(parsed.username),
            "password": unquote(parsed.password), "database": unquote(parsed.path.lstrip("/")),
            "table_deny_regex": f"^(?:{'|'.join(map(re.escape, names))})$" if names else ""}


def save(call, wanted):
    """Create the connection, or change the one saved for its database."""
    saved = {each["database_name"] for each in call("/api/connections")["data"]}
    name = wanted["database"]
    if name in saved:
        call("/api/connections/" + quote(name, safe=""), {"connection": wanted}, "PUT")
    else:
        call("/api/connections", {"connection": wanted}, "POST")
    held = [each["connection"] for each in call("/api/connections")["data"] if each["database_name"] == name]
    if [each.get("table_deny_regex") for each in held] != [wanted["table_deny_regex"]]:
        raise ValueError("AutoOntology does not hold the tables to skip")


def refuses_plain(url):
    """Whether the server says a connection without TLS is not allowed (SQLSTATE 28000), before it asks for a password. A saved
    connection has no TLS setting, so the server must insist. Ask only after the same login has connected with TLS: the code also
    means a user, database or address with no access. Any other answer, or none, is no proof. No password is sent."""
    parsed = urlsplit(url)
    asked = b"".join(each.encode() + b"\0" for each in (
        "user", unquote(parsed.username), "database", unquote(parsed.path.lstrip("/")))) + b"\0"
    try:
        with socket.create_connection((parsed.hostname, parsed.port or 5432), timeout=10) as server, server.makefile("rb") as answer:
            server.sendall(struct.pack("!ii", len(asked) + 8, 196608) + asked)  # 196608: version 3.0 of the protocol
            kind, length = struct.unpack("!ci", answer.read(5))
            return kind == b"E" and b"C28000" in answer.read(length - 4).split(b"\0")
    except (OSError, struct.error):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--reader-env", required=True, type=Path)
    parser.add_argument("--auto-env", required=True, type=Path)
    args = parser.parse_args()
    try:
        urls = readers.load_env(args.reader_env.expanduser())
        call = readers.signed_in(readers.load_env(args.auto_env.expanduser()))
        for source in json.loads(args.config.read_text())["sources"]:
            url = urls[source["variable"]]
            with psycopg.connect(url, connect_timeout=10, options="-c default_transaction_read_only=on") as db, db.cursor() as cur:
                names = skipped(source["stores"], readers.readable(cur))
            if not refuses_plain(url):  # asked of a server that has just answered, so a refusal is not an unreachable server
                raise ValueError("The source accepts a connection without TLS")
            save(call, connection(url, names))
            print(json.dumps({"source": source["variable"], "tables_skipped": len(names)}), flush=True)
    except Exception as error:  # noqa: BLE001 - a driver's or HTTP error may hold the password
        print(json.dumps({"status": "failed", "error_type": type(error).__name__}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
