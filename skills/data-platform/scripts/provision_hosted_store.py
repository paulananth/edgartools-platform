#!/usr/bin/env python3
"""Give a fresh hosted PostgreSQL instance the stores' logins and three databases, from the stores folder's duty files.

    python <this skill>/scripts/provision_hosted_store.py --service <pg service>            # lists what it would do
    python <this skill>/scripts/provision_hosted_store.py --service <pg service> --confirm  # does it

A duty is one login and one file in the stores folder (default ~/.config/edgartools/hosted/), each holding one URL of that login a
database: the data database (mdm, rdm, silver), the control database (bookkeeping, change_journal) and the config database (rules), as
`edgar_warehouse.database_connections` names them. The files: `owner.env` (the instance's administrator), `worker.env` (the loader, `edgar_loader`), `governance.env` (the governance
login), `reader.env` (the diagnostic login, `ops_reader`) and `deployer.env` (the deployment login, `deployer`, which
changes any store's schema: every store schema and object belongs to the group `store_owner`, which the administrator and the
deployer are both in). A missing duty file is made with a new password, and a file missing a
database's URL is given it, for the same login; a login is created with
the password its file already holds, so none is rotated. The administrator comes from the PostgreSQL service the instance's creation
saved (~/.pg_service.conf and ~/.pgpass); every file then takes the new instance's address, and the owner file the administrator's
new password. Prints names and counts only, never an address or a password.
The schemas come next (docs/runbooks/edgar-intelligence/init.md, "Initialize a hosted store", step 3).
"""

from __future__ import annotations

import argparse
import configparser
import os
import re
import secrets
import shlex
import sys
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit
from uuid import uuid4

from edgar_warehouse.database_connections import DATABASES as GROUPS_OF_STORES, url_variable

DATABASES = tuple(GROUPS_OF_STORES)  # data, control, config
SETTINGS = {url_variable(stores[0]): database for database, stores in GROUPS_OF_STORES.items()}  # each URL and its database
OWNER_FILE = "owner.env"
# Each duty: its file, its login, the databases it connects to and the group roles that carry its privileges. A group holds
# what its store's `init` grants it; the login holds nothing of its own, so no login can create anything (ddl_free checks the loader).
RUNTIME_ROLES = ("mdm_runtime", "rdm_runtime", "rules_agent", "bookkeeping_runtime", "change_journal_runtime", "silver_runtime")
CONFIG_ONLY = ("config",)  # the Rules Database alone
LOADER = "edgar_loader"
GOVERNANCE = "governance"
RULES_DEPLOYER = "rules_deployer"  # the agent that deploys a merge rule: adds a policy to the Rules Database's policy table, nothing else
DEPLOYER = "deployer"  # the one login for database deployment: it acts as OWNER_GROUP, and makes no role and no database
OWNER_GROUP = "store_owner"  # owns every store schema and object, so any member deploys any of them
READER = "ops_reader"  # production support: sessions, locks and statistics (pg_monitor) and SELECT on every table, never a write
DUTIES = {
    "worker.env": (LOADER, DATABASES, RUNTIME_ROLES),
    "governance.env": (GOVERNANCE, DATABASES, ("mdm_governance", "rules_governance")),
    "reader.env": (READER, DATABASES, ("pg_monitor",)),
    "rules-deployer.env": (RULES_DEPLOYER, CONFIG_ONLY, ("rules_policy_deployer",)),
    "deployer.env": (DEPLOYER, DATABASES, (OWNER_GROUP,)),
}
# Groups put into other groups: the Bookkeeping worker duty, and the Rules agent's access for Rules governance.
GROUPS = {"bookkeeping_control": ("bookkeeping_runtime",), "rules_agent": ("rules_governance",)}
BUILT_IN = {"pg_monitor"}
LINE = re.compile(r"^(export )?([A-Z_]+)=(.*)$")


class Refused(ValueError):
    """A refusal this script words itself, so its text holds no address and no password."""


def private_write(path: Path, value: str) -> None:
    temporary = path.with_name(path.name + "." + uuid4().hex)
    with open(temporary, "w", opener=lambda p, flags: os.open(p, flags, 0o600)) as out:
        out.write(value)
        out.flush()
        os.fsync(out.fileno())
    temporary.replace(path)


