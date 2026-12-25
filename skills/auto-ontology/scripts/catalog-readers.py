#!/usr/bin/env python3
"""Provision and verify restricted catalog readers; keep credentials in private files.

Run with PYTHONPATH=. uv run --no-project --with 'psycopg[binary]' --with sqlalchemy python.

A reader holds SELECT on every table and view of the stores (schemas) its source names, read from the database itself (operator, 2026-12-18:
"all 126, no exceptions"), and nothing else: no write privilege, and no schema-wide or future-table grant, so a table added later is
readable after the next provisioning. The withheld tables below are the one exception.

A source may also name `latest` views ({"schema.view": {of, filed_in, on, one_row_per, latest_by, numbers, any_yes, masters}}): a table that repeats a thing for
each filing of it, shown with one row each, from the latest filing, with the ids of its masters.

A source may withhold columns (`withheld`: {"schema.table": [columns]}; operator, 2026-12-24: a CUSIP is stored and never shown).
The reader is not granted that table; it reads a view of the table without those columns, under the table's own name, in the schema
`<schema>_shown`, which is one of its stores. Making the views needs SQLAlchemy.
"""

import argparse
import http.cookiejar
import json
import os
import secrets
import shlex
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit

import psycopg
from psycopg import sql


def load_env(path):
    """Read trusted shell configuration without losing shell-escaped URL characters."""
    result = subprocess.run(
        ["bash", "-c", 'set -ae; source "$1" >/dev/null; env -0', "catalog", str(path)],
        capture_output=True,
        check=True,
    )
    return dict(
        item.decode().split("=", 1)
        for item in result.stdout.split(b"\0")
        if b"=" in item
    )


