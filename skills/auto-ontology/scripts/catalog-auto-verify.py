#!/usr/bin/env python3
"""Read back catalog inventory and embeddings; optionally remove what deleted tables left, or enable semantic compilation."""

import argparse
import importlib.util
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

import psycopg

spec = importlib.util.spec_from_file_location(
    "readers", Path(__file__).with_name("catalog-readers.py")
)
readers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readers)
# The upstream Compose file's fixed names of the two containers that connect to the sources.
CONTAINERS = ("auto-ontology", "auto-ontology-ingestion-service")


def judge(stores, catalog, readable, embedded):
    """catalog {(schema, table): (table id, [column ids])} as the consumer lists it; readable {(schema, table): columns} as the
    reader reads the database; embedded {ids of the stores' embedded objects}. The stores' tables must match the database's by name
    and column count, each of them and their columns be embedded, and no relation outside the stores be listed."""
    inside = {key: ids for key, ids in catalog.items() if key[0] in stores}
    expected = {key: columns for key, columns in readable.items() if key[0] in stores}
    objects = {table for table, _ in inside.values()} | {column for _, columns in inside.values() for column in columns}
    listed = {key: len(columns) for key, (_, columns) in inside.items()}
    outside = len(catalog) - len(inside)
    return {"tables": len(inside), "columns": sum(listed.values()), "expected_tables": len(expected),
            "expected_columns": sum(expected.values()), "embedded": len(objects & embedded),
            "not_embedded": len(objects - embedded), "outside_the_stores": outside,
            "confirmed": listed == expected and not outside and objects <= embedded}


LEFT_OVER = {
    "term": """NOT EXISTS (SELECT 1 FROM table__term l WHERE l.term_id=o.id)
        AND NOT EXISTS (SELECT 1 FROM sql_attribute__term l WHERE l.term_id=o.id)
        AND NOT o.name_certified AND NOT o.description_certified AND o.imported_id IS NULL""",
    "column_attribute": "o.table_id<>'' AND NOT EXISTS (SELECT 1 FROM catalog_table t WHERE t.id=o.table_id)",
}


def reads_outside(expression, outside):
    """Whether a statement names a relation of one of the database's schemas outside the stores, quoted or not, in any case."""
    return any(re.search(rf'(?<![\w"."])("{re.escape(schema)}"|{re.escape(schema)}(?![\w$]))\s*\.', expression or "",
                         0 if schema != schema.lower() else re.IGNORECASE) for schema in outside)


def left_over(cur, outside=None, remove=False):
    """How many generated terms, column attributes and SQL attributes belong to nothing AutoOntology can still read: a term or column
    attribute of no table it holds, and, given the database's schemas outside the stores, a generated SQL attribute whose statement names one. Deleting a table
    leaves them, and no route of AutoOntology deletes them after it; they still take places in a question's search. A term a person
    certified or imported, or that a SQL attribute uses, is never one, nor is an attribute saved with no table, nor a SQL attribute a person
    wrote or certified. `remove` deletes them and their search rows, the SQL attributes first, so a term only they used goes too."""
    found = []
    if outside is not None:
        cur.execute("SELECT id, expression FROM sql_attribute WHERE source <> 'manual' AND NOT certified")
        found += [one for one, expression in cur.fetchall() if reads_outside(expression, outside)]
        if remove:
            cur.execute("DELETE FROM sql_attribute__term WHERE attribute_id = ANY(%s)", (found,))
            cur.execute("DELETE FROM sql_attribute WHERE id = ANY(%s)", (found,))
    for table, alone in LEFT_OVER.items():
        cur.execute(f"{'DELETE' if remove else 'SELECT id'} FROM {table} o WHERE {alone}{' RETURNING id' if remove else ''}")
        found += [row[0] for row in cur.fetchall()]
    if remove:
        cur.execute("DELETE FROM vdb.semantic_layer WHERE langchain_metadata->>'id' = ANY(%s)", (found,))
    return len(found)


def remove_left_over(cur, running, outside=None):
    """Remove what is left over while no compilation can add a term. The lock holds back every write of a term until this transaction
    ends; `running` alone is not enough, since AutoOntology also answers "not running" when it cannot reach the service that compiles."""
    cur.execute("SET LOCAL lock_timeout = '5s'")  # other writes queue behind a waiting lock
    cur.execute("LOCK TABLE term IN SHARE ROW EXCLUSIVE MODE")
    if running():
        raise ValueError("Wait for the semantic compilation to end")
    return left_over(cur, outside, remove=True)


def unconnected(running, approved):
    """The containers whose running CONNECTION_STRINGS are not the approved readers, in order."""
    return [name for name, value in running.items() if value.split(",") != approved]


def running_connections():
    """Each model container's CONNECTION_STRINGS as it runs: a Compose file can override the env file's value. A
    container that does not answer in 30 s reads as empty, so it is named, never waited on."""
    return {name: connection(name) for name in CONTAINERS}


