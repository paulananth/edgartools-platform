"""A sync saves each source's connection in AutoOntology so that it imports the stores' tables only; invented names only."""
import importlib.util
import re
import socket
import threading
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

SCRIPT = Path(__file__).parents[2] / "skills/auto-ontology/scripts/catalog-scope.py"
spec = importlib.util.spec_from_file_location("catalog_scope", SCRIPT)
scope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scope)

URL = "postgresql://reader:p%40ss@db.invalid:6000/clinic?sslmode=require"


def test_the_saved_connection_skips_the_tables_outside_the_stores_and_no_store_table_with_a_similar_name():
    readable = {("clinic", "visit_files"): 3, ("ward", "bed"): 2, ("lake", "files"): 4, ("ext", "stat.all"): 1}
    pattern = scope.connection(URL, scope.skipped(["clinic", "ward"], readable))["table_deny_regex"]
    assert {table for _, table in readable if re.search(pattern, table)} == {"files", "stat.all"}
    assert not re.search(pattern, "stat_all")


def test_a_name_that_a_store_shares_is_refused_for_skipping_it_would_drop_the_stores_table():
    with pytest.raises(ValueError):
        scope.skipped(["clinic"], {("clinic", "files"): 3, ("lake", "files"): 4})


def test_a_database_with_nothing_outside_its_stores_skips_nothing():
    assert scope.connection(URL, scope.skipped(["clinic"], {("clinic", "visit"): 3}))["table_deny_regex"] == ""


def test_the_saved_connection_is_the_readers_own_with_its_password_decoded():
    saved = scope.connection(URL, [])
    assert (saved["host"], saved["port"], saved["user"], saved["password"], saved["database"]) == (
        "db.invalid", "6000", "reader", "p@ss", "clinic")


class App:
    """AutoOntology v1.4.0's connection routes: a second POST for a database answers 422, a PUT for an unknown one 404."""

    def __init__(self, keeps=True):
        self.held, self.keeps = {}, keeps

    def __call__(self, path, body=None, method=None):
        if body is None:
            return {"data": [{"database_name": name, "connection": {k: v for k, v in each.items() if k != "password"}}
                             for name, each in self.held.items()]}
        name = body["connection"]["database"]
        addressed = unquote(urlsplit(path).path)  # as a server reads a request's path
        assert (method, addressed) == (("PUT", f"/api/connections/{name}") if name in self.held else ("POST", "/api/connections"))
        self.held[name] = body["connection"] if self.keeps else {**body["connection"], "table_deny_regex": ""}


def test_a_first_sync_creates_the_connection_and_the_next_changes_it():
    app = App()
    scope.save(app, scope.connection(URL, ["files"]))
    scope.save(app, scope.connection(URL, ["files", "logs"]))
    assert [each["table_deny_regex"] for each in app.held.values()] == ["^(?:files|logs)$"]


def test_a_database_whose_name_has_a_urls_own_signs_is_changed_by_the_next_sync():
    app = App()
    for names in (["files"], ["logs"]):
        scope.save(app, scope.connection("postgresql://reader:p@db.invalid/clinic%23old%3F", names))
    assert {name: each["table_deny_regex"] for name, each in app.held.items()} == {"clinic#old?": "^(?:logs)$"}


@pytest.mark.parametrize(("answer", "insists"), [
    (b"E\x00\x00\x00\x13SFATAL\x00C28000\x00\x00", True),  # the server's rules allow no such connection
    (b"E\x00\x00\x00\x13SFATAL\x00C53300\x00\x00", False),  # too many connections: says nothing about TLS
    (b"", False),  # the connection drops
])
def test_only_a_server_that_says_the_connection_is_not_allowed_insists_on_tls(answer, insists):
    with socket.create_server(("127.0.0.1", 0)) as listener:
        def serve():
            with listener.accept()[0] as client:
                client.recv(4096)
                client.sendall(answer)
        threading.Thread(target=serve, daemon=True).start()
        assert scope.refuses_plain(f"postgresql://reader:p@127.0.0.1:{listener.getsockname()[1]}/clinic") is insists


def test_a_connection_saved_without_its_tables_to_skip_fails_the_sync():
    with pytest.raises(ValueError):
        scope.save(App(keeps=False), scope.connection(URL, ["files"]))