def _value(raw: str) -> str:
    words = shlex.split(raw) if raw else [""]
    return words[0] if words else ""


def read_urls(folder: Path, name: str) -> dict[str, str]:
    """The file's URLs by setting; empty when the file is absent."""
    path = folder / name
    found = {}
    for line in path.read_text().splitlines() if path.exists() else ():
        match = LINE.match(line.strip())
        if match and match[2] in SETTINGS and _value(match[3]).startswith("postgres"):
            found[match[2]] = _value(match[3])
    return found


def read_url(folder: Path, name: str) -> str | None:
    """The file's login as a URL: its URLs name the same login and password, each its own database. None when the file holds
    none; a file whose URLs name two logins, or a URL naming another database, is refused. A database it does not name yet is
    added by `complete`."""
    found = read_urls(folder, name)
    if not found:
        return None
    for setting, url in found.items():
        if urlsplit(url).path.strip("/") != SETTINGS[setting]:
            raise Refused(f"{name}: {setting} must name the {SETTINGS[setting]} database")
    if len({urlsplit(url).netloc for url in found.values()}) != 1:
        raise Refused(f"{name}: its URLs name two logins")
    return next(iter(found.values()))


def missing_settings(folder: Path, name: str) -> list[str]:
    """The databases' URLs a duty file that exists does not hold yet."""
    found = read_urls(folder, name)
    return [setting for setting in SETTINGS if setting not in found] if found else []


def complete(folder: Path, name: str) -> list[str]:
    """Add to a duty file the URL of each database it does not name: its own login on that database. Every other line stays
    (a loader file's settings), and its `unset` line (one is put first when the file has none) also clears the added names.
    The settings added."""
    url = read_url(folder, name)
    added = missing_settings(folder, name)
    if url is None or not added:
        return []
    part = urlsplit(url)
    lines = (folder / name).read_text().splitlines()
    if not any(line.split()[:1] == ["unset"] for line in lines):
        lines.insert(0, "unset")
    for number, line in enumerate(lines):
        if line.split()[:1] == ["unset"]:
            lines[number] = " ".join([line, *(setting for setting in added if setting not in line.split())])
    lines += [f"export {setting}={shlex.quote(urlunsplit(part._replace(path='/' + SETTINGS[setting])))}" for setting in added]
    private_write(folder / name, "\n".join(lines) + "\n")
    return added


def duty_file(url: str) -> str:
    """A duty file: one URL a database, each with the login and the address of `url`."""
    part = urlsplit(url)
    lines = [f"unset {' '.join(SETTINGS)}"] + [
        f"export {setting}={shlex.quote(urlunsplit(part._replace(path='/' + database)))}" for setting, database in SETTINGS.items()]
    return "\n".join(lines) + "\n"


def logins(folder: Path, admin: str) -> dict[str, tuple[str, set[str]]]:
    """Each duty's login with its one password and the databases it connects to, from the files that exist. A file that names
    another login than its duty's is refused: the file is the duty."""
    held: dict[str, tuple[str, set[str]]] = {}
    for name, (login, databases, _) in DUTIES.items():
        url = read_url(folder, name)
        if url is None:
            continue
        part = urlsplit(url)
        user = unquote(part.username or "")
        if user != login:
            raise Refused(f"{name} names {user or 'no login'}, and the {name.split('.')[0]} duty is {login}")
        held[login] = (unquote(part.password or ""), set(databases))
    if admin in held:
        raise Refused(f"{admin} is the administrator and cannot also be a duty login")
    return held


def readdress(url: str, host: str, port: int, admin: str, admin_password: str) -> str:
    """The URL on the new instance; the administrator's URL takes its new password."""
    part = urlsplit(url)
    user, password = unquote(part.username or ""), unquote(part.password or "")
    if user == admin:
        password = admin_password
    credentials = quote(user, safe="") + (":" + quote(password, safe="") if password else "")
    return urlunsplit((part.scheme, f"{credentials}@{host}:{port}", part.path, part.query, part.fragment))