def save_env(path, updates):
    path = Path(path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    old = path.read_text().splitlines() if path.exists() else []
    remaining = dict(updates)
    lines = []
    for line in old:
        key = line.removeprefix("export ").split("=", 1)[0].strip()
        if key in updates:
            if key in remaining:
                lines.append(key + "=" + shlex.quote(remaining.pop(key)))
        else:
            lines.append(line)
    lines.extend(key + "=" + shlex.quote(value) for key, value in remaining.items())
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write("\n".join(lines) + "\n")
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def pg_url(value):
    parsed = urlsplit(value)
    if not parsed.scheme.startswith("postgresql"):
        raise ValueError("A complete PostgreSQL URL is required")
    return urlunsplit(("postgresql", parsed.netloc, parsed.path, parsed.query, ""))


def verify(url, expected=None, plain_loopback=False):
    with (
        psycopg.connect(
            url,
            connect_timeout=10,
            options="-c default_transaction_read_only=on -c statement_timeout=10000",
        ) as connection,
        connection.cursor() as cur,
    ):
        cur.execute(
            "SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls FROM pg_roles WHERE rolname=current_user"
        )
        if cur.fetchone()[0]:
            raise ValueError("Catalog reader has administrative privileges")
        cur.execute("""SELECT count(*) FILTER (WHERE has_table_privilege(c.oid,'SELECT')),
            count(*) FILTER (WHERE has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES'))
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname NOT IN ('pg_catalog','information_schema')
            AND n.nspname NOT LIKE 'pg\\_%' AND c.relkind IN ('r','p','v','m','f')""")
        readable, writable = cur.fetchone()
        if expected is not None:
            cur.execute("""SELECT n.nspname || '.' || c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname NOT LIKE 'pg\\_%'
                AND c.relkind IN ('r','p','v','m','f') AND has_table_privilege(c.oid,'SELECT')
                AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid=c.oid AND d.deptype='e')""")  # an extension's own views are not the list's
            if {row[0] for row in cur.fetchall()} != set(expected):
                raise ValueError("Catalog reader can read relations other than its stores', or lacks one")
        cur.execute("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()")
        tls = bool(cur.fetchone()[0])
        loopback = urlsplit(url).hostname in ("127.0.0.1", "localhost", "::1")
        if not (tls or (plain_loopback and loopback)) or writable or not readable:
            raise ValueError(
                "Catalog reader needs TLS, readable relations and zero write privileges"
            )
        return {
            "readable_relations": readable,
            "writable_relations": writable,
            "tls": tls,
        }


def owner_url(owner, store):
    """The owner file's URL of the database that holds the source's store (bezalel.database_connections)."""
    from bezalel.database_connections import SCHEMA_STORES, store_url

    # a schema of views, such as `master`, belongs to the store whose tables it reads
    return store_url(SCHEMA_STORES.get(store, store), owner).render_as_string(hide_password=False)


def show(source, owner):
    """Make the views of the source's `<schema>_shown` schema anew, and no other view in it: each withheld table without its withheld
    columns, and each `latest` view. A view reads its table with its owner's rights, so the reader needs no grant on the table."""
    import sqlalchemy as sa

    from bezalel.reader_views import set_views

    withheld, latest = source.get("withheld", {}), source.get("latest", {})
    if not (withheld or latest):
        return
    [schema] = {name.split(".")[0] for name in [*withheld, *latest]}
    engine = sa.create_engine(sa.make_url(owner_url(owner, schema)).set(drivername="postgresql+psycopg"))
    try:
        def held(name):
            table = name.split(".")[1]
            columns = [column["name"] for column in sa.inspect(engine).get_columns(table, schema=schema)]
            hidden = set(withheld.get(name, ()))
            if missing := hidden - set(columns):
                raise ValueError(f"{name} has no column {', '.join(sorted(missing))} to withhold")
            return sa.table(table, *(sa.column(each) for each in columns if each not in hidden), schema=schema)

        selects = {}
        for name in withheld:
            table = held(name)
            selects[table.name] = sa.select(*table.c)
        for name, view in latest.items():
            filings = held(view["filed_in"]) if "filed_in" in view else None
            identifiers = sa.table("identifier", *map(sa.column, ["entity_id", "entity_type", "identifier_type", "value"]),
                                   schema="master")
            selects[name.split(".")[1]] = with_masters(latest_of(held(view["of"]), filings, view), identifiers, view)
        set_views(engine, f"{schema}_shown", {})  # a view cannot be replaced by one with fewer columns
        set_views(engine, f"{schema}_shown", selects)
    finally:
        engine.dispose()


def latest_of(rows, filings, view):
    """`rows`, with what their filing states when it is another table, one row for each `one_row_per`: the one from the latest
    filing by `latest_by`, a column of `numbers` compared as a whole number. An `any_yes` column says yes ('Y' or 'Yes') when
    any of those filings does, such as a fund marked first on a report later amended."""
    import sqlalchemy as sa

    filed = [] if filings is None else [column for column in filings.c if column.name not in rows.c]
    both = {column.name: column for column in [*rows.c, *filed]}
    group = [both[name] for name in view["one_row_per"]]
    order = [sa.cast(both[name], sa.BigInteger) if name in view.get("numbers", []) else both[name] for name in view["latest_by"]]
    place = sa.func.row_number().over(partition_by=group, order_by=[each.desc() for each in order])
    for name in view.get("any_yes", []):
        said = sa.func.max(sa.case((both[name].in_(["Y", "Yes"]), both[name]))).over(partition_by=group)
        both[name] = sa.func.coalesce(said, both[name]).label(name)
    query = sa.select(*both.values(), place.label("place"))
    if filings is not None:
        query = query.select_from(rows.join(filings, rows.c[view["on"]] == filings.c[view["on"]]))
    ranked = query.subquery()
    return sa.select(*(ranked.c[name] for name in both)).where(ranked.c.place == 1)


def with_masters(rows, identifiers, view):
    """`rows` with the id of each master its `masters` names, looked up by the identifier a column holds, so a query joins the
    master by id. A value that two masters hold gives no id, never two rows."""
    import sqlalchemy as sa

    if not view.get("masters"):
        return rows
    found = rows.subquery("latest")
    columns, joined = list(found.c), found
    for name, master in view["masters"].items():
        held = (sa.select(identifiers.c.value, sa.func.min(identifiers.c.entity_id).label("entity_id"))
                .where(identifiers.c.identifier_type == master["identifier_type"],
                       identifiers.c.entity_type == master["entity_type"])
                .group_by(identifiers.c.value).having(sa.func.count() == 1).subquery(name))
        joined = joined.outerjoin(held, held.c.value == found.c[master["column"]])
        columns.append(held.c.entity_id.label(name))
    return sa.select(*columns).select_from(joined)


def shared_password(saved, role):
    """The password saved for `role` in any source's URL, or None: one reader login serves every store, so its second source reuses it."""
    for value in saved.values():
        found = urlsplit(value)
        if found.password and unquote(found.username or "") == role:
            return unquote(found.password)
    return None


def relations(cur, schema):
    """Every table, view and foreign table of the schema, except an extension's own."""
    cur.execute("""SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname=%s AND c.relkind IN ('r','p','v','m','f')
        AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid=c.oid AND d.deptype='e') ORDER BY 1""", (schema,))
    return [name for (name,) in cur.fetchall()]


def readable(cur):
    """{(schema, table): column count} of every relation outside the system schemas that this login can read."""
    cur.execute("""SELECT n.nspname, c.relname, count(a.attnum)
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        LEFT JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
        WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname NOT LIKE 'pg\\_%'
        AND NOT c.relispartition AND c.relkind IN ('r','p','v','m','f') AND has_table_privilege(c.oid,'SELECT')
        GROUP BY c.oid, n.nspname, c.relname""")
    return {(schema, table): columns for schema, table, columns in cur.fetchall()}


class Stay(urllib.request.HTTPRedirectHandler):
    """Follow no redirect: a password is for the address given. A redirect is then answered as an HTTP error."""

    def redirect_request(self, *args):
        return None


def signed_in(env):
    """A function that calls AutoOntology's web application as its administrator: call(path, body, method) -> the parsed answer."""
    origin = env["APP_URL"].rstrip("/")
    opener = urllib.request.build_opener(Stay, urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(path, body=None, method=None):
        request = urllib.request.Request(
            origin + path,
            data=None if body is None else json.dumps(body).encode(),
            method=method,
            headers={"Content-Type": "application/json", "Origin": origin},
        )
        with opener.open(request, timeout=30) as response:
            return json.load(response)

    call("/api/auth/sign-in/email", {"email": env["AUTO_ONTOLOGY_ADMIN_EMAIL"], "password": env["AUTO_ONTOLOGY_ADMIN_PASSWORD"]})
    return call


def grant_tables(cur, schema, role, tables):
    """SELECT on these relations of the schema, one by one."""
    cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(sql.Identifier(schema), sql.Identifier(role)))
    for table in tables:
        cur.execute(sql.SQL("GRANT SELECT ON TABLE {}.{} TO {}").format(
            sql.Identifier(schema), sql.Identifier(table), sql.Identifier(role)))


def revoke_other_schemas(cur, role, stores):
    """Take back what the role was granted in a schema the source no longer names, so it reads its stores alone."""
    cur.execute("""SELECT DISTINCT n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE EXISTS (SELECT 1 FROM aclexplode(c.relacl) a WHERE a.grantee = (SELECT oid FROM pg_roles WHERE rolname=%s))""", (role,))
    for (schema,) in cur.fetchall():
        if schema not in stores:
            cur.execute(sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA {} FROM {}").format(sql.Identifier(schema), sql.Identifier(role)))
            cur.execute(sql.SQL("REVOKE USAGE ON SCHEMA {} FROM {}").format(sql.Identifier(schema), sql.Identifier(role)))


def provision(source, owner, reader_file, plain_loopback=False):
    """One reader login for one database: SELECT on every relation of each store (a schema of that database) the source names, the
    withheld tables excepted."""
    key = source["variable"]
    stores = source["stores"]
    endpoint = pg_url(owner_url(owner, stores[0]))
    parsed = urlsplit(endpoint)
    role = source["role"]
    withheld = source.get("withheld", {})
    show(source, owner)
    with psycopg.connect(endpoint, connect_timeout=10) as connection, connection.cursor() as cur:
        layers = [(store, [table for table in relations(cur, store) if f"{store}.{table}" not in withheld]) for store in stores]
    expected = [f"{schema}.{table}" for schema, tables in layers for table in tables]
    saved = load_env(reader_file) if reader_file.exists() else {}
    if key in saved:
        previous = urlsplit(saved[key])
        if (
            previous.hostname,
            previous.port,
            previous.path,
            previous.query,
            unquote(previous.username or ""),
        ) != (parsed.hostname, parsed.port, parsed.path, parsed.query, role):
            raise ValueError("Saved reader differs from the selected source or role")
        try:
            return saved[key], verify(saved[key], expected, plain_loopback)
        except (psycopg.OperationalError, ValueError):
            # A previous transaction may have rolled back after the local save, or a relation was added since: grant again.
            pass
    known = shared_password(saved, role)  # one login serves every store: its password is the one already saved for it
    password = known or secrets.token_urlsafe(36)
    new_url = urlunsplit(
        (
            "postgresql",
            quote(role, safe="")
            + ":"
            + quote(password, safe="")
            + "@"
            + parsed.netloc.rsplit("@", 1)[-1],
            parsed.path,
            parsed.query,
            "",
        )
    )
    # Save before database changes so a partial grant remains recoverable.
    save_env(reader_file, {key: new_url})
    with (
        psycopg.connect(endpoint, connect_timeout=10) as connection,
        connection.cursor() as cur,
    ):
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,))
        exists = bool(cur.fetchone())
        if exists and not known:
            raise ValueError(
                "Reader role already exists without saved credentials; refusing to adopt it"
            )
        if not exists:
            cur.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                ).format(sql.Identifier(role), sql.Literal(password))
            )
            cur.execute(
                sql.SQL("ALTER ROLE {} SET default_transaction_read_only=on").format(
                    sql.Identifier(role)
                )
            )
        cur.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(unquote(parsed.path.lstrip("/"))),
                sql.Identifier(role),
            )
        )
        revoke_other_schemas(cur, role, stores)
        for name in withheld:  # a grant an earlier provisioning made is taken back
            cur.execute(sql.SQL("REVOKE ALL ON TABLE {} FROM {}").format(sql.Identifier(*name.split(".")), sql.Identifier(role)))
        for schema, tables in layers:
            grant_tables(cur, schema, role, tables)
    return new_url, verify(new_url, expected, plain_loopback)


