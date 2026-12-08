"""A fresh hosted instance takes its logins from the stores folder's duty files, so no password changes; every file moves to the
new instance and the owner file takes the administrator's new password. Every name, address and password here is invented."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "skills/data-platform/scripts"))

from provision_hosted_store import (DATABASES, DUTIES, Refused, complete, ddl_free, duty_file, ensure_files, logins, main, close_public_create, read_everything,
                                    missing_settings, provision, read_url, read_urls, rewrite)

OLD = "old.invalid"


def _folder(tmp_path, loader="l-invented", governance="g-invented", reader=None):
    files = {"owner.env": f"postgresql://admin:a-old@{OLD}:5432",
             "worker.env": f"postgresql://edgar_loader:{loader}@{OLD}:5432",
             "governance.env": f"postgresql://governance:{governance}@{OLD}:5432"}
    if reader:
        files["reader.env"] = f"postgresql://ops_reader:{reader}@{OLD}:5432"
    for name, url in files.items():
        (tmp_path / name).write_text(duty_file(url))
    return tmp_path


def test_each_duty_file_names_its_login_with_the_password_it_holds(tmp_path):
    held = logins(_folder(tmp_path, reader="r-invented"), "admin")
    assert held["edgar_loader"] == ("l-invented", set(DATABASES))
    assert held["governance"] == ("g-invented", {"data", "control", "config"})
    assert held["ops_reader"] == ("r-invented", set(DATABASES))
    assert "admin" not in held


def test_a_file_that_names_another_login_than_its_duty_is_refused(tmp_path):
    folder = _folder(tmp_path)
    (folder / "worker.env").write_text(duty_file(f"postgresql://mdm_runtime:x@{OLD}:5432"))
    with pytest.raises(Refused, match="worker.env names mdm_runtime, and the worker duty is edgar_loader"):
        logins(folder, "admin")


def test_a_missing_file_is_a_missing_duty_not_an_error(tmp_path):
    folder = _folder(tmp_path)
    (folder / "governance.env").unlink()
    assert set(logins(folder, "admin")) == {"edgar_loader"}


def test_every_file_moves_to_the_new_instance_and_only_the_administrator_takes_a_new_password(tmp_path):
    folder = _folder(tmp_path, reader="r-invented")
    assert rewrite(folder, "new.invalid", 5432, "admin", "a-new") == 12  # three URLs a file
    assert read_urls(folder, "owner.env") == {"DATA_URL": "postgresql://admin:a-new@new.invalid:5432/data",
                                               "CONTROL_URL": "postgresql://admin:a-new@new.invalid:5432/control",
                                               "CONFIG_URL": "postgresql://admin:a-new@new.invalid:5432/config"}
    assert read_url(folder, "worker.env") == "postgresql://edgar_loader:l-invented@new.invalid:5432/data"
    assert OLD not in "".join((folder / name).read_text() for name in ("owner.env", "worker.env", "governance.env", "reader.env"))
    assert (folder / "worker.env").stat().st_mode & 0o777 == 0o600
    assert (folder / "worker.env").read_text().startswith("unset DATA_URL CONTROL_URL CONFIG_URL\n")


def test_missing_duty_files_are_made_private_with_a_new_password_and_none_is_replaced(tmp_path):
    (tmp_path / "worker.env").write_text(duty_file("postgresql://edgar_loader:keep-invented@h:5432"))
    made = ensure_files(tmp_path, "new.invalid", 5432, {"user": "admin", "password": "a-new"})
    assert made == ["owner.env", "governance.env", "reader.env", "rules-deployer.env", "deployer.env"]
    assert read_url(tmp_path, "worker.env").endswith("keep-invented@h:5432/data")  # an existing file is left as it is
    reader = read_url(tmp_path, "reader.env")
    assert reader.startswith("postgresql://ops_reader:") and reader.endswith("@new.invalid:5432/data") and "a-new" not in reader
    assert (tmp_path / "reader.env").stat().st_mode & 0o777 == 0o600
    assert ensure_files(tmp_path, "new.invalid", 5432, {"user": "admin", "password": "a-new"}) == []


def test_a_duty_file_missing_a_database_is_given_it_for_its_own_login_and_keeps_its_other_settings(tmp_path):
    path = tmp_path / "worker.env"
    path.write_text("unset DATA_URL CONTROL_URL\n"
                    "export DATA_URL='postgresql://edgar_loader:keep-invented@h:5432/data?sslmode=require'\n"
                    "export CONTROL_URL='postgresql://edgar_loader:keep-invented@h:5432/control?sslmode=require'\n"
                    "export MDM_APPLICATION_ROLE=mdm_runtime\n")
    assert missing_settings(tmp_path, "worker.env") == ["CONFIG_URL"]
    assert complete(tmp_path, "worker.env") == ["CONFIG_URL"]
    assert read_urls(tmp_path, "worker.env")["CONFIG_URL"] == "postgresql://edgar_loader:keep-invented@h:5432/config?sslmode=require"
    lines = path.read_text().splitlines()
    assert lines[0] == "unset DATA_URL CONTROL_URL CONFIG_URL" and "export MDM_APPLICATION_ROLE=mdm_runtime" in lines
    assert path.stat().st_mode & 0o777 == 0o600
    assert complete(tmp_path, "worker.env") == [] and missing_settings(tmp_path, "worker.env") == []


def test_a_duty_file_with_no_unset_line_also_clears_the_names_it_is_given(tmp_path):
    (tmp_path / "governance.env").write_text("export DATA_URL='postgresql://governance:g-invented@h:5432/data'\n")
    assert complete(tmp_path, "governance.env") == ["CONTROL_URL", "CONFIG_URL"]
    assert (tmp_path / "governance.env").read_text().splitlines()[0] == "unset CONTROL_URL CONFIG_URL"
    assert read_url(tmp_path, "governance.env") == "postgresql://governance:g-invented@h:5432/data"


class _Server:
    """An instance with no roles and no databases; `owner` makes every database exist, owned by that role."""

    def __init__(self, owner=None, logins=()):
        self.owner, self.logins, self.last, self.statements = owner, set(logins), "", []

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, statement, *args):
        self.last = str(statement)
        self.statements.append(self.last)
        self.args = args

    def fetchone(self):
        if self.owner and "pg_database" in self.last:
            return (self.owner,)
        if "rolcanlogin" in self.last and self.args and self.args[0][0] in self.logins:
            return (True,)
        return None


HELD = {"edgar_loader": ("l-invented", set(DATABASES)), "governance": ("g-invented", set(DATABASES)),
        "ops_reader": ("r-invented", set(DATABASES)), "rules_deployer": ("d-invented", {"config"})}


def test_the_logins_groups_and_memberships_of_each_duty_are_made():
    steps = provision(_Server(), HELD, "admin", confirm=False)
    assert {"create login edgar_loader", "create login governance", "create login ops_reader"} <= set(steps)
    assert "put edgar_loader in silver_runtime" in steps and "put governance in mdm_governance" in steps
    assert "put governance in rules_governance" in steps and "put rules_governance in rules_agent" in steps
    assert "give ops_reader pg_monitor: sessions, locks and statistics, no table" in steps
    assert "data: connect for edgar_loader, governance (never TEMPORARY: run-time code creates no table)" in steps
    assert "control: connect for edgar_loader, governance (never TEMPORARY: run-time code creates no table)" in steps
    assert "config: connect for edgar_loader, governance, rules_deployer (never TEMPORARY: run-time code creates no table)" in steps
    assert "config: connect for ops_reader" in steps
    assert DATABASES == ("data", "control", "config")


def test_a_governance_role_of_an_earlier_layout_stops_being_a_login_and_stays_a_group():
    server = _Server(logins={"mdm_governance"})
    steps = provision(server, HELD, "admin", confirm=True)
    assert "mdm_governance stops being a login and stays a group" in steps
    assert any("NOLOGIN" in s and "ALTER ROLE" in s for s in server.statements)


def test_a_database_another_role_owns_is_never_adopted():
    with pytest.raises(Refused, match="data exists, owned by someone_else"):
        provision(_Server(owner="someone_else"), HELD, "admin", confirm=False)


def test_a_login_connects_to_its_databases_never_holds_temporary_and_public_gets_nothing():
    # Run-time code creates no temporary table (operator, 2026-11-22: "no temp table usage"), so no login holds the right.
    server = _Server(owner="admin")
    provision(server, HELD, "admin", confirm=True)
    assert any("REVOKE ALL ON DATABASE" in s for s in server.statements)
    grants = [s for s in server.statements if "GRANT CONNECT ON DATABASE" in s]
    assert any("edgar_loader" in s for s in grants)
    assert not any("GRANT" in s and "TEMPORARY" in s for s in server.statements)
    # A store provisioned earlier holds TEMPORARY: each login loses it.
    assert any("REVOKE TEMPORARY ON DATABASE" in s and "edgar_loader" in s for s in server.statements)


def test_a_url_the_parser_refuses_prints_its_class_never_its_password(tmp_path, monkeypatch, capsys):
    stores = _folder(tmp_path)
    (stores / "worker.env").write_text("export DATA_URL='postgresql://edgar_loader:p-invented＃x@old.invalid:5432/data'\n"
                                       "export CONTROL_URL='postgresql://edgar_loader:p-invented＃x@old.invalid:5432/control'\n"
                                       "export CONFIG_URL='postgresql://edgar_loader:p-invented＃x@old.invalid:5432/config'\n")
    (tmp_path / "services").write_text("[invented]\nhost=new.invalid\nport=5432\nuser=admin\n")
    (tmp_path / "pgpass").write_text("new.invalid:5432:*:admin:a-new\n")
    monkeypatch.setenv("PGSERVICEFILE", str(tmp_path / "services"))
    monkeypatch.setenv("PGPASSFILE", str(tmp_path / "pgpass"))
    assert main(["--service", "invented", "--stores", str(stores)]) == 1
    printed = capsys.readouterr()
    assert printed.err.strip() == "failed: ValueError" and "p-invented" not in printed.out + printed.err


class _Fresh(_Server):
    """A fresh instance: the administrator's database only, none of the stores'."""

    def __init__(self):
        super().__init__()
        self.opened = []

    def connect(self, **settings):
        self.opened.append(settings["dbname"])
        if settings["dbname"] != "postgres":
            raise OSError("no such database")
        return self

    def fetchall(self):
        return [("postgres",)]

    def close(self):
        pass


def test_a_fresh_instance_is_listed_without_looking_inside_a_database_it_has_not_got(tmp_path, monkeypatch, capsys):
    (tmp_path / "services").write_text("[invented]\nhost=new.invalid\nport=5432\nuser=admin\n")
    (tmp_path / "pgpass").write_text("new.invalid:5432:*:admin:a-new\n")
    monkeypatch.setenv("PGSERVICEFILE", str(tmp_path / "services"))
    monkeypatch.setenv("PGPASSFILE", str(tmp_path / "pgpass"))
    instance = _Fresh()
    monkeypatch.setattr("psycopg2.connect", instance.connect)
    assert main(["--service", "invented", "--stores", str(_folder(tmp_path))]) == 0
    assert instance.opened == ["postgres"] and "create database data" in capsys.readouterr().out


def test_a_login_holding_a_schema_create_or_an_object_is_refused():
    class Database:
        def __init__(self, creates, owned, privileged=0):
            self.rows = [creates, owned, privileged]

        def cursor(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def execute(self, *args):
            pass

        def fetchone(self):
            return (self.rows.pop(0),)

    assert ddl_free(Database("", 0), "edgar_loader", "silver") is None
    with pytest.raises(Refused, match="edgar_loader can create in silver: public"):
        ddl_free(Database("public", 0), "edgar_loader", "silver")
    with pytest.raises(Refused, match="edgar_loader owns 3 objects in silver"):
        ddl_free(Database("", 3), "edgar_loader", "silver")
    with pytest.raises(Refused, match="edgar_loader is a superuser, or can create databases or roles"):
        ddl_free(Database("", 0, 1), "edgar_loader", "silver")


@pytest.mark.parametrize("text, refusal", [
    (duty_file("postgresql://edgar_loader:x@h:5432").replace("/control", "/data"), "CONTROL_URL must name the control database"),
    (duty_file("postgresql://edgar_loader:x@h:5432").replace("/config", "/control"), "CONFIG_URL must name the config database"),
    (duty_file("postgresql://edgar_loader:x@h:5432").replace("edgar_loader:x@h:5432/control", "edgar_loader:y@h:5432/control"),
     "two logins"),
])
def test_a_duty_file_holds_one_login_and_one_url_a_database(tmp_path, text, refusal):
    (tmp_path / "worker.env").write_text(text)
    with pytest.raises(Refused, match=refusal):
        read_url(tmp_path, "worker.env")


class _Database:
    """A database with two schemas; the reader's writes are counted by `writable`."""

    def __init__(self, writable=0):
        self.statements, self.writable, self.last = [], writable, ""

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, statement, *args):
        self.last = str(statement)
        self.statements.append(self.last)

    def fetchall(self):
        if "FROM pg_roles" in self.last:  # who creates tables there: the administrator and the owner group
            return [("admin",), ("store_owner",)]
        return [("mdm",), ("silver",)]

    def fetchone(self):
        return (self.writable,)


