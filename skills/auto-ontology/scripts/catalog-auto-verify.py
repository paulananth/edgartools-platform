#!/usr/bin/env python3
"""Read back catalog inventory and embeddings; optionally enable semantic compilation."""

import argparse
import http.cookiejar
import importlib.util
import json
import subprocess
import urllib.request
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
    """catalog {(schema, table): (table id, [column ids])} as the consumer lists it; readable {(schema, table): (columns,
    an extension's own)} as the reader reads the database; embedded {ids of the stores' embedded objects}. The stores'
    tables must match the database's by name and column count, and each of them and their columns be embedded; a
    relation outside the stores passes only as an extension's own, which every login can read."""
    inside = {key: ids for key, ids in catalog.items() if key[0] in stores}
    expected = {key: columns for key, (columns, _) in readable.items() if key[0] in stores}
    foreign = [key for key in catalog if key[0] not in stores and not readable.get(key, (0, False))[1]]
    objects = {table for table, _ in inside.values()} | {column for _, columns in inside.values() for column in columns}
    listed = {key: len(columns) for key, (_, columns) in inside.items()}
    return {"tables": len(inside), "columns": sum(listed.values()), "expected_tables": len(expected),
            "expected_columns": sum(expected.values()), "embedded": len(objects & embedded),
            "not_embedded": len(objects - embedded), "outside_the_stores": len(catalog) - len(inside),
            "not_an_extension": len(foreign),
            "confirmed": listed == expected and not foreign and objects <= embedded}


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
        origin = env["APP_URL"].rstrip("/")
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

        def call(path, body=None, method=None):
            request = urllib.request.Request(
                origin + path,
                data=None if body is None else json.dumps(body).encode(),
                method=method,
                headers={"Content-Type": "application/json", "Origin": origin},
            )
            with opener.open(request, timeout=30) as response:
                return json.load(response)

        call(
            "/api/auth/sign-in/email",
            {
                "email": env["AUTO_ONTOLOGY_ADMIN_EMAIL"],
                "password": env["AUTO_ONTOLOGY_ADMIN_PASSWORD"],
            },
        )
        databases = call("/api/datasources/dbs")["data"]
        if {db["name"] for db in databases} != {
            unquote(urlsplit(sources[key]).path.lstrip("/")) for key in allowed
        }:
            raise ValueError(
                "Consumer catalog contains sources outside the approved scope"
            )
        confirmed = True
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
                cur.execute("""SELECT n.nspname, c.relname, count(a.attnum),
                    EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid='pg_class'::regclass AND d.objid=c.oid
                        AND d.refclassid='pg_extension'::regclass AND d.deptype='e')
                    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                    LEFT JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
                    WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname NOT LIKE 'pg\\_%'
                    AND NOT c.relispartition AND c.relkind IN ('r','p','v','m','f') AND has_table_privilege(c.oid,'SELECT')
                    GROUP BY c.oid, n.nspname, c.relname""")
                readable = {(schema, table): (columns, extension) for schema, table, columns, extension in cur.fetchall()}
            # This is the consumer's own local application store, never a source store.
            with (
                psycopg.connect(
                    host=env["POSTGRES_HOST"],
                    port=env["POSTGRES_PORT"],
                    dbname=env["POSTGRES_DATABASE"],
                    user=env["POSTGRES_USER"],
                    password=env["POSTGRES_PASSWORD"],
                    connect_timeout=10,
                    options="-c default_transaction_read_only=on",
                ) as connection,
                connection.cursor() as cur,
            ):
                cur.execute(
                    """SELECT DISTINCT langchain_metadata->>'id' FROM vdb.data_objects_layer
                    WHERE database_name=%s AND langchain_metadata->>'schema_name' = ANY(%s) AND embedding IS NOT NULL""",
                    (name, stores),
                )
                embedded = {row[0] for row in cur.fetchall()}
            result = judge(stores, catalog, readable, embedded)
            confirmed = confirmed and result["confirmed"]
            print(json.dumps({"source": key, **result}), flush=True)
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