def rewrite(folder: Path, host: str, port: int, admin: str, admin_password: str) -> int:
    changed = 0
    for name in (OWNER_FILE, *DUTIES):
        path = folder / name
        if not path.exists():
            continue
        lines = []
        for line in path.read_text().splitlines():
            match = LINE.match(line.strip())
            if match and match[2] in SETTINGS and _value(match[3]).startswith("postgres"):
                line = f"{match[1] or ''}{match[2]}={shlex.quote(readdress(_value(match[3]), host, port, admin, admin_password))}"
                changed += 1
            lines.append(line)
        private_write(path, "\n".join(lines) + "\n")
    return changed


def ensure_files(folder: Path, host: str, port: int, admin: dict[str, str] | None = None) -> list[str]:
    """Make each missing duty file with a new password for its login (and the owner file from the administrator). The names made."""
    made = []
    if admin is not None and not (folder / OWNER_FILE).exists():
        url = f"postgresql://{quote(admin['user'], safe='')}:{quote(admin['password'], safe='')}@{host}:{port}"
        private_write(folder / OWNER_FILE, duty_file(url))
        made.append(OWNER_FILE)
    for name, (login, _, _) in DUTIES.items():
        if (folder / name).exists() and read_url(folder, name):
            continue
        url = f"postgresql://{login}:{quote(secrets.token_urlsafe(24), safe='')}@{host}:{port}"
        private_write(folder / name, duty_file(url))
        made.append(name)
    return made


def owners(admin: str, group: str) -> list[str]:
    """The roles that own the stores' schemas: the administrator, and the owner group it hands them to."""
    return [admin, group]


def ddl_free(conn, role: str, database: str, group: str = OWNER_GROUP) -> None:
    """Refuse a login that could change a schema: a CREATE on any schema of the database, an object it owns, or the
    superuser, create-database or create-role flag."""
    with conn.cursor() as cur:
        cur.execute("""SELECT coalesce(string_agg(nspname, ','), '') FROM pg_namespace WHERE nspname !~ '^pg_'
                       AND nspname <> 'information_schema' AND pg_get_userbyid(nspowner) IN (current_user, %s)
                       AND has_schema_privilege(%s, oid, 'CREATE')""", (group, role))  # the stores' schemas; the platform's own are left alone
        creates = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM pg_class WHERE relowner = (SELECT oid FROM pg_roles WHERE rolname = %s)", (role,))
        owned = cur.fetchone()[0]
        cur.execute("""SELECT count(*) FROM pg_roles WHERE rolname = %s
                       AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls)""", (role,))
        privileged = cur.fetchone()[0]
    if creates:
        raise Refused(f"{role} can create in {database}: {creates}")
    if owned:
        raise Refused(f"{role} owns {owned} objects in {database}")
    if privileged:
        raise Refused(f"{role} is a superuser, or can create databases or roles")


def close_public_create(conn, database: str, confirm: bool, group: str = OWNER_GROUP) -> list[str]:
    """No login creates anything in the stores: CREATE on every schema the administrator owns is taken from PUBLIC, since PUBLIC's right
    is what gives every login the right. The platform's own schemas (another owner) are never changed and never checked."""
    from psycopg2 import sql

    done = []
    with conn.cursor() as cur:
        cur.execute("""SELECT n.nspname FROM pg_namespace n WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
                       AND pg_get_userbyid(n.nspowner) IN (current_user, %s)
                       AND has_schema_privilege('public', n.oid, 'CREATE') ORDER BY 1""", (group,))
        schemas = [row[0] for row in cur.fetchall()]
        for schema in schemas:
            done.append(f"{database}.{schema}: CREATE taken from PUBLIC")
            if confirm:
                try:
                    cur.execute(sql.SQL("REVOKE CREATE ON SCHEMA {} FROM PUBLIC").format(sql.Identifier(schema)))
                except Exception as error:  # noqa: BLE001  the driver's text can quote an address: its class only
                    raise Refused(f"{database}.{schema}: PUBLIC keeps CREATE ({type(error).__name__})") from None
                cur.execute("SELECT has_schema_privilege('public', %s, 'CREATE')", (schema,))  # a revoke by a non-owner changes nothing and says only a warning
                if cur.fetchone()[0]:
                    raise Refused(f"{database}.{schema}: PUBLIC keeps CREATE (the administrator does not own the schema)")
    return done