def test_production_support_reads_every_table_of_every_schema_now_and_later_and_writes_none():
    database = _Database()
    steps = read_everything(database, "ops_reader", "admin", "data", confirm=True)
    assert steps == ["data.mdm: ops_reader reads every table, writes none", "data.silver: ops_reader reads every table, writes none"]
    text = " ".join(database.statements)
    assert text.count("GRANT USAGE ON SCHEMA") == 2
    assert text.count("GRANT SELECT ON ALL TABLES IN SCHEMA") == 2
    defaults = [statement for statement in database.statements if "ALTER DEFAULT PRIVILEGES FOR ROLE" in statement]
    for creator in ("admin", "store_owner"):  # a table either creates later is read
        assert any(f"Identifier('{creator}')" in statement for statement in defaults)
    assert "INSERT" not in text.split("has_table_privilege")[0]


def test_a_reader_that_could_write_a_table_is_refused():
    with pytest.raises(Refused, match="ops_reader can write a table in data"):
        read_everything(_Database(writable=3), "ops_reader", "admin", "data", confirm=True)


def test_without_confirm_nothing_is_granted():
    database = _Database()
    read_everything(database, "ops_reader", "admin", "data", confirm=False)
    assert not any("GRANT" in s for s in database.statements)


class _Schemas(_Database):
    """A database whose schemas PUBLIC can create in; `refuse` makes the revoke fail as a schema the administrator does not own."""

    def __init__(self, refuse=False, keeps=False):
        super().__init__()
        self.refuse, self.keeps = refuse, keeps

    def fetchone(self):  # after a revoke, whether PUBLIC still can create
        return (self.keeps,)

    def execute(self, statement, *args):
        if self.refuse and "REVOKE" in str(statement):
            raise RuntimeError("must be owner of schema")
        super().execute(statement, *args)


