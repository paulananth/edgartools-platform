#!/usr/bin/env python3
"""The gate before a load: the live stores, logins and mirror are ready for this load, or nothing starts.

    python readiness.py --stores <folder>   # reads every fact, prints PASS or FAIL per check, writes readiness.json on a full pass
    python readiness.py --stores <folder> --disposable   # a disposable store: no hardened loader role, mirror or reader login to ask for
    python readiness.py --list     # the checks, without reading anything
    python readiness.py --gold     # init's proof as well: every Gold view the configuration renders exists in Snowflake
    python readiness.py --build-engine   # rebuild the compiled engine from this checkout and record what it was built from

`load_jobs.py` refuses to start, resume or finish a load unless the stores folder's `readiness.json` was written by a full
pass for this store generation (the creation identity of its databases) in the last day. A reset of the databases or a day's age
makes the gate close again; a new commit does not, because every check reads live state and the code, its skills and the engine are
checked at build time (CI, then the image's smoke run). Every check is read-only and prints counts and names, never a connection value.
`--progress-step preflight` is for a hosted-store clear: it checks every
prerequisite except MIRRORED and never writes `readiness.json`. The final
`readiness` step checks MIRRORED after the mirror restart and read-back.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from bezalel.config_home import config_home

READY = "readiness.json"
MAX_AGE = timedelta(hours=24)
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
LOADER = "edgar_loader"
IMAGE_COMMIT = "COMMIT"  # in a loader image: the commit the build built it from, always a main commit
GUARDS = ("work_mem", "statement_timeout", "idle_in_transaction_session_timeout")
CHECKS = {
    "GUARDS": "The loader holds its connection limit, memory ceiling and timeouts",
    "REFERENCE": "RDM holds its published codes, and silver holds a table for every spec",
    "QUIET": "No load is running and the loader has no load session",
    "LOGINS": "Every duty file's login connects to the databases of its duty",
    "STATE": "The run's state file is this store's, or will be set aside, before any step runs",
    "REGISTERED": "The merge policy and every Dataset Contract are registered, and every worker profile is granted",
    "COMMIT": "This commit's merge rules are deployed, and the store holds each silver table with this commit's spec",
    "ACCOUNT": "The loader's store is an instance of the Snowflake account the load signs in to",
    "MIRRORED": "The managed mirror holds exactly the tables its record lists, each replicating, so Gold reads what the load writes",
}
INIT_CHECKS = {
    "GOLD": "Every Gold view the configuration renders exists, so the init build left no view out (a load needs no Gold, so a load's gate never asks)",
}
ALL_CHECKS = {**CHECKS, **INIT_CHECKS}
GOLD_READER = config_home() / "gold-analysis-reader" / "gold-analysis-reader.env"
MIRROR_OPERATOR = config_home() / "mirror-operator" / "mirror-operator.env"
# The databases each duty file's login connects to (owner.env connects to `postgres`): the loader and the reader every store
# database, governance only the two it deploys and registers rules in.
DUTY_DATABASES = {"worker.env": ("data", "control", "config"), "governance.env": ("data", "config"),
                  "reader.env": ("data", "control", "config")}


def now() -> datetime:
    return datetime.now(ZoneInfo("America/New_York"))


def image_commit(repo: Path) -> str:
    """The commit a loader image was built from, written by CI into the image; "" outside an image. A folder with `.git`
    is a checkout whatever files it holds, so a stray `COMMIT` file never stands in for git."""
    path = repo / IMAGE_COMMIT
    return path.read_text().strip() if path.is_file() and not (repo / ".git").exists() else ""


def gate(stores: Path, generation: str, at: datetime | None = None) -> str | None:
    """None when a load may start; otherwise why not, in a sentence."""
    path = stores / READY
    if not path.exists():
        return f"no {READY} in the stores folder: run readiness.py (the infrastructure is not known to be ready and tested)"
    try:
        record = json.loads(path.read_text())
        written = datetime.fromisoformat(record["at"])
    except (ValueError, KeyError):
        return f"{READY} cannot be read: run readiness.py again"
    if record.get("passed") is not True:
        return "the last readiness run failed: fix what it names and run readiness.py again"
    if not generation or record.get("generation") != generation:
        return "the stores were made again since the last readiness pass: run readiness.py again"
    if (at or now()) - written > MAX_AGE:
        return "the last readiness pass is more than a day old: run readiness.py again"
    return None


def next_record(previous: dict | None, results: list[dict], generation: str, at: datetime) -> dict | None:
    """The record a readiness run writes, or None to leave the record on disk. A run beside a load fails QUIET and nothing else;
    it must not close the gate under the scheduler running that load, so a passing record of this store stands."""
    failed = {r["id"] for r in results if not r["ok"]}
    if (failed == {"QUIET"} and previous and previous.get("passed") is True and generation
            and previous.get("generation") == generation):
        return None
    return {"passed": not failed and bool(generation), "at": at.isoformat(), "generation": generation,
            "checks": {r["id"]: r["ok"] for r in results}}


def evaluate(facts: dict, *, include_mirror: bool = True, include_gold: bool = False, hosted: bool = True) -> list[dict]:
    """Grade the load-readiness facts; a clear preflight defers only the mirror gate, init's proof adds Gold, and a
    disposable store (`hosted` false) has no Snowflake account or mirror to ask."""
    def check(cid, ok, evidence):
        return {"id": cid, "title": ALL_CHECKS[cid], "ok": bool(ok), "evidence": evidence}
    loader, ref = facts["loader"], facts["reference"]
    logins, state = facts["logins"], facts["state"]
    reg = facts["registered"]
    results = [
        # what the rules declare decides what must be there: a platform with no code set or source declares none
        check("REFERENCE", ref is not None and (ref["codes"] > 0 or ref["code_sets"] == 0) and ref["silver_tables"] >= ref["specs"], ref),
        check("QUIET", facts["loads_running"] == 0 and facts["loader_sessions"] == 0,  # None: the sessions were not read
              {"loads_running": facts["loads_running"], "loader_sessions": facts["loader_sessions"]}),
        check("LOGINS", bool(logins) and all(v == "answers" for v in logins.values()), logins),
        check("STATE", state is not None and state["verdict"] in ("fresh", "set aside", "same"), state),
        check("REGISTERED", reg is not None and reg["policies"] > 0 and (reg["datasets"] > 0 or reg["declared_datasets"] == 0)
              and reg["profiles_granted"] >= reg["profiles"] > 0, reg),
    ]
    if hosted:  # the loader's role hardening, its Snowflake account and the mirror exist only on the hosted deployment
        results.insert(0, check("GUARDS", loader is not None and (loader["limit"] or -1) > 0 and all(k in loader["settings"] for k in GUARDS),
                                None if loader is None else {"connection_limit": loader["limit"], "guards_set": sorted(k for k in GUARDS if k in loader["settings"])}))
        results.append(check("ACCOUNT", facts["account"] == "this account", {"store": facts["account"]}))
    if hosted and include_mirror:  # a clear's preflight asks neither: the clear can be what brings the store to this commit
        held = facts.get("commit")
        results.append(check("COMMIT", held is not None and held["rules_deployed"] and not held["other_specs"], held))
        results.append(check("MIRRORED", facts["mirror"] == "exact", {"mirror": facts["mirror"]}))
    if include_gold:
        results.append(check("GOLD", facts["gold"] == "built", {"gold": facts["gold"]}))
    return results


# --- gathering: each reads one fact, prints nothing sensitive, and returns None or False when it cannot ----------------


ENGINE_FILES = ("src", "Cargo.toml", "Cargo.lock", "pyproject.toml")


def engine_hash(crate: Path) -> str:
    """One hash of the engine's source: each file's relative path and bytes, in a fixed order."""
    digest = hashlib.sha256()
    for name in ENGINE_FILES:
        base = crate / name
        for path in sorted([base] if base.is_file() else base.rglob("*")):
            if path.is_file():
                digest.update(str(path.relative_to(crate)).encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def engine_marker() -> Path | None:
    try:
        import source_contract
    except ImportError:
        return None
    return Path(source_contract.__file__).parent / "BUILT_FROM"


def build_engine(repo: Path = REPO) -> int:
    """Install the engine from this checkout into the running environment and record the source it was built from."""
    crate = repo / "crates" / "source-contract"
    done = subprocess.run(["uv", "pip", "install", "--python", sys.executable, "--reinstall", str(crate)], check=False)
    marker = engine_marker()
    if done.returncode or marker is None:
        return 1
    marker.write_text(engine_hash(crate) + "\n")
    print("engine built and recorded")
    return 0


def loader_sessions(cur) -> int:
    """The sessions of the loader login that belong to a load: each load tags its sessions (`load_jobs.application_name`), so a
    read made with the same login (a status, a monitor) is not a load."""
    import load_jobs
    cur.execute("select count(*) from pg_stat_activity where usename = %s and application_name like %s",
                (LOADER, load_jobs.application_name("") + "%"))
    return cur.fetchone()[0]


def sql_facts(reader_env: dict, env: dict) -> tuple[dict | None, dict | None, int]:
    """(the loader's guards, the reference counts, the loader's sessions), read with the reader's and the loader's logins."""
    sys.path.insert(0, str(HERE))
    import load_jobs

    try:
        import psycopg2
        reader = load_jobs.in_database(load_jobs.data_url(reader_env), "postgres")
        with psycopg2.connect(reader, connect_timeout=10) as conn, conn.cursor() as cur:
            cur.execute("select rolconnlimit from pg_roles where rolname = %s", (LOADER,))
            limit = cur.fetchone()[0]
            cur.execute("select s.setconfig from pg_db_role_setting s join pg_roles r on r.oid = s.setrole where r.rolname = %s and s.setdatabase = 0", (LOADER,))
            config = cur.fetchone()
            sessions = loader_sessions(cur)
        loader = {"limit": limit, "settings": dict(item.split("=", 1) for item in (config[0] if config else []))}
    except Exception as unreadable:  # noqa: BLE001  a driver error can quote the address: the kind of error alone is said
        print(f"loader facts unreadable: {type(unreadable).__name__}", flush=True)
        return None, None, None
    try:
        from sqlalchemy import create_engine

        from bezalel.rdm.store import RDM
        from bezalel.silver_writer.tables import silver_schema

        def count(database: str, sql: str) -> int:
            with psycopg2.connect(load_jobs.in_database(load_jobs.data_url(env), database), connect_timeout=10) as conn, conn.cursor() as cur:
                cur.execute(sql)
                return cur.fetchone()[0]
        rules = Path(os.environ.get("BEZALEL_RULES_ROOT") or REPO / "install" / "rules")
        specs = len(list(rules.parent.joinpath("sources").glob("*/silver-*.yaml")))
        data = create_engine(load_jobs.in_database(load_jobs.data_url(env), "data"),
                              connect_args={"connect_timeout": 10})
        reference = {"codes": RDM(data).published_count(), "specs": specs,
                     "code_sets": len(list(rules.glob("reference/published/*/*"))),
                     "silver_tables": count("data", f"select count(*) from information_schema.tables where table_schema = '{silver_schema()}'")}
    except Exception as unreadable:  # noqa: BLE001  the kind of error alone is said: a driver error can quote the address
        print(f"reference facts unreadable: {type(unreadable).__name__}", flush=True)
        reference = None
    return loader, reference, sessions


def registration_facts(reader_env: dict, env: dict) -> dict | None:
    """What init's steps 5 to 7 leave: the policies and Dataset Contract readings the loader reads in the Rules Database, and the worker profiles Bookkeeping
    has granted (the reader's login sees the memberships). None when a fact cannot be read."""
    sys.path.insert(0, str(HERE))
    import load_jobs

    try:
        import psycopg2
        from sqlalchemy import create_engine

        from bezalel.rules import files, registry
        from bezalel.workers import PROFILES

        def one(source: dict, database: str, sql: str) -> int:
            with psycopg2.connect(load_jobs.in_database(load_jobs.data_url(source), database), connect_timeout=10) as conn, conn.cursor() as cur:
                cur.execute(sql)
                return cur.fetchone()[0]
        rules = create_engine(load_jobs.in_database(load_jobs.data_url(env), "config"),
                              connect_args={"connect_timeout": 10})
        with rules.connect() as conn:
            policies, datasets = registry.counts(conn)
        return {"policies": policies,
                "datasets": datasets,
                "declared_datasets": len(files.dataset_folders()),
                "profiles": len(PROFILES),
                "profiles_granted": one(reader_env, "control", "select count(*) from pg_auth_members m join pg_roles r on r.oid = m.roleid "
                                        "join pg_roles u on u.oid = m.member where u.rolname = 'bookkeeping_runtime' and r.rolname like 'bk\\_worker\\_%'")}
    except Exception:  # noqa: BLE001  a driver error can quote the address
        return None


def loads_running() -> int:
    listing = subprocess.run(["ps", "-Ao", "args"], capture_output=True, text=True, check=False).stdout
    return sum(1 for line in listing.splitlines() if re.search(r"load_jobs\.py|bezalel load ", line) and "readiness.py" not in line)


def login_facts(stores: Path, hosted: bool = True) -> dict:
    """Each duty file's login against each database of its duty, by the URL the file names for it: "answers", or the kind of
    failure. A duty file that names no URL for a store database is unreadable, so the gate never opens on a load that would
    stop at its first store call. A driver's error text can hold the address and the password, so only its class is kept."""
    import psycopg2
    sys.path.insert(0, str(HERE))
    import load_jobs
    from bezalel.database_connections import DATABASES, store_url

    found = {}
    for name in ("owner.env", *(n for n in DUTY_DATABASES if hosted or (stores / n).exists())):
        try:
            env = load_jobs.load_env(stores / name)
            url = load_jobs.data_url(env)
            if url is None:
                raise KeyError("no data database")
            urls = [load_jobs.in_database(url, "postgres")] if name == "owner.env" else [
                store_url(group[0], env).set(drivername="postgresql").render_as_string(hide_password=False)
                for database, group in DATABASES.items() if database in DUTY_DATABASES[name]]
        except Exception as exc:  # noqa: BLE001
            found[name] = f"unreadable ({type(exc).__name__})"
            continue
        state = "answers"
        try:
            for each in urls:
                psycopg2.connect(each, connect_timeout=10).close()
        except Exception as exc:  # noqa: BLE001
            state = f"does not answer ({type(exc).__name__})"
        found[name] = state
    return found


def state_facts(env: dict) -> dict | None:
    """What the scheduler will do with the run's state file: use it (same), start one (fresh) or set it aside, and how many done
    steps it holds, so a surprise is seen before a step runs."""
    import load_jobs
    try:
        url = load_jobs.data_url(env)
        generation = load_jobs.database_generation(url)
        path = load_jobs.LOGS / f"chain-{load_jobs.RUN}.log"
        text = path.read_text() if path.exists() else ""
        return {"verdict": load_jobs.state_verdict(text, load_jobs.store_id(url), generation),
                "done_steps": len(load_jobs.done_subpipelines(path)) if path.exists() else 0}
    except Exception:  # noqa: BLE001
        return None


def mirror_fact(listing=None) -> str:
    """"exact" when the mirror's listing is its record, every table REPLICATING; else what differs, or why it was not read. The
    listing is read as the mirror operator, the one identity that may (a key pair; nothing of its file is printed)."""
    sys.path.insert(0, str(REPO / "skills" / "data-platform" / "scripts" / "exposure"))
    import mirror_sql
    try:
        managed, exposure = mirror_sql.load_list(mirror_sql.MANAGED), mirror_sql.load_list(mirror_sql.EXPOSURE)
        rows = (listing or run_as_mirror_operator)(mirror_sql.verify(managed))
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            return "unreadable (the mirror operator could not list the mirror)"
        mirror_sql.readback(managed, exposure, [{k.lower(): v for k, v in row.items()} for row in rows])
    except SnowflakeRefused as refused:
        return f"unreadable (Snowflake error {refused})"
    except SystemExit as refused:
        return str(refused) or "the listing is empty"
    except Exception as exc:  # noqa: BLE001
        return f"unreadable ({type(exc).__name__})"
    return "exact"


def account_fact(url: str, listing=None) -> str:
    """"this account" when the store the loader writes is one of the instances the mirror operator's account lists, so a worker
    file or a logins secret that still names another account's instance stops the load. Only the verdict is printed."""
    try:
        host = (urlsplit(url).hostname or "").lower()
        rows = (listing or run_as_mirror_operator)("SHOW POSTGRES INSTANCES")
        hosts = {str(value).lower() for row in rows for key, value in row.items() if key.lower() == "host" and value}
    except SnowflakeRefused as refused:
        return f"unreadable (Snowflake error {refused})"
    except Exception as exc:  # noqa: BLE001  a driver's or a parser's error can quote the address: its class only
        return f"unreadable ({type(exc).__name__})"
    if not hosts:
        return "unreadable (the mirror operator lists no instance)"
    return "this account" if host in hosts else "another account's instance"


def worker_account_fact(env: dict) -> str:
    import load_jobs
    try:
        url = load_jobs.data_url(env)
    except Exception as exc:  # noqa: BLE001
        return f"unreadable ({type(exc).__name__})"
    return account_fact(url)


class SnowflakeRefused(Exception):
    """The statement was not run: Snowflake's error number only (a driver error's text can name the account), or why it was not tried."""


def run_as(login: Path, keys: dict, who: str, sql: str) -> list[dict]:
    """One statement run as one service identity (`keys`: the login file's names for account, user, key file, role and warehouse),
    through the Snowflake driver the loader image installs (the `mirror` extra), so the gate in the worker reads what the gate on the
    Mac reads. A refusal raises SnowflakeRefused with Snowflake's error number."""
    sys.path.insert(0, str(HERE))
    import load_jobs
    import snowflake.connector
    try:
        env = load_jobs.load_env(login)
        settings = {name: env[key] for name, key in keys.items()}
    except (KeyError, OSError):
        raise SnowflakeRefused(f"not tried: the {who}'s login is missing") from None
    try:
        with snowflake.connector.connect(account=settings["account"], user=settings["user"], authenticator="SNOWFLAKE_JWT",
                                         private_key_file=settings["private_key_file"], role=settings["role"],
                                         warehouse=settings["warehouse"], login_timeout=60, query_timeout=120) as connection:
            return connection.cursor(snowflake.connector.DictCursor).execute(sql.strip().rstrip(";")).fetchall()
    except snowflake.connector.Error as exc:
        raise SnowflakeRefused(f"{exc.errno:06d}" if isinstance(exc.errno, int) and exc.errno >= 0 else "without a number") from None


def run_as_mirror_operator(sql: str) -> list[dict]:
    """One statement run as the mirror operator, the one identity that may list the mirror (a key pair; nothing of its file is printed)."""
    return run_as(MIRROR_OPERATOR, {"account": "MIRROR_SNOWFLAKE_ACCOUNT", "user": "MIRROR_SNOWFLAKE_USER",
                                    "private_key_file": "MIRROR_SNOWFLAKE_PRIVATE_KEY_PATH", "role": "MIRROR_SNOWFLAKE_ROLE",
                                    "warehouse": "MIRROR_SNOWFLAKE_WAREHOUSE"}, "mirror operator", sql)


def run_as_gold_reader(sql: str) -> list[dict]:
    """Gold is listed by the shared read-only analysis reader, the one identity whose grants are SELECT on Gold and nothing else."""
    return run_as(GOLD_READER, {"account": "SNOWFLAKE_ACCOUNT", "user": "SNOWFLAKE_USER", "private_key_file": "SNOWFLAKE_PRIVATE_KEY_FILE",
                                "role": "SNOWFLAKE_ROLE", "warehouse": "SNOWFLAKE_WAREHOUSE"}, "Gold reader", sql)


def gold_fact(listing=None) -> str:
    """"built" when every view the Gold configuration renders is in the Gold schema; else how many are missing, or why it was not
    read. Names and counts only: the link tests are `dbt test`'s, not this gate's."""
    sys.path.insert(0, str(REPO))
    from bezalel.gold import views
    try:
        config = views.load()
        expected = {name.removesuffix(".sql").upper() for name in views.render_models(config)}
        destination = config["destination"]
        rows = (listing or run_as_gold_reader)(f"SHOW VIEWS IN SCHEMA {destination['database']}.{destination['schema']}")
        present = {str(row.get("name") or row.get("NAME")).upper() for row in rows}
    except SnowflakeRefused as refused:
        return f"unreadable (Snowflake error {refused})"
    except Exception as exc:  # noqa: BLE001  a driver's error can quote the account: its class only
        return f"unreadable ({type(exc).__name__})"
    missing = expected - present
    return "built" if not missing else f"missing: {len(missing)} of {len(expected)} views"


def rules_root() -> Path:
    """The rules folder a check reads: the one named, else this checkout's, assembled now so an earlier assembled copy never
    answers for the commit."""
    named = os.environ.get("BEZALEL_RULES_ROOT")
    if named:
        return Path(named)
    if (REPO / "arks").is_dir():
        from bezalel import ark

        ark.assemble(REPO, REPO / "install")
    return REPO / "install" / "rules"


def silver_specs(rules: Path) -> list[Path]:
    return sorted(rules.parent.glob("sources/*/silver-*.yaml")) + sorted(rules.glob("silver/silver-*.yaml"))


def commit_facts(env: dict) -> dict | None:
    """Whether the hosted store is at this commit: its merge rules deployed (`rules deploy`), and each silver table whose spec
    the store holds differently (`silver register`). None when a fact cannot be read."""
    sys.path.insert(0, str(HERE))
    import load_jobs

    try:
        from sqlalchemy import create_engine

        from bezalel.rules import frozen
        from bezalel.silver_writer import cli, database

        def engine(name: str):
            return create_engine(load_jobs.in_database(load_jobs.data_url(env), name), connect_args={"connect_timeout": 10})
        rules = rules_root()
        with engine("config").connect() as conn:
            deployed = frozen.is_deployed(conn, rules)["deployed"]
        data = engine("data")
        answers = [database.created(data, cli.spec_file(path, None)) for path in silver_specs(rules)]
        return {"rules_deployed": deployed, "other_specs": [one["table"] for one in answers if not one["same"]]}
    except Exception as unreadable:  # noqa: BLE001  the kind of error alone is said: a driver error can quote the address
        print(f"commit facts unreadable: {type(unreadable).__name__}", flush=True)
        return None


def gather(stores: Path, *, include_mirror: bool = True, include_gold: bool = False, hosted: bool = True) -> dict:
    sys.path.insert(0, str(HERE))
    import load_jobs
    env = {**os.environ, **load_jobs.load_env(stores / "worker.env")}
    # A disposable store has no reader login: the owner's reads what the reader reads (roles, sessions, memberships).
    reader_file = next((stores / n for n in ("reader.env", *(() if hosted else ("owner.env",))) if (stores / n).exists()), None)
    reader = load_jobs.load_env(reader_file) if reader_file else {}
    loader, reference, sessions = sql_facts(reader, env)
    return {"loader": loader, "reference": reference,
            "loads_running": loads_running(), "loader_sessions": sessions,
            "logins": login_facts(stores, hosted), "state": state_facts(env),
            "registered": registration_facts(reader, env),
            "commit": commit_facts(env) if hosted and include_mirror else "not asked",
            "account": worker_account_fact(env) if hosted else "not asked",
            "mirror": mirror_fact() if hosted and include_mirror else "not asked",
            "gold": gold_fact() if include_gold else "not asked"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--build-engine", action="store_true", help="rebuild the compiled engine from this checkout and record what it was built from")
    parser.add_argument("--stores", default=os.environ.get("STORES"), help="the stores folder to read (or STORES); there is no default, so a run never reads the hosted folder by chance")
    parser.add_argument("--disposable", action="store_true", help="a disposable store: it has no hardened loader role, Snowflake mirror or reader login, so GUARDS, ACCOUNT and MIRRORED are not asked")
    parser.add_argument("--gold", action="store_true", help="init's proof: also require every rendered Gold view to exist")
    parser.add_argument("--progress-run-id", help="Publish check events to a hosted-clear progress run")
    parser.add_argument("--progress-step", choices=("preflight", "readiness"), default="readiness")
    args = parser.parse_args(argv)
    if args.build_engine:
        return build_engine()
    if args.list:
        for cid, title in ALL_CHECKS.items():
            print(f"{cid:10} {title}")
        return 0
    if not args.stores:
        parser.error("--stores <folder> is required (or set STORES): readiness never picks the hosted folder by itself")
    preflight = args.progress_step == "preflight"
    if preflight and not args.progress_run_id:
        parser.error("--progress-step preflight requires --progress-run-id")
    stores = Path(args.stores)
    progress = None
    if args.progress_run_id:
        from bezalel.hosted_store_clear_progress import record_unit, set_step_state, set_step_total
        progress = (record_unit, set_step_state, set_step_total)
        total = len(CHECKS) - (4 if args.disposable else 2 * preflight) + int(args.gold and not preflight)
        set_step_total(args.progress_run_id, args.progress_step, total, stores)
        set_step_state(args.progress_run_id, args.progress_step, "running", stores)
    sys.path.insert(0, str(HERE))
    import load_jobs
    try:
        gold = args.gold and not preflight
        hosted = not args.disposable
        results = evaluate(gather(stores, include_mirror=not preflight, include_gold=gold, hosted=hosted),
                           include_mirror=not preflight, include_gold=gold, hosted=hosted)
    except Exception:
        if progress:
            progress[1](args.progress_run_id, args.progress_step, "failed", stores)
        raise
    if progress:
        for result in results:
            progress[0](args.progress_run_id, args.progress_step, result["id"],
                        "completed" if result["ok"] else "failed", stores)
    for r in results:
        print(f"{'PASS' if r['ok'] else 'FAIL':5} {r['id']:10} {r['title']}\n      evidence: {r['evidence']}")
    gate_results = [r for r in results if r["id"] not in INIT_CHECKS]  # init's proof never reaches the record a load's gate reads
    passed = all(result["ok"] for result in results)
    if preflight:
        print("CLEAR PREFLIGHT READY" if passed else "CLEAR PREFLIGHT BLOCKED")
        return 0 if passed else 1
    env = load_jobs.load_env(stores / "worker.env")
    generation = load_jobs.database_generation(load_jobs.data_url(env)) if load_jobs.data_url(env) else ""
    gate_passed = all(r["ok"] for r in gate_results) and bool(generation)
    passed = passed and bool(generation)
    try:
        previous = json.loads((stores / READY).read_text())
    except (OSError, ValueError):
        previous = None
    written = next_record(previous, gate_results, generation, now())
    if written is None:
        print("NOT READY: a load is running (QUIET); the passing record for this store stands, so the running load goes on")
        return 1
    (stores / READY).write_text(json.dumps(written))
    os.chmod(stores / READY, 0o600)
    print("READY: a load may start" if gate_passed else "NOT READY: nothing starts until every check passes")
    if gate_passed and not passed:
        print("GOLD: a view the configuration renders is missing; build Gold (init step 8c). A load is not held for it.")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