def read_everything(conn, reader: str, owner: str, database: str, confirm: bool, group: str = OWNER_GROUP) -> list[str]:
    """Production support reads every table: USAGE on each schema of the database, SELECT on its tables and views now and on those
    the owner creates later, and a refusal when the login could write one."""
    from psycopg2 import sql

    done = []
    with conn.cursor() as cur:
        cur.execute("""SELECT nspname FROM pg_namespace WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'
                       AND pg_get_userbyid(nspowner) = ANY(%s) ORDER BY 1""", (owners(owner, group),))  # the stores' schemas; the platform's own are not ours to grant
        schemas = [row[0] for row in cur.fetchall()]
        for schema in schemas:
            done.append(f"{database}.{schema}: {reader} reads every table, writes none")
            if confirm:
                name, who = sql.Identifier(schema), sql.Identifier(reader)
                cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(name, who))
                cur.execute(sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(name, who))
                cur.execute("SELECT rolname FROM pg_roles WHERE rolname = ANY(%s)", (owners(owner, group),))
                for (creator,) in cur.fetchall():  # a table either of them creates later is read too
                    cur.execute(sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA {} GRANT SELECT ON TABLES TO {}")
                                .format(sql.Identifier(creator), name, who))
        if confirm:
            cur.execute("""SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                           WHERE c.relkind IN ('r', 'p', 'v', 'm') AND n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
                           AND has_table_privilege(%s, c.oid, 'INSERT, UPDATE, DELETE, TRUNCATE')""", (reader,))
            if cur.fetchone()[0]:
                raise Refused(f"{reader} can write a table in {database}")
    return done


def owner_group(conn, admin: str, login: str, group: str, confirm: bool) -> list[str]:
    """The group that owns the stores, with the administrator and the deployment login in it; every session of the login
    acts as the group, so what it creates is the group's."""
    from psycopg2 import sql

    done = []
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (group,))
        if cur.fetchone() is None:
            done.append(f"create group {group}")
            if confirm:
                cur.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(group)))
        done.append(f"{login} acts as {group}, with {admin} in it too")
        if confirm:
            for member in (admin, login):
                cur.execute(sql.SQL("GRANT {} TO {}").format(sql.Identifier(group), sql.Identifier(member)))
            cur.execute(sql.SQL("ALTER ROLE {} SET role = {}").format(sql.Identifier(login), sql.Literal(group)))
    return done


# Each kind of object a schema holds, with its owner: what ALTER names it, and the catalog rows to read. A sequence a table
# column owns, an index and a table's row type follow their table; an extension's objects are the extension's.
_OBJECTS = (
    """SELECT CASE c.relkind WHEN 'v' THEN 'VIEW' WHEN 'm' THEN 'MATERIALIZED VIEW' WHEN 'S' THEN 'SEQUENCE' ELSE 'TABLE' END,
              format('%%I.%%I', n.nspname, c.relname)
       FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
       WHERE n.nspname = ANY(%(schemas)s) AND c.relkind IN ('r', 'p', 'v', 'm', 'S', 'f') AND c.relowner = %(admin)s::regrole
         AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = c.oid AND d.deptype IN ('a', 'i', 'e')
                         AND (c.relkind = 'S' OR d.deptype = 'e'))
       ORDER BY 1, 2""",
    """SELECT 'ROUTINE', p.oid::regprocedure::text FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
       WHERE n.nspname = ANY(%(schemas)s) AND p.proowner = %(admin)s::regrole
         AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e')
       ORDER BY 2""",
    """SELECT CASE t.typtype WHEN 'd' THEN 'DOMAIN' ELSE 'TYPE' END, format('%%I.%%I', n.nspname, t.typname)
       FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace
       WHERE n.nspname = ANY(%(schemas)s) AND t.typowner = %(admin)s::regrole AND t.typtype IN ('d', 'e', 'c')
         AND (t.typrelid = 0 OR EXISTS (SELECT 1 FROM pg_class c WHERE c.oid = t.typrelid AND c.relkind = 'c'))
       ORDER BY 2""")