def connection(name, timeout=30):
    try:
        return subprocess.run(["docker", "exec", name, "printenv", "CONNECTION_STRINGS"],
                              capture_output=True, text=True, timeout=timeout).stdout.strip()
    except subprocess.TimeoutExpired:
        return ""


def application(env, writes=False):
    """A connection to AutoOntology's own local database, never a source store; read-only unless it writes."""
    return psycopg.connect(
        host=env["POSTGRES_HOST"], port=env["POSTGRES_PORT"], dbname=env["POSTGRES_DATABASE"], user=env["POSTGRES_USER"],
        password=env["POSTGRES_PASSWORD"], connect_timeout=10,
        options=f"-c default_transaction_read_only={'off' if writes else 'on'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auto-env", required=True, type=Path)
    parser.add_argument("--reader-env", required=True, type=Path)
    parser.add_argument(
        "--config",
        type=Path,
        required=True,
    )
    parser.add_argument("--enable-compilation", action="store_true")
    parser.add_argument("--remove-left-over", action="store_true",
                        help="Delete the terms and attributes left in AutoOntology's own database by deleted tables, and generated SQL attributes that read outside the stores")
    args = parser.parse_args()
    try:
        env = readers.load_env(args.auto_env.expanduser())
        sources = readers.load_env(args.reader_env.expanduser())
        allowed = {
            source["variable"]
            for source in json.loads(args.config.read_text())["sources"]
        }
        source_keys = {key for key in sources if key.endswith("_DATABASE_URL")}
        if source_keys != allowed:
            raise ValueError(
                "Reader file differs from the approved source configuration"
            )
        approved = [sources[source["variable"]] for source in json.loads(args.config.read_text())["sources"]]
        differing = unconnected(running_connections(), approved)
        if differing:
            print(json.dumps({"status": "failed", "not_running_the_approved_readers": differing}))
            return 1
        call = readers.signed_in(env)
        databases = call("/api/datasources/dbs")["data"]
        if {db["name"] for db in databases} != {
            unquote(urlsplit(sources[key]).path.lstrip("/")) for key in allowed
        }:
            raise ValueError(
                "Consumer catalog contains sources outside the approved scope"
            )
        confirmed = True
        outside = set()
        for key, url in sorted(sources.items()):
            if not key.endswith("_DATABASE_URL"):
                continue
            readers.verify(url)
            name = unquote(urlsplit(url).path.lstrip("/"))
            match = [db for db in databases if db["name"] == name]
            if len(match) != 1:
                raise ValueError("Source database missing or ambiguous in catalog")
            stores = next(item["stores"] for item in json.loads(args.config.read_text())["sources"] if item["variable"] == key)
            catalog = {
                (table["schema_name"], table["name"]): (table["id"], [column["id"] for column in call("/api/columns/" + table["id"])["data"]["columns"]])
                if table["schema_name"] in stores else None
                for schema in call("/api/schemas/" + match[0]["id"])["schemas"]
                for table in call("/api/tables/" + schema["id"])["data"]
            }
            with (
                psycopg.connect(
                    url,
                    connect_timeout=10,
                    options="-c default_transaction_read_only=on",
                ) as connection,
                connection.cursor() as cur,
            ):
                readable = readers.readable(cur)
                cur.execute("SELECT nspname FROM pg_namespace WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'")
                outside |= {row[0] for row in cur.fetchall()} - set(stores)
            with application(env) as connection, connection.cursor() as cur:
                cur.execute(
                    """SELECT DISTINCT langchain_metadata->>'id' FROM vdb.data_objects_layer
                    WHERE database_name=%s AND langchain_metadata->>'schema_name' = ANY(%s) AND embedding IS NOT NULL""",
                    (name, stores),
                )
                embedded = {row[0] for row in cur.fetchall()}
            result = judge(stores, catalog, readable, embedded)
            confirmed = confirmed and result["confirmed"]
            print(json.dumps({"source": key, **result}), flush=True)
        with application(env, writes=args.remove_left_over) as connection, connection.cursor() as cur:
            if args.remove_left_over:
                if not confirmed:
                    raise ValueError("Confirm the catalog before removing what is left over")
                removed = remove_left_over(cur, lambda: call("/api/semantic-compilation/status").get("running"), outside)
                print(json.dumps({"left_over_removed": removed}))
            left = left_over(cur, outside)
        confirmed = confirmed and not left
        print(json.dumps({"left_over": left}), flush=True)
        if args.enable_compilation:
            if not confirmed:
                raise ValueError("Complete catalog embeddings before compiling")
            call("/api/configurations/semantic-compilation", {"enabled": True}, "PUT")
        status = call("/api/semantic-compilation/status")
        print(
            json.dumps(
                {
                    "semantic_running": status.get("running"),
                    "semantic_success_recorded": bool(status.get("last_success_at")),
                    "semantic_failure_recorded": bool(status.get("last_failure_at")),
                }
            )
        )
        return 0 if confirmed else 1
    except Exception as error:  # noqa: BLE001 - prevent credential-bearing exceptions reaching stderr
        print(json.dumps({"status": "failed", "error_type": type(error).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