def test_public_loses_create_on_every_schema_so_no_login_can_create():
    database = _Schemas()
    steps = close_public_create(database, "data", confirm=True)
    assert steps == ["data.mdm: CREATE taken from PUBLIC", "data.silver: CREATE taken from PUBLIC"]
    assert sum("REVOKE CREATE ON SCHEMA" in s and "FROM PUBLIC" in s for s in database.statements) == 2


def test_listing_changes_nothing_and_a_schema_the_administrator_cannot_change_is_refused_by_name():
    listed = _Schemas()
    close_public_create(listed, "data", confirm=False)
    assert not any("REVOKE" in s for s in listed.statements)
    with pytest.raises(Refused, match=r"data\.mdm: PUBLIC keeps CREATE \(RuntimeError\)"):
        close_public_create(_Schemas(refuse=True), "data", confirm=True)


def test_a_revoke_that_changed_nothing_is_refused_because_the_administrator_does_not_own_the_schema():
    with pytest.raises(Refused, match=r"data\.mdm: PUBLIC keeps CREATE \(the administrator does not own the schema\)"):
        close_public_create(_Schemas(keeps=True), "data", confirm=True)


def test_the_rules_deployer_is_one_login_on_the_config_database_alone_in_its_own_group():
    steps = provision(_Server(), HELD, "admin", confirm=False)
    assert "create login rules_deployer" in steps and "put rules_deployer in rules_policy_deployer" in steps
    assert "config: connect for edgar_loader, governance, rules_deployer (never TEMPORARY: run-time code creates no table)" in steps
    assert "data: connect for edgar_loader, governance (never TEMPORARY: run-time code creates no table)" in steps
    assert "control: connect for edgar_loader, governance (never TEMPORARY: run-time code creates no table)" in steps
    assert not any("rules_deployer" in step and "silver" in step for step in steps)