_DEFAULT_KINDS = {"r": "TABLES", "S": "SEQUENCES", "f": "FUNCTIONS", "T": "TYPES"}


def _group_exists(conn, group: str) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (group,))
        return cur.fetchone() is not None


def hand_over(conn, admin: str, group: str, database: str, confirm: bool) -> list[str]:
    """Give the owner group every schema the administrator owns in the database, with its objects, the right to create a
    schema there, and the default privileges the administrator set. The database itself stays the administrator's. Only
    what the group does not hold yet, so a second run changes nothing."""
    from psycopg2 import sql

    done = []
    with conn.cursor() as cur:
        cur.execute("""SELECT nspname FROM pg_namespace WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'
                       AND nspname <> 'public' AND pg_get_userbyid(nspowner) = ANY(%s) ORDER BY 1""", (owners(admin, group),))
        schemas = [row[0] for row in cur.fetchall()]
        cur.execute("""SELECT EXISTS (SELECT 1 FROM pg_database d, aclexplode(d.datacl) a
                       WHERE d.datname = current_database() AND a.privilege_type = 'CREATE' AND a.grantee = %s::regrole)""", (group,))
        if not cur.fetchone()[0]:
            done.append(f"{database}: {group} may create a schema")
            if confirm:
                cur.execute(sql.SQL("GRANT CREATE ON DATABASE {} TO {}").format(
                    sql.Identifier(database), sql.Identifier(group)))
        cur.execute("SELECT nspname FROM pg_namespace WHERE nspname = ANY(%s) AND pg_get_userbyid(nspowner) = %s ORDER BY 1",
                    (schemas, admin))
        for (schema,) in cur.fetchall():
            done.append(f"{database}.{schema}: owned by {group}")
            if confirm:
                cur.execute(sql.SQL("ALTER SCHEMA {} OWNER TO {}").format(sql.Identifier(schema), sql.Identifier(group)))
        for query in _OBJECTS:
            cur.execute(query, {"schemas": schemas, "admin": admin})
            found = cur.fetchall()
            for kind, name in found:  # `name` is quoted by the server (%I, regprocedure)
                if confirm:
                    cur.execute(f"ALTER {kind} {name} OWNER TO " + sql.Identifier(group).as_string(cur))
            if found:
                done.append(f"{database}: {len(found)} objects to {group}")
        cur.execute("""SELECT n.nspname, d.defaclobjtype, a.privilege_type, pg_get_userbyid(a.grantee)
                       FROM pg_default_acl d JOIN pg_namespace n ON n.oid = d.defaclnamespace, aclexplode(d.defaclacl) a
                       WHERE d.defaclrole = %(admin)s::regrole AND a.grantee <> 0 AND a.grantee <> d.defaclrole
                         AND pg_get_userbyid(a.grantee) <> %(group)s
                         AND NOT EXISTS (SELECT 1 FROM pg_default_acl o, aclexplode(o.defaclacl) b
                                         WHERE o.defaclrole = %(group)s::regrole AND o.defaclnamespace = d.defaclnamespace
                                           AND o.defaclobjtype = d.defaclobjtype AND b.grantee = a.grantee
                                           AND b.privilege_type = a.privilege_type)
                       ORDER BY 1, 2, 3, 4""", {"admin": admin, "group": group})
        defaults = [row for row in cur.fetchall() if row[1] in _DEFAULT_KINDS]
        for schema, kind, privilege, grantee in defaults:
            if confirm:
                cur.execute(sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA {} GRANT {} ON {} TO {}").format(
                    sql.Identifier(group), sql.Identifier(schema), sql.SQL(privilege), sql.SQL(_DEFAULT_KINDS[kind]),
                    sql.Identifier(grantee)))
        if defaults:
            done.append(f"{database}: {len(defaults)} default privileges for what {group} creates")
    return done