def on_this_machine(url):
    """The containers' name for this machine does not resolve on it; any other address is left alone."""
    parsed = urlsplit(url)
    if parsed.hostname != "host.docker.internal":
        return url
    return urlunsplit(parsed._replace(netloc=parsed.netloc.replace("host.docker.internal", "127.0.0.1")))


def prepare_models(auto_env):
    values = load_env(auto_env)
    default = values.get("DEFAULT_MODELS_API_KEY", "")

    def placeholder(value):
        return any(
            part in value.lower()
            for part in ("your-api-key", "your_api_key", "placeholder")
        )

    if not default or placeholder(default):
        raise ValueError("Configure the default model credential privately")
    updates = {
        key: default
        for key, value in values.items()
        if key.endswith("_API_KEY") and placeholder(value)
    }
    values.update(updates)
    endpoint = on_this_machine(values.get("EMBED_ENDPOINT") or values["DEFAULT_MODELS_ENDPOINT"])
    body = {
        "model": values["EMBED_MODEL"],
        "input": ["Catalog connectivity check"],
        "input_type": "passage",
    }
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/embeddings",
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + (values.get("EMBED_API_KEY") or default),
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if not result.get("data") or not result["data"][0].get("embedding"):
        raise ValueError("Model probe returned no embedding")
    if updates:
        save_env(auto_env, updates)
    print(
        json.dumps(
            {
                "embedding_probe": "confirmed",
                "placeholder_overrides_replaced": len(updates),
            }
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--owner-env", required=True, type=Path)
    parser.add_argument("--reader-env", required=True, type=Path)
    parser.add_argument("--auto-env", type=Path)
    parser.add_argument("--plain-loopback", action="store_true",
                        help="Accept a store without TLS when it is on this machine (a local test store)")
    args = parser.parse_args()
    try:
        config = json.loads(args.config.read_text())
        if args.auto_env:
            prepare_models(args.auto_env.expanduser())
        owner = load_env(args.owner_env.expanduser())
        urls = []
        for source in config["sources"]:
            url, result = provision(source, owner, args.reader_env.expanduser(), args.plain_loopback)
            if url:
                urls.append(url)
            print(json.dumps({"source": source["variable"], **result}), flush=True)
        if args.auto_env:
            save_env(args.auto_env.expanduser(), {"CONNECTION_STRINGS": ",".join(urls)})
            print(json.dumps({"configured_sources": len(urls)}))
    except Exception as error:  # noqa: BLE001 - prevent credential-bearing exceptions reaching stderr
        # Driver/HTTP exceptions may include passwords, addresses or source records.
        print(json.dumps({"status": "failed", "error_type": type(error).__name__}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
