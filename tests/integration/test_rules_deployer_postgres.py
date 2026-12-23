"""Real PG16: the rules deployer's login adds a policy to the policy table and can do nothing else."""
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from bezalel.rules import files, frozen
from bezalel.rules.db import migrate

GROUP, PASSWORD = "rules_policy_deployer", "invented-" + uuid4().hex


@pytest.fixture
def deployer(database, tmp_path):
    login = "deployer_" + uuid4().hex[:8]
    root = tmp_path / "rules-root"
    (tmp_path / "sources").mkdir()
    files.write_policy({"version": 1, "required_consumers": ["export", "graph"], "automatic_rules": []}, root)
    server = database.admin.execution_options(isolation_level="AUTOCOMMIT")
    with server.connect() as conn:
        conn.execute(text(f"CREATE ROLE {GROUP} NOLOGIN"))
        conn.execute(text(f"CREATE ROLE {login} LOGIN PASSWORD '{PASSWORD}' NOSUPERUSER NOCREATEDB NOCREATEROLE"))
        conn.execute(text(f"GRANT {GROUP} TO {login}"))
    migrate(database.admin, deployer_role=GROUP)
    own = create_engine(database.admin.url.set(username=login, password=PASSWORD))
    try:
        yield own, root
    finally:
        own.dispose()
        with server.connect() as conn:
            conn.execute(text(f"DROP OWNED BY {login}"))
            conn.execute(text(f"DROP ROLE {login}"))
            conn.execute(text(f"DROP OWNED BY {GROUP}"))
            conn.execute(text(f"DROP ROLE {GROUP}"))


def test_the_deployer_adds_a_policy_and_adding_it_again_changes_nothing(deployer):
    own, root = deployer
    with own.begin() as conn:
        before = conn.scalar(text("SELECT count(*) FROM rules.mastering_policy"))
        first = frozen.deploy(conn, root)
    with own.begin() as conn:
        assert frozen.deploy(conn, root) == first
        assert conn.scalar(text("SELECT count(*) FROM rules.mastering_policy")) == before + 1


@pytest.mark.parametrize("statement", [
    "INSERT INTO rules.dataset_contract_version (source_code) VALUES ('x')",
    "SELECT count(*) FROM rules.dataset_contract_version",
    "SELECT count(*) FROM rules.rules_used",
    "INSERT INTO rules.rules_used (kind) VALUES ('x')",
    "UPDATE rules.mastering_policy SET body = 'x'",
    "DELETE FROM rules.mastering_policy",
    "CREATE TABLE rules.stray (id bigint)",
])
def test_the_deployer_can_do_nothing_but_add_to_and_read_the_policy_table(deployer, statement):
    own, root = deployer
    with pytest.raises(DBAPIError):
        with own.begin() as conn:
            conn.execute(text(statement))