def administrator(service: str) -> dict[str, str]:
    """Host, port, user and password of the service the instance's creation saved."""
    services = configparser.ConfigParser()
    services.read(Path(os.environ.get("PGSERVICEFILE", Path.home() / ".pg_service.conf")))
    if service not in services:
        raise Refused(f"no PostgreSQL service {service}: create the instance through the snowflake-postgres skill")
    entry = services[service]
    host, port, user = entry.get("host"), entry.get("port", "5432"), entry.get("user")
    for line in Path(os.environ.get("PGPASSFILE", Path.home() / ".pgpass")).read_text().splitlines():
        fields = re.split(r"(?<!\\):", line, maxsplit=4)
        if len(fields) == 5 and fields[0] in (host, "*") and fields[1] in (port, "*") and fields[3] in (user, "*"):
            return {"host": host, "port": port, "user": user, "password": fields[4].replace("\\:", ":")}
    raise Refused(f"no saved password for service {service}")


def existing_databases(conn) -> list[str]:
    with conn.cursor() as cur:
        cur.execute("SELECT datname FROM pg_database")
        there = {row[0] for row in cur.fetchall()}
    return [database for database in DATABASES if database in there]


def provision(conn, held: dict[str, tuple[str, set[str]]], admin: str, confirm: bool) -> list[str]:
    from psycopg2 import sql

    done = []
    groups_of = {login: groups for _, (login, _, groups) in DUTIES.items()}
    with conn.cursor() as cur:
        for role, (password, _) in sorted(held.items()):
            cur.execute("SELECT rolcanlogin FROM pg_roles WHERE rolname = %s", (role,))
            row = cur.fetchone()
            if row is None:
                done.append(f"create login {role}")
                if confirm:
                    cur.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD %s NOSUPERUSER NOCREATEDB NOCREATEROLE")
                                .format(sql.Identifier(role)), (password,))
            elif not row[0]:
                raise Refused(f"{role} exists and cannot log in")
        for login in sorted(held):
            for group in groups_of[login]:
                if group in BUILT_IN:
                    done.append(f"give {login} {group}: sessions, locks and statistics, no table")
                else:
                    cur.execute("SELECT rolcanlogin FROM pg_roles WHERE rolname = %s", (group,))
                    row = cur.fetchone()
                    if row is None:
                        done.append(f"create group {group}")
                        if confirm:
                            cur.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(group)))
                    elif row[0] and group not in held:  # a login: its privileges stay, its login ends
                        done.append(f"{group} stops being a login and stays a group")
                        if confirm:
                            cur.execute(sql.SQL("ALTER ROLE {} NOLOGIN").format(sql.Identifier(group)))
                    done.append(f"put {login} in {group}")
                if confirm:
                    cur.execute(sql.SQL("GRANT {} TO {}").format(sql.Identifier(group), sql.Identifier(login)))
        for group, members in GROUPS.items():
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (group,))
            made = any(group in groups for groups in groups_of.values())
            if cur.fetchone() is None and not made:
                done.append(f"create group {group}")
                if confirm:
                    cur.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(group)))
            for member in members:
                if not any(member in groups for groups in groups_of.values()):
                    raise Refused(f"no duty names {member}, which {group} needs")
                done.append(f"put {member} in {group}")
                if confirm:
                    cur.execute(sql.SQL("GRANT {} TO {}").format(sql.Identifier(group), sql.Identifier(member)))
        for database in DATABASES:
            cur.execute("SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = %s", (database,))
            row = cur.fetchone()
            if row is not None and row[0] != admin:
                raise Refused(f"{database} exists, owned by {row[0]}: reset it (the runbook's step 2), never adopt it")
            if row is None:
                done.append(f"create database {database}")
                if confirm:
                    cur.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(sql.Identifier(database), sql.Identifier(admin)))
            readers = sorted(role for role, (_, databases) in held.items() if database in databases and role != READER)
            done.append(f"{database}: connect for {', '.join(readers)} (never TEMPORARY: run-time code creates no table)")
            if confirm:
                cur.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(database)))
                for role in readers:  # readers hold CONNECT, never TEMPORARY
                    cur.execute(sql.SQL("REVOKE TEMPORARY ON DATABASE {} FROM {}").format(sql.Identifier(database), sql.Identifier(role)))
                    cur.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(database), sql.Identifier(role)))
                if READER in held:  # the diagnostic login reads catalogs and statistics: CONNECT, never a table
                    done.append(f"{database}: connect for {READER}")
                    cur.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(database), sql.Identifier(READER)))
            elif READER in held:
                done.append(f"{database}: connect for {READER}")
    return done


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--service", required=True, help="The PostgreSQL service the instance's creation saved")
    parser.add_argument("--stores", type=Path, default=Path.home() / ".config/edgartools/hosted")
    parser.add_argument("--confirm", action="store_true", help="Do it (without it, only list it)")
    args = parser.parse_args(argv)
    try:
        import psycopg2

        admin = administrator(args.service)
        if args.confirm:
            made = ensure_files(args.stores, admin["host"], int(admin["port"]), admin)
            if made:
                print(f"made {', '.join(made)} (a new password for each login it names)")
        else:
            missing = [name for name in (OWNER_FILE, *DUTIES) if not (args.stores / name).exists()]
            if missing:
                print(f"would make {', '.join(missing)}")
        for name in (OWNER_FILE, *DUTIES):  # every file is checked before any is changed
            read_url(args.stores, name)
        for name in (OWNER_FILE, *DUTIES):
            added = complete(args.stores, name) if args.confirm else missing_settings(args.stores, name)
            if added:
                print(f"{name}: {'added' if args.confirm else 'would add'} {', '.join(added)} (its own login, no new password)")
        held = logins(args.stores, admin["user"])
        conn = psycopg2.connect(host=admin["host"], port=admin["port"], user=admin["user"], password=admin["password"],
                                dbname="postgres", sslmode="require", connect_timeout=10)
        conn.autocommit = True
        try:
            for step in provision(conn, held, admin["user"], args.confirm):
                print(step)
            present = existing_databases(conn)  # a listing of a fresh instance has no database to look inside yet
        finally:
            conn.close()
        if DEPLOYER in held:
            with psycopg2.connect(host=admin["host"], port=admin["port"], user=admin["user"], password=admin["password"],
                                  dbname="postgres", sslmode="require", connect_timeout=10) as grouping:
                grouping.autocommit = True
                for step in owner_group(grouping, admin["user"], DEPLOYER, OWNER_GROUP, args.confirm):
                    print(step)
            for database in present:
                with psycopg2.connect(host=admin["host"], port=admin["port"], user=admin["user"], password=admin["password"],
                                      dbname=database, sslmode="require", connect_timeout=10) as handing:
                    handing.autocommit = True
                    if args.confirm or _group_exists(handing, OWNER_GROUP):
                        for step in hand_over(handing, admin["user"], OWNER_GROUP, database, args.confirm):
                            print(step)
                    else:
                        print(f"{database}: would hand its store schemas to {OWNER_GROUP}")
        for database in present:  # before any login is checked: PUBLIC's CREATE is what every login would hold
            with psycopg2.connect(host=admin["host"], port=admin["port"], user=admin["user"], password=admin["password"],
                                  dbname=database, sslmode="require", connect_timeout=10) as closing:
                closing.autocommit = True
                for step in close_public_create(closing, database, args.confirm):
                    print(step)
        if READER in held:
            for database in present:
                with psycopg2.connect(host=admin["host"], port=admin["port"], user=admin["user"], password=admin["password"],
                                      dbname=database, sslmode="require", connect_timeout=10) as reading:
                    reading.autocommit = True
                    for step in read_everything(reading, READER, admin["user"], database, args.confirm):
                        print(step)
        if args.confirm and LOADER in held:
            for database in present:
                with psycopg2.connect(host=admin["host"], port=admin["port"], user=admin["user"], password=admin["password"],
                                      dbname=database, sslmode="require", connect_timeout=10) as check:
                    ddl_free(check, LOADER, database)
            print(f"{LOADER} can create nothing in any of the {len(DATABASES)} databases")
        if args.confirm:
            print(f"{rewrite(args.stores, admin['host'], int(admin['port']), admin['user'], admin['password'])} URLs now name the new instance")
        else:
            print("Nothing changed. Run again with --confirm.")
    except Refused as refused:
        print(refused, file=sys.stderr)
        return 1
    except Exception as error:  # noqa: BLE001  a driver's or a URL parser's error can quote the address: its class only
        print(f"failed: {type(error).__name__}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
